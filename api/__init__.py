"""API 门面：聚合 auth / products / orders 三个接口对象。

用例通过 `api.auth.register(...)`、`api.orders.create(...)` 调用。
"""
from .auth_api import AuthApi
from .order_api import OrderApi
from .product_api import ProductApi


class ApiClient:
    def __init__(self, client):
        self.auth = AuthApi(client)
        self.products = ProductApi(client)
        self.orders = OrderApi(client)
