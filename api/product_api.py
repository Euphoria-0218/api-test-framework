"""商品域接口对象。"""
from .base_api import BaseApi


class ProductApi(BaseApi):
    PREFIX = "/api/products"

    def list(self, **params):
        return self.client.get(self.PREFIX, params=params)

    def detail(self, product_id):
        return self.client.get("%s/%s" % (self.PREFIX, product_id))
