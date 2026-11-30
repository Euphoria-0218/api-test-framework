"""HTTP 请求封装：负责会话、重试、token 刷新和日志。

职责：
1. 统一 base_url、超时、日志、Allure 报告；
2. 连接层失败/5xx 自动重试（requests HTTPAdapter + urllib3 Retry）；
3. 收到 401 且持有 refresh_token 时，自动刷新 token 并重试一次（token 自动刷新）；
4. 持有当前 access_token / refresh_token，自动注入 Authorization 头。
"""
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .allure_step import attach, step
from .exceptions import AutoRefreshError
from .logger import log
from .response import Response


class HttpClient:
    def __init__(self, base_url, timeout=10, retry=None):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        retry = retry or {"max": 2, "backoff": 0.5}

        self.session = requests.Session()
        adapter = HTTPAdapter(max_retries=Retry(
            total=retry.get("max", 2),
            connect=retry.get("max", 2),
            read=retry.get("max", 2),
            backoff_factor=retry.get("backoff", 0.5),
            status_forcelist=[500, 502, 503, 504],
            allowed_methods=frozenset(["GET", "POST", "PUT", "DELETE", "HEAD"]),
        ))
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        self.access_token = None
        self.refresh_token = None
        self.refresh_endpoint = "/api/auth/refresh"

    def set_tokens(self, access_token=None, refresh_token=None):
        self.access_token = access_token
        self.refresh_token = refresh_token

    def _headers(self, extra=None):
        headers = {"Content-Type": "application/json"}
        if self.access_token:
            headers["Authorization"] = "Bearer %s" % self.access_token
        if extra:
            headers.update(extra)
        return headers

    def request(self, method, path, json=None, params=None, _allow_refresh=True):
        url = self.base_url + path
        with step("%s %s" % (method, path)):
            started = time.time()
            resp = self.session.request(method, url, json=json, params=params,
                                        headers=self._headers(), timeout=self.timeout)
            log.info("%s %s -> %s (%.3fs)", method, path, resp.status_code, time.time() - started)
            attach("%s %s 响应" % (method, path), "status=%s\n%s" % (resp.status_code, resp.text[:2000]))

            # token 自动刷新：401 且持有 refresh_token 时，刷新后重试一次
            if resp.status_code == 401 and _allow_refresh and self.refresh_token:
                log.info("收到 401，尝试自动刷新 token 后重试一次")
                self._auto_refresh()
                resp = self.session.request(method, url, json=json, params=params,
                                            headers=self._headers(), timeout=self.timeout)
                attach("%s %s 重试响应" % (method, path), "status=%s\n%s" % (resp.status_code, resp.text[:2000]))
            return resp

    def _auto_refresh(self):
        resp = self.session.post(
            self.base_url + self.refresh_endpoint,
            json={"refresh_token": self.refresh_token},
            headers=self._headers(),
            timeout=self.timeout,
        )
        if resp.status_code != 200:
            raise AutoRefreshError("token 自动刷新失败：%s %s" % (resp.status_code, resp.text))
        data = resp.json().get("data", {})
        if data.get("access_token"):
            self.access_token = data["access_token"]
        if data.get("refresh_token"):
            self.refresh_token = data["refresh_token"]

    def get(self, path, **kwargs):
        return Response(self.request("GET", path, **kwargs))

    def post(self, path, **kwargs):
        return Response(self.request("POST", path, **kwargs))

    def put(self, path, **kwargs):
        return Response(self.request("PUT", path, **kwargs))

    def delete(self, path, **kwargs):
        return Response(self.request("DELETE", path, **kwargs))
