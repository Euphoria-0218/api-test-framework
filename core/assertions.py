"""断言封装：让用例读起来像一句业务话，而不是一堆 assert。

失败信息都带"期望/实际"，落到 Allure 报告里能直接定位。
"""


def assert_status(resp, expected):
    resp.assert_status(expected)
    return resp


def assert_code(resp, expected):
    resp.assert_code(expected)
    return resp


def _get(obj, path):
    """按点路径取值：data.id、data.items、data[0].name。"""
    for key in path.split("."):
        if isinstance(obj, list):
            obj = obj[int(key)]
        else:
            obj = obj[key]
    return obj


def assert_field(resp, path, expected=None):
    value = _get(resp.body, path)
    if expected is not None and value != expected:
        raise AssertionError("字段 %s 期望 %r，实际 %r" % (path, expected, value))
    return value


def assert_field_type(resp, path, typ):
    value = _get(resp.body, path)
    if not isinstance(value, typ):
        raise AssertionError("字段 %s 期望类型 %s，实际 %s（值 %r）" % (path, typ.__name__, type(value).__name__, value))
    return value


def assert_contains(resp, path, expected):
    value = _get(resp.body, path)
    if expected not in value:
        raise AssertionError("字段 %s 期望包含 %r，实际 %r" % (path, expected, value))
    return value


def assert_db_row(db, table, where, expect_exists=True):
    """数据库落库校验：断言某表某条件是否有记录。"""
    row = db.query_one("SELECT * FROM %s WHERE %s" % (table, where))
    if expect_exists and row is None:
        raise AssertionError("数据库断言失败：%s WHERE %s 无记录" % (table, where))
    if not expect_exists and row is not None:
        raise AssertionError("数据库断言失败：%s WHERE %s 不应有记录" % (table, where))
    return row
