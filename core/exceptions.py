"""框架自定义异常，便于在报告中一眼看出失败类型。"""


class FrameworkError(Exception):
    """框架通用异常基类。"""


class HTTPStatusError(FrameworkError):
    """HTTP 状态码断言失败。"""


class BusinessCodeError(FrameworkError):
    """业务码断言失败。"""


class AutoRefreshError(FrameworkError):
    """token 自动刷新失败。"""
