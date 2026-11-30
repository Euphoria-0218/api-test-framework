"""被测服务（System Under Test, SUT）。

一个基于 Python 标准库 http.server + sqlite3 的轻量 REST 服务，
提供 12 个接口，覆盖「认证 / 商品 / 订单」三个业务域：

  认证  POST /api/auth/register       注册
        POST /api/auth/login          登录（签发 access/refresh token）
        POST /api/auth/refresh        刷新 token
        POST /api/auth/logout         登出（吊销 token）
        GET  /api/auth/me             当前用户信息
  商品  GET  /api/products            商品列表（分页 + 关键字搜索）
        GET  /api/products/{id}       商品详情
  订单  POST /api/orders              下单（扣库存）
        GET  /api/orders              我的订单列表
        GET  /api/orders/{id}         订单详情（仅本人）
        POST /api/orders/{id}/cancel  取消订单（回补库存）

为什么要内置被测服务而不是打第三方公开 API？
1. 可重复：测试不依赖外网，CI / 面试现场都能稳定跑；
2. 可断言：能拿到数据库做"落库校验"断言（第三方 API 做不到）；
3. 可控：能精确构造 401 过期 token、缺货、越权等异常场景。
"""
import argparse
import json
import re
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")

ACCESS_TTL = 3600     # access token 有效期（秒）
REFRESH_TTL = 86400   # refresh token 有效期（秒）


class Store:
    """SQLite 持久层，线程安全（锁 + 每次独立连接）。"""

    def __init__(self, db_path):
        self.db_path = db_path
        self._lock = threading.Lock()
        conn = self._conn()
        try:
            conn.executescript(SCHEMA)
            conn.commit()
        finally:
            conn.close()
        self._seed_products()

    def _conn(self):
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def query(self, sql, params=()):
        with self._lock:
            conn = self._conn()
            try:
                return [dict(r) for r in conn.execute(sql, params).fetchall()]
            finally:
                conn.close()

    def query_one(self, sql, params=()):
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql, params=()):
        with self._lock:
            conn = self._conn()
            try:
                cur = conn.execute(sql, params)
                conn.commit()
                return cur.lastrowid
            finally:
                conn.close()

    def _seed_products(self):
        if self.query_one("SELECT COUNT(*) AS c FROM products")["c"] == 0:
            for name, price, stock in [
                ("机械键盘", 399.0, 50),
                ("无线鼠标", 129.0, 100),
                ("4K 显示器", 1999.0, 20),
                ("降噪耳机", 899.0, 0),      # 0 库存，用于"缺货"用例
                ("USB-C 扩展坞", 249.0, 30),
            ]:
                self.execute("INSERT INTO products(name, price, stock) VALUES (?, ?, ?)", (name, price, stock))


