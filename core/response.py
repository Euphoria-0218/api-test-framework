"""统一响应对象：把 requests.Response 包一层，提供业务友好的访问方法。

这是"断言覆盖状态码 + 业务码 + 关键字段"的基础——用例里只跟 Response 打交道，
不直接碰 requests 的细节。
"""
from .exceptions import HTTPStatusError, BusinessCodeError


class Response:
    def __init__(self, resp):
        self.resp = resp
        self.status_code = resp.status_code
        self.elapsed = getattr(resp, "elapsed", None)
        self._body = None

    @property
    def body(self):
        """JSON 响应体（非 JSON 时为 None），懒解析 + 缓存。"""
        if self._body is None:
            try:
                self._body = self.resp.json()
            except ValueError:
                self._body = None
        return self._body

    @property
    def code(self):
        b = self.body
        return b.get("code") if isinstance(b, dict) else None

    @property
    def data(self):
        b = self.body
        return b.get("data") if isinstance(b, dict) else None

    @property
    def message(self):
        b = self.body
        return b.get("message") if isinstance(b, dict) else None

    def assert_status(self, expected):
        if self.status_code != expected:
            raise HTTPStatusError("期望状态码 %s，实际 %s，响应：%s" % (expected, self.status_code, self.body))
        return self

    def assert_code(self, expected):
        if self.code != expected:
            raise BusinessCodeError("期望业务码 %s，实际 %s，响应：%s" % (expected, self.code, self.body))
        return self
