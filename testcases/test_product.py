"""商品模块测试：列表 / 分页 / 关键字搜索 / 详情 / 404。"""
from core.assertions import assert_field_type, assert_status


def test_list_products_default(api):
    r = api.products.list()
    assert_status(r, 200)
    assert r.code == 0
    assert r.data["total"] >= 5
    assert_field_type(r, "data.items", list)


def test_list_products_pagination(api):
    r = api.products.list(page=1, size=2)
    assert_status(r, 200)
    assert len(r.data["items"]) == 2
    assert r.data["page"] == 1
    assert r.data["size"] == 2


def test_product_search(case, api):
    r = api.products.list(keyword=case["keyword"])
    assert_status(r, 200)
    if case["expect_hit"]:
        assert r.data["total"] >= 1
        assert all(case["keyword"] in p["name"] for p in r.data["items"])
    else:
        assert r.data["total"] == 0


def test_product_detail_success(api):
    first = api.products.list(size=1).data["items"][0]
    r = api.products.detail(first["id"])
    assert_status(r, 200)
    assert r.data["id"] == first["id"]
    assert "price" in r.data and "stock" in r.data


def test_product_detail_not_found(api):
    r = api.products.detail(999999)
    assert_status(r, 404)
    assert r.code == 4001
