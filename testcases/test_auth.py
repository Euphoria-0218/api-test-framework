"""认证模块测试：注册 / 登录 / 刷新 / 登出 / 个人信息 / token 自动刷新。"""
import pytest

from core.assertions import assert_status
from core.data_factory import random_email, random_password, random_username


@pytest.mark.smoke
def test_register_success(api, data_tracker):
    username = random_username()
    r = api.auth.register(username, random_password(), random_email())
    assert_status(r, 201)
    assert r.code == 0
    assert r.data["username"] == username
    data_tracker("users", "id", r.data["id"])
    data_tracker("tokens", "user_id", r.data["id"])


def test_register_validation(case, api):
    r = api.auth.register(**case["payload"])
    assert_status(r, case["expected"]["status"])
    assert r.code == case["expected"]["code"]


def test_register_duplicate_username(api, data_tracker):
    username = random_username()
    first = api.auth.register(username, random_password(), random_email())
    assert_status(first, 201)
    r = api.auth.register(username, random_password(), random_email())
    assert_status(r, 409)
    assert r.code == 1002
    data_tracker("users", "id", first.data["id"])
    data_tracker("tokens", "user_id", first.data["id"])


def test_login_wrong_password(api, data_tracker):
    username = random_username()
    password = random_password()
    first = api.auth.register(username, password, random_email())
    r = api.auth.login(username, password + "x")
    assert_status(r, 401)
    assert r.code == 2001
    data_tracker("users", "id", first.data["id"])


def test_login_unknown_user(api):
    r = api.auth.login(random_username(), random_password())
    assert_status(r, 404)
    assert r.code == 2002


def test_refresh_success(logged_in, client, api):
    r = api.auth.refresh(client.refresh_token)
    assert_status(r, 200)
    assert r.data["access_token"]
    assert r.data["refresh_token"]


def test_refresh_invalid_token(api):
    r = api.auth.refresh("bad_refresh_token")
    assert_status(r, 401)


@pytest.mark.smoke
def test_me_success(logged_in, api):
    r = api.auth.me()
    assert_status(r, 200)
    assert r.data["username"] == logged_in["username"]


def test_me_without_token(api):
    r = api.auth.me()
    assert_status(r, 401)


def test_me_invalid_token(client, api):
    client.set_tokens("invalid_token_xxx", None)
    r = api.auth.me()
    assert_status(r, 401)


def test_logout_revokes_token(logged_in, client, api, db):
    token = client.access_token
    r = api.auth.logout()
    assert_status(r, 200)
    row = db.query_one("SELECT revoked FROM tokens WHERE token=?", (token,))
    assert row is not None and row["revoked"] == 1


def test_token_auto_refresh(logged_in, client, api, db):
    # 把 access token 置为过期，模拟"会话中 token 失效"场景
    old_token = client.access_token
    db.execute("UPDATE tokens SET expires_at = 1 WHERE token = ?", (old_token,))
    r = api.auth.me()
    assert_status(r, 200)
    assert r.data["username"] == logged_in["username"]
    assert client.access_token != old_token  # 已自动换新
