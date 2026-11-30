"""订单域接口对象。"""
from .base_api import BaseApi


class OrderApi(BaseApi):
    PREFIX = "/api/orders"

    def create(self, payload):
        return self.client.post(self.PREFIX, json=payload)

    def list(self, **params):
        return self.client.get(self.PREFIX, params=params)

    def detail(self, order_id):
        return self.client.get("%s/%s" % (self.PREFIX, order_id))

    def cancel(self, order_id):
        return self.client.post("%s/%s/cancel" % (self.PREFIX, order_id))
