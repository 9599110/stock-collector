"""HTTP客户端测试用例."""

import pytest

from stock_collector.core import HttpClient


def test_http_client_init():
    """测试HTTP客户端初始化."""
    client = HttpClient()
    assert client is not None
    assert client.timeout > 0
    client.close()


def test_http_client_with_proxy():
    """测试带代理的HTTP客户端."""
    client = HttpClient(proxy="127.0.0.1:8080")
    assert len(client.proxies_list) > 0
    client.close()


def test_http_client_context_manager():
    """测试上下文管理器."""
    with HttpClient() as client:
        assert client is not None
    # 客户端应该已自动关闭


def test_http_client_get_stats():
    """测试获取统计信息."""
    client = HttpClient()
    stats = client.get_stats()
    assert "total_requests" in stats
    assert "success_count" in stats
    assert "fail_count" in stats
    assert "success_rate" in stats
    client.close()

