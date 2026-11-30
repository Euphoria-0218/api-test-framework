"""系统级冒烟测试：健康检查。"""
import pytest

from core.assertions import assert_status


@pytest.mark.smoke
def test_health_check(client):
    r = client.get("/api/health")
    assert_status(r, 200)
    assert r.code == 0
    assert r.data["status"] == "up"
