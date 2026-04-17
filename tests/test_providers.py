"""Provider测试用例."""

import pytest

from stock_collector.providers import get_provider, list_providers


def test_list_providers():
    """测试列出所有Provider."""
    providers = list_providers()
    assert isinstance(providers, list)
    assert len(providers) > 0
    assert "mairuiapi" in providers
    assert "eastmoney" in providers


def test_get_provider():
    """测试获取Provider实例."""
    provider = get_provider("mairuiapi")
    assert provider is not None
    assert provider.name == "mairuiapi"
    
    provider = get_provider("eastmoney")
    assert provider is not None
    assert provider.name == "eastmoney"


def test_get_invalid_provider():
    """测试获取不存在的Provider."""
    with pytest.raises(ValueError):
        get_provider("invalid_provider")


def test_provider_get_tasks():
    """测试获取任务列表."""
    provider = get_provider("mairuiapi")
    tasks = provider.get_tasks()
    assert isinstance(tasks, list)
    assert len(tasks) > 0
    
    # 检查任务格式
    for task in tasks:
        assert "name" in task
        assert "endpoint" in task
        assert "method" in task


def test_provider_build_request():
    """测试构建请求."""
    provider = get_provider("mairuiapi")
    tasks = provider.get_tasks()
    
    if tasks:
        task = tasks[0]
        request_params = provider.build_request(task)
        assert "url" in request_params
        assert "method" in request_params

