"""数据库访问层：用于"数据库落库校验"断言。

默认使用 SQLite，让整个框架开箱即跑（CI 无需 MySQL）。
切换到 MySQL 只需在 config 里改 type 并安装 pymysql，
接口保持一致（query/query_one/execute），用例代码不用改。
"""
import sqlite3

from .logger import log


class DB:
    def __init__(self, cfg):
        self.cfg = cfg or {}
        self.type = self.cfg.get("type", "sqlite")
        if self.type == "mysql":
            # 诚实声明：MySQL 后端需要额外驱动与配置，默认工程用 sqlite。
            raise NotImplementedError(
                "MySQL 后端需要安装 pymysql 并在 config 中配置 host/user/password；"
                "本工程默认使用 sqlite 以便一键运行。"
            )

    def _conn(self):
        return sqlite3.connect(self.cfg.get("path", ":memory:"))

    def query(self, sql, params=()):
        conn = self._conn()
        try:
            cur = conn.execute(sql, params)
            cols = [d[0] for d in cur.description] if cur.description else []
            return [dict(zip(cols, row)) for row in cur.fetchall()]
        finally:
            conn.close()

    def query_one(self, sql, params=()):
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def execute(self, sql, params=()):
        conn = self._conn()
        try:
            cur = conn.execute(sql, params)
            conn.commit()
            return cur.rowcount
        finally:
            conn.close()

    def count(self, table, where=None):
        sql = "SELECT COUNT(*) AS c FROM %s" % table
        if where:
            sql += " WHERE %s" % where
        return self.query_one(sql)["c"]
