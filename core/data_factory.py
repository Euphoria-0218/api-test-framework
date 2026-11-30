"""测试数据工厂：生成不重复、可识别的随机测试数据。

随机数据解决两个问题：
1. 用例可重复执行（不依赖固定的用户名/订单）；
2. 并行或多次跑不会互相污染。
"""
import random
import string
import time


def _suffix():
    return "%d_%s" % (int(time.time() * 1000) % 100000000, "".join(random.choices(string.ascii_lowercase, k=4)))


def random_username(prefix="user"):
    return "%s_%s" % (prefix, _suffix())


def random_email(prefix="user"):
    return "%s@example.com" % random_username(prefix)


def random_password(length=10):
    base = string.ascii_letters + string.digits
    # 保证至少包含大小写字母和数字，规避"弱密码"校验
    return "Aa1" + "".join(random.choices(base, k=length))
