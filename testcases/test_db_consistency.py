"""数据库落库校验：接口操作后，直接查库验证副作用真实发生。

这是"断言覆盖数据库落库校验"的落点——光看接口返回不算数，
还要确认数据真的写进/更新了数据库。
"""
from core.assertions import assert_status
from core.data_factory import random_email, random_password, random_username


def test_register_persists_user_row(api, db, data_tracker):
    username = random_username()
    email = random_email()
    r = api.auth.register(username, random_password(), email)
    assert_status(r, 201)
    row = db.query_one("SELECT * FROM users WHERE username=?", (username,))
    assert row is not None and row["email"] == email
    data_tracker("users", "id", r.data["id"])
    data_tracker("tokens", "user_id", r.data["id"])


def test_create_order_persists_row_and_decrements_stock(logged_in, api, db, product_in_stock, data_tracker):
    before = db.query_one("SELECT stock FROM products WHERE id=?", (product_in_stock["id"],))["stock"]
    r = api.orders.create({"product_id": product_in_stock["id"], "quantity": 2})
    assert_status(r, 201)

    row = db.query_one("SELECT * FROM orders WHERE id=?", (r.data["id"],))
    assert row is not None
    assert row["amount"] == round(product_in_stock["price"] * 2, 2)

    after = db.query_one("SELECT stock FROM products WHERE id=?", (product_in_stock["id"],))["stock"]
    assert after == before - 2  # 库存真实扣减
    data_tracker("orders", "id", r.data["id"])


def test_cancel_updates_status_and_restores_stock(logged_in, api, db, product_in_stock, data_tracker):
    before = db.query_one("SELECT stock FROM products WHERE id=?", (product_in_stock["id"],))["stock"]
    r = api.orders.create({"product_id": product_in_stock["id"], "quantity": 3})
    data_tracker("orders", "id", r.data["id"])
    api.orders.cancel(r.data["id"])

    row = db.query_one("SELECT status FROM orders WHERE id=?", (r.data["id"],))
    assert row["status"] == "cancelled"

    after = db.query_one("SELECT stock FROM products WHERE id=?", (product_in_stock["id"],))["stock"]
    assert after == before  # 取消后库存回补


def test_refresh_persists_token_row(logged_in, client, api, db):
    before = db.query_one(
        "SELECT COUNT(*) AS c FROM tokens WHERE user_id=? AND kind='refresh'", (logged_in["user_id"],)
    )["c"]
    api.auth.refresh(client.refresh_token)
    after = db.query_one(
        "SELECT COUNT(*) AS c FROM tokens WHERE user_id=? AND kind='refresh'", (logged_in["user_id"],)
    )["c"]
    assert after == before + 1  # 刷新确实新增了一条 refresh token 记录
