"""认证域接口对象（Page Object 风格）。"""
from .base_api import BaseApi


class AuthApi(BaseApi):
    PREFIX = "/api/auth"

    def register(self, username=None, password=None, email=None):
        payload = {}
        if username is not None:
            payload["username"] = username
        if password is not None:
            payload["password"] = password
        if email is not None:
            payload["email"] = email
        return self.client.post(self.PREFIX + "/register", json=payload)

    def login(self, username, password):
        return self.client.post(self.PREFIX + "/login", json={"username": username, "password": password})

    def refresh(self, refresh_token):
        return self.client.post(self.PREFIX + "/refresh", json={"refresh_token": refresh_token})

    def logout(self):
        return self.client.post(self.PREFIX + "/logout")

    def me(self):
        return self.client.get(self.PREFIX + "/me")
