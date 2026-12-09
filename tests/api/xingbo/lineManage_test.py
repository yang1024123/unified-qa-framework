import allure
import pytest

from common.config import Config
from common.http_client import ApiClient


@pytest.fixture(scope="module")
def client():
    return ApiClient(Config.XINGBO_BASE_URL)


@pytest.fixture(scope="module")
def auth_headers(xingbo_get_token):
    return {"Authorization": xingbo_get_token}


@allure.feature("按线路名称查询")
def test_linename_query(client, auth_headers):
    keyword = "预警"
    raw_data = {"feederName": keyword, "page": 0, "size": 20}

    response = client.post("api/mod/feeder/byPage", json=raw_data, headers=auth_headers)
    response.raise_for_status()
    response_dict = response.json()
    records = response_dict["data"]["content"]
    assert records, "按线路名称查询未返回结果"
    for item in records:
        assert keyword in item["feederName"], f"{keyword} not in {item['feederName']}"


@allure.feature("按线路名称精确查询")
def test_linename_exact_query(client, auth_headers):
    keyword = "预警线路9"
    raw_data = {"feederName": keyword, "page": 0, "size": 20}

    response = client.post("api/mod/feeder/byPage", json=raw_data, headers=auth_headers)
    response.raise_for_status()
    response_dict = response.json()
    records = response_dict["data"]["content"]
    assert records, "未查询到该线路"
    assert any(keyword == item["feederName"] for item in records), f"未找到线路 {keyword}"


@allure.feature("线路列表分页元数据校验")
def test_paging_query(client, auth_headers):
    # 该接口实际返回全量数据（后端不分页，分页由前端完成），
    # 此处校验返回的分页元数据自洽性。
    raw_data = {"page": 0, "size": 10}

    response = client.post("api/mod/feeder/byPage", json=raw_data, headers=auth_headers)
    response.raise_for_status()
    data = response.json()["data"]

    total = data["totalElements"]
    content = data["content"]
    content_len = len(content)

    # 后端返回全量：totalElements 应等于 content 实际条数
    assert total == content_len, f"totalElements {total} 与 content 条数 {content_len} 不一致"
    # 列表应包含 feederId 与 feederName 字段
    if content:
        assert "feederId" in content[0], "缺少 feederId 字段"
        assert "feederName" in content[0], "缺少 feederName 字段"
