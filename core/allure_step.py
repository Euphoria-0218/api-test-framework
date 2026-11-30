"""Allure 兼容层。

设计取舍：Allure 是可选依赖。装了 allure-pytest 就走 step/attach，
没装则退化为空操作，保证普通 `pytest` 也能跑，不因缺报告库而失败。
"""
from contextlib import contextmanager

try:
    import allure  # type: ignore
except ImportError:  # pragma: no cover - 取决于环境是否安装
    allure = None


@contextmanager
def step(title):
    if allure is not None:
        with allure.step(title):
            yield
    else:
        yield


def attach(name, body):
    if allure is not None:
        allure.attach(str(body), name=name)
