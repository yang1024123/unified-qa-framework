"""接口层公共 fixture：各业务系统的会话级 token / 授权码。

职责边界
--------
* 只服务 tests/api/ 下的接口用例；UI 用例（tests/ui/）与数据库用例（tests/db/）
  各有自己的 conftest，互不牵连。
* 登录失败必须显式暴露（RuntimeError + allure attach），禁止静默吞异常。
* driver 相关 fixture 一律由根 conftest.py 提供，本文件不碰浏览器。
"""
from __future__ import annotations

import base64

import allure
import pytest
import requests

from common.config import Config
from common.http_client import ApiClient


# ---------------------------------------------------------------------------
# 通用登录：POST 登录 -> 提取 token
# ---------------------------------------------------------------------------
def _login_by_url(url, payload, extractor, name):
    try:
        response = requests.post(url=url, json=payload, timeout=10)
        response.raise_for_status()
        data = response.json()
        token = extractor(data)
        if not token:
            raise ValueError(f"响应中未提取到 token: {data}")
        return token
    except Exception as exc:
        allure.attach(f"登录失败 [{name}]: {exc}", name="Login Error")
        raise RuntimeError(f"[{name}] 登录失败: {exc}") from exc


def _login(client, payload, extractor, name, login_path="login"):
    try:
        response = client.post(login_path, json=payload)
        response.raise_for_status()
        data = response.json()
        token = extractor(data)
        if not token:
            raise ValueError(f"响应中未提取到 token: {data}")
        return token
    except Exception as exc:
        allure.attach(f"登录失败 [{name}]: {exc}", name="Login Error")
        raise RuntimeError(f"[{name}] 登录失败: {exc}") from exc


# ---------------------------------------------------------------------------
# 北京电力科研院 (ztyxsjsji)
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def bjdky_get_authorization():
    client = ApiClient(Config.BJDKY_BASE_URL)
    payload = {"userName": Config.BJDKY_USERNAME, "password": Config.BJDKY_PASSWORD}
    return _login(client, payload, lambda d: d["data"], "bjdky")


# ---------------------------------------------------------------------------
# 新疆定值 (xj_dz) —— token 接口为完整 URL，直接用 requests 请求
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def xjdz_get_token():
    payload = {
        "data": {
            "userAccount": Config.XJDZ_USER_ACCOUNT,
            "passWord": Config.XJDZ_PASSWORD,
            "token": "null",
        }
    }
    return _login_by_url(
        Config.XJDZ_TOKEN_URL, payload,
        lambda d: d["data"]["token"], "xjdz",
    )


# ---------------------------------------------------------------------------
# 行波 (xingbo)：public-key -> RSA 加密密码 -> login
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def xingbo_get_token():
    client = ApiClient(Config.XINGBO_BASE_URL)
    pub_resp = client.post("api/auth/public-key")
    pub_resp.raise_for_status()

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    public_key = serialization.load_der_public_key(
        base64.b64decode(pub_resp.json()["data"])
    )
    enc_pwd = base64.b64encode(
        public_key.encrypt(Config.XINGBO_PASSWORD.encode("utf-8"), padding.PKCS1v15())
    ).decode()

    payload = {
        "account": Config.XINGBO_ACCOUNT,
        "password": enc_pwd,
        "neverExpire": True,
    }

    def extractor(data):
        token = data["data"]["token"]
        return f"{token['tokenType']} {token['accessToken']}"

    return _login(client, payload, extractor, "xingbo", login_path="api/auth/login")
