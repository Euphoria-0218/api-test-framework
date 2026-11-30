"""pytest 全局夹具与数据驱动钩子。

分层 fixture：
- session 级：启动被测服务、初始化数据库连接
- function 级：独立 HttpClient（每用例一个会话）、API 门面、登录态、数据清理器

数据驱动：
- pytest_generate_tests 读取 data/ 下与「测试函数名」同名的 YAML 列表，
  逐条参数化成用例 → 新增用例只需加 YAML 行，不改代码。
"""
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from api import ApiClient  # noqa: E402
from config.settings import settings  # noqa: E402
from core.data_factory import random_email, random_password, random_username  # noqa: E402
from core.db import DB  # noqa: E402
from core.http_client import HttpClient  # noqa: E402
from mock_service.app import start_server  # noqa: E402

DATA_DIR = PROJECT_ROOT / "data"


# ---------------- 数据驱动 ----------------
def load_cases(name):
    """在所有 data/*.yaml 里查找与测试函数同名的顶层 key，返回其用例列表。"""
    if not DATA_DIR.exists():
        return []
    for path in DATA_DIR.glob("*.yaml"):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if name in data:
            return data[name]
    return []


def pytest_generate_tests(metafunc):
    if "case" in metafunc.fixturenames:
        cases = load_cases(metafunc.function.__name__)
        ids = [c.get("id", str(i)) for i, c in enumerate(cases)]
        metafunc.parametrize("case", cases, ids=ids)


# ---------------- session 级 ----------------
@pytest.fixture(scope="session")
def mock_server():
    """启动被测服务（真实 HTTP + SQLite），会话结束自动关闭。"""
    tmpdir = tempfile.mkdtemp(prefix="mockdb_")
    db_path = str(Path(tmpdir) / "app.db")
    server = start_server(port=0, db_path=db_path)
    settings.base_url = server.url
    yield {"base_url": server.url, "db_path": db_path}
    server.shutdown()


@pytest.fixture(scope="session")
def db(mock_server):
    settings.db["path"] = mock_server["db_path"]
    return DB(settings.db)


# ---------------- function 级 ----------------
@pytest.fixture()
def client(mock_server):
    c = HttpClient(mock_server["base_url"], timeout=settings.timeout, retry=settings.retry)
    yield c
    c.session.close()


@pytest.fixture()
def api(client):
    return ApiClient(client)


@pytest.fixture()
def data_tracker(db):
    """测试数据自动清理：记录本轮创建的行，teardown 时删除。"""
    registry = []

    def track(table, key, value):
        registry.append((table, key, value))

    yield track
    for table, key, value in registry:
        db.execute("DELETE FROM %s WHERE %s = ?" % (table, key), (value,))


@pytest.fixture()
def logged_in(client, api, data_tracker):
    """注册并登录一个随机用户，返回其信息，并把 token 注入 client。"""
    username = random_username()
    password = random_password()
    email = random_email()
    r = api.auth.register(username, password, email)
    assert r.status_code == 201
    user_id = r.data["id"]
    data_tracker("users", "id", user_id)
    data_tracker("tokens", "user_id", user_id)

    r = api.auth.login(username, password)
    assert r.status_code == 200
    client.set_tokens(r.data["access_token"], r.data["refresh_token"])
    return {"username": username, "password": password, "user_id": user_id}


@pytest.fixture()
def product_in_stock(api):
    items = api.products.list(size=100).data["items"]
    return next(p for p in items if p["stock"] > 0)


@pytest.fixture()
def product_out_of_stock(api):
    items = api.products.list(size=100).data["items"]
    return next(p for p in items if p["stock"] == 0)
