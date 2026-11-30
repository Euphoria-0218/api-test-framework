"""API 门面：把各业务域的接口对象聚合在一起。

用例里通过 `api.auth.register(...)` / `api.orders.create(...)` 调用，
读起来像业务文档，这就是 Page Object 模式的价值。
"""
from .auth_api import AuthApi
from .order_api import OrderApi
from .product_api import ProductApi


class ApiClient:
    def __init__(self, client):
        self.auth = AuthApi(client)
        self.products = ProductApi(client)
        self.orders = OrderApi(client)