class Handler(BaseHTTPRequestHandler):
    server_version = "MockService/1.0"

    # ---------- 基础工具 ----------
    @property
    def store(self):
        return self.server.store

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _ok(self, data=None, message="ok"):
        self._send(200, {"code": 0, "message": message, "data": data})

    def _err(self, status, code, message):
        self._send(status, {"code": code, "message": message, "data": None})

    def _body(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return {}

    def _current_user(self):
        m = re.match(r"^Bearer\s+(.+)$", self.headers.get("Authorization", ""))
        if not m:
            return None
        row = self.store.query_one(
            "SELECT * FROM tokens WHERE token=? AND revoked=0 AND kind='access'", (m.group(1),)
        )
        if not row or row["expires_at"] < time.time():
            return None
        return self.store.query_one("SELECT * FROM users WHERE id=?", (row["user_id"],))

    def _issue_tokens(self, user_id):
        access = secrets.token_hex(16)
        refresh = secrets.token_hex(16)
        now = time.time()
        self.store.execute("INSERT INTO tokens(token, user_id, kind, expires_at) VALUES (?,?,?,?)",
                           (access, user_id, "access", now + ACCESS_TTL))
        self.store.execute("INSERT INTO tokens(token, user_id, kind, expires_at) VALUES (?,?,?,?)",
                           (refresh, user_id, "refresh", now + REFRESH_TTL))
        return access, refresh

    def log_message(self, format, *args):  # 静默，避免刷屏
        pass

    # ---------- 路由 ----------
    def do_GET(self):
        path = urlsplit(self.path).path.rstrip("/") or "/"
        if path == "/api/health":
            self._health()
        elif path == "/api/products":
            self._list_products()
        elif re.match(r"^/api/products/\d+$", path):
            self._product_detail(int(path.rsplit("/", 1)[1]))
        elif path == "/api/auth/me":
            self._me()
        elif path == "/api/orders":
            self._list_orders()
        elif re.match(r"^/api/orders/\d+$", path):
            self._order_detail(int(path.rsplit("/", 1)[1]))
        else:
            self._err(404, 40400, "not found")

    def do_POST(self):
        path = urlsplit(self.path).path.rstrip("/") or "/"
        if path == "/api/auth/register":
            self._register()
        elif path == "/api/auth/login":
            self._login()
        elif path == "/api/auth/refresh":
            self._refresh()
        elif path == "/api/auth/logout":
            self._logout()
        elif path == "/api/orders":
            self._create_order()
        elif re.match(r"^/api/orders/\d+/cancel$", path):
            self._cancel_order(int(path.split("/")[-2]))
        else:
            self._err(404, 40400, "not found")

    # ---------- 系统 ----------
    def _health(self):
        self._ok({"status": "up"})

    # ---------- 认证 ----------
    def _register(self):
        b = self._body()
        username = (b.get("username") or "").strip()
        password = b.get("password") or ""
        email = (b.get("email") or "").strip()
        if not username or not password or not email:
            return self._err(400, 1001, "username/password/email 不能为空")
        if len(password) < 6:
            return self._err(400, 1003, "密码至少 6 位")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            return self._err(400, 1001, "邮箱格式不正确")
        if self.store.query_one("SELECT id FROM users WHERE username=?", (username,)):
            return self._err(409, 1002, "用户名已存在")
        uid = self.store.execute("INSERT INTO users(username, password, email) VALUES (?,?,?)",
                                 (username, password, email))
        self._send(201, {"code": 0, "message": "ok",
                         "data": {"id": uid, "username": username, "email": email}})

    def _login(self):
        b = self._body()
        username = (b.get("username") or "").strip()
        password = b.get("password") or ""
        user = self.store.query_one("SELECT * FROM users WHERE username=?", (username,))
        if not user:
            return self._err(404, 2002, "用户不存在")
        if user["password"] != password:
            return self._err(401, 2001, "密码错误")
        access, refresh = self._issue_tokens(user["id"])
        self._ok({"access_token": access, "refresh_token": refresh,
                  "user": {"id": user["id"], "username": user["username"]}})

    def _refresh(self):
        b = self._body()
        token = b.get("refresh_token") or ""
        row = self.store.query_one("SELECT * FROM tokens WHERE token=? AND kind='refresh' AND revoked=0", (token,))
        if not row or row["expires_at"] < time.time():
            return self._err(401, 2001, "refresh_token 无效或已过期")
        access, refresh = self._issue_tokens(row["user_id"])
        self._ok({"access_token": access, "refresh_token": refresh})

    def _logout(self):
        m = re.match(r"^Bearer\s+(.+)$", self.headers.get("Authorization", ""))
        if m:
            self.store.execute("UPDATE tokens SET revoked=1 WHERE token=?", (m.group(1),))
        self._ok(None, "logged out")

    def _me(self):
        user = self._current_user()
        if not user:
            return self._err(401, 3001, "unauthorized")
        self._ok({"id": user["id"], "username": user["username"], "email": user["email"]})

    # ---------- 商品 ----------
    def _list_products(self):
        qs = parse_qs(urlsplit(self.path).query)
        try:
            page = int(qs.get("page", ["1"])[0])
            size = int(qs.get("size", ["10"])[0])
        except ValueError:
            return self._err(400, 40000, "page/size 参数不合法")
        if page < 1 or size < 1 or size > 100:
            return self._err(400, 40000, "page/size 超出范围")
        keyword = qs.get("keyword", [""])[0].strip()
        where, params = "", []
        if keyword:
            where = "WHERE name LIKE ?"
            params.append("%" + keyword + "%")
        total = self.store.query_one("SELECT COUNT(*) AS c FROM products " + where, params)["c"]
        rows = self.store.query(
            "SELECT id, name, price, stock FROM products " + where + " ORDER BY id LIMIT ? OFFSET ?",
            params + [size, (page - 1) * size],
        )
        self._ok({"items": rows, "total": total, "page": page, "size": size})

    def _product_detail(self, pid):
        row = self.store.query_one("SELECT id, name, price, stock FROM products WHERE id=?", (pid,))
        if not row:
            return self._err(404, 4001, "商品不存在")
        self._ok(row)

    # ---------- 订单 ----------
    def _create_order(self):
        user = self._current_user()
        if not user:
            return self._err(401, 3001, "unauthorized")
        b = self._body()
        pid = b.get("product_id")
        qty = b.get("quantity")
        if not isinstance(pid, int) or not isinstance(qty, int) or qty <= 0:
            return self._err(400, 5001, "product_id/quantity 参数不合法")
        product = self.store.query_one("SELECT * FROM products WHERE id=?", (pid,))
        if not product:
            return self._err(404, 5001, "商品不存在")
        if product["stock"] < qty:
            return self._err(409, 5002, "库存不足")
        amount = round(product["price"] * qty, 2)
        self.store.execute("UPDATE products SET stock = stock - ? WHERE id=?", (qty, pid))
        oid = self.store.execute(
            "INSERT INTO orders(user_id, product_id, quantity, amount, status) VALUES (?,?,?,?,?)",
            (user["id"], pid, qty, amount, "created"),
        )
        self._send(201, {"code": 0, "message": "ok", "data": {
            "id": oid, "user_id": user["id"], "product_id": pid,
            "quantity": qty, "amount": amount, "status": "created",
        }})

    def _list_orders(self):
        user = self._current_user()
        if not user:
            return self._err(401, 3001, "unauthorized")
        rows = self.store.query(
            "SELECT id, product_id, quantity, amount, status, created_at FROM orders "
            "WHERE user_id=? ORDER BY id DESC", (user["id"],)
        )
        self._ok({"items": rows})

    def _order_detail(self, oid):
        user = self._current_user()
        if not user:
            return self._err(401, 3001, "unauthorized")
        row = self.store.query_one("SELECT * FROM orders WHERE id=?", (oid,))
        if not row:
            return self._err(404, 5003, "订单不存在")
        if row["user_id"] != user["id"]:
            return self._err(403, 5004, "无权访问该订单")
        self._ok(row)

    def _cancel_order(self, oid):
        user = self._current_user()
        if not user:
            return self._err(401, 3001, "unauthorized")
        row = self.store.query_one("SELECT * FROM orders WHERE id=?", (oid,))
        if not row:
            return self._err(404, 5003, "订单不存在")
        if row["user_id"] != user["id"]:
            return self._err(403, 5004, "无权访问该订单")
        if row["status"] == "cancelled":
            return self._err(409, 5005, "订单已取消")
        self.store.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
        self.store.execute("UPDATE products SET stock = stock + ? WHERE id=?", (row["quantity"], row["product_id"]))
        self._ok({"id": oid, "status": "cancelled"})


def start_server(port=0, db_path=":memory:"):
    """启动服务（后台线程），返回 server 对象，附带 .url / .store。"""
    store = Store(db_path)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.store = store
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server.url = "http://127.0.0.1:%d" % server.server_address[1]
    server._thread = thread
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="被测 mock 服务")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="app.db")
    args = parser.parse_args()
    server = start_server(port=args.port, db_path=args.db)
    print("SUT 已启动：%s （db=%s），Ctrl+C 退出" % (server.url, args.db))
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        server.shutdown()
