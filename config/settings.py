"""全局配置：读取 config/environments.yaml，按环境切换。

- 环境变量 TEST_ENV 决定加载哪个环境（默认 dev）。
- 环境变量 BASE_URL 可覆盖 base_url，方便 CI 或本地指向被测服务。
"""
import os
from pathlib import Path

import yaml

_CONFIG_DIR = Path(__file__).resolve().parent
_ENV = os.environ.get("TEST_ENV", "dev")


class Settings:
    def __init__(self):
        raw = yaml.safe_load((_CONFIG_DIR / "environments.yaml").read_text(encoding="utf-8"))
        common = raw.get("common", {}) or {}
        env = raw.get("environments", {}).get(_ENV, {}) or {}

        self.env = _ENV
        self.base_url = os.environ.get("BASE_URL") or env.get("base_url", "http://127.0.0.1:8000")
        self.timeout = int(common.get("timeout", 10))
        self.retry = dict(common.get("retry", {"max": 2, "backoff": 0.5}) or {})
        self.account = dict(env.get("account", {}) or common.get("account", {}) or {})
        self.db = dict(common.get("db", {}) or {})


settings = Settings()
