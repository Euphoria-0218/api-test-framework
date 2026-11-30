"""所有接口对象的基类：持有 HttpClient 引用。"""


class BaseApi:
    def __init__(self, client):
        self.client = client
