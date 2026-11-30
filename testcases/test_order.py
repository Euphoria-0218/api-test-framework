"""订单模块测试：下单 / 校验 / 缺货 / 列表 / 详情 / 越权 / 取消。"""
from core.assertions import assert_status
from core.data_factory import random_email, random_password, random_username


def test_create_order_success(logged_in, api, product_in_stock, data_tracker):
    r = api.orders.create({"product_id": product_in_stock["id"], "quantity": 2})
    assert_status(r, 201)
    assert r.data["status"] == "created"
    assert r.data["quantity"] == 2
    data_tracker("orders", "id", r.data["id"])


def test_create_order_validation(case, logged_in, api):
    r = api.orders.create(case["payload"])
    assert_status(r, case["expected"]["status"])
    assert r.code == case["expected"]["code"]


def test_create_order_product_not_found(logged_in, api):
    r = api.orders.create({"product_id": 999999, "quantity": 1})
    assert_status(r, 404)
    assert r.code == 5001


def test_create_order_insufficient_stock(logged_in, api, product_out_of_stock):
    r = api.orders.create({"product_id": product_out_of_stock["id"], "quantity": 1})
    assert_status(r, 409)
    assert r.code == 5002


def test_list_orders(logged_in, api):
    r = api.orders.list()
    assert_status(r, 200)
    assert isinstance(r.data["items"], list)


def test_get_order_detail(logged_in, api, product_in_stock, data_tracker):
    created = api.orders.create({"product_id": product_in_stock["id"], "quantity": 1})
    data_tracker("orders", "id", created.data["id"])
    r = api.orders.detail(created.data["id"])
    assert_status(r, 200)
    assert r.data["id"] == created.data["id"]


def test_get_order_not_found(logged_in, api):
    r = api.orders.detail(999999)
    assert_status(r, 404)
    assert r.code == 5003


def test_get_other_users_order_forbidden(logged_in, api, client, product_in_stock, data_tracker):
    created = api.orders.create({"product_id": product_in_stock["id"], "quantity": 1})
    data_tracker("orders", "id", created.data["id"])

    # 切换到第二个用户，验证不能看别人的订单
    u2 = random_username()
    p2 = random_password()
    api.auth.register(u2, p2, random_email())
    r = api.auth.login(u2, p2)
    client.set_tokens(r.data["access_token"], r.data["refresh_token"])

    resp = api.orders.detail(created.data["id"])
    assert_status(resp, 403)
    assert resp.code == 5004


def test_cancel_order(logged_in, api, product_in_stock, data_tracker):
    created = api.orders.create({"product_id": product_in_stock["id"], "quantity": 1})
    data_tracker("orders", "id", created.data["id"])
    r = api.orders.cancel(created.data["id"])
    assert_status(r, 200)
    assert r.data["status"] == "cancelled"


def test_cancel_already_cancelled(logged_in, api, product_in_stock, data_tracker):
    created = api.orders.create({"product_id": product_in_stock["id"], "quantity": 1})
    data_tracker("orders", "id", created.data["id"])
    api.orders.cancel(created.data["id"])
    r = api.orders.cancel(created.data["id"])
    assert_status(r, 409)
    assert r.code == 5005
