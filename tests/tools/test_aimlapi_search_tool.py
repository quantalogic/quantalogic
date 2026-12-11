"""Tests for the AI/ML API Toolbox tools."""

from unittest.mock import MagicMock, patch

import pytest

from quantalogic_react.quantalogic.tools import AimlApiFetchTool, AimlApiSearchTool
from quantalogic_react.quantalogic.tools import aimlapi_search_tool as module

POST = "quantalogic_react.quantalogic.tools.aimlapi_search_tool.requests.post"


def _response(status=201, payload=None, is_redirect=False):
    response = MagicMock()
    response.status_code = status
    response.is_redirect = is_redirect
    response.json.return_value = payload or {}
    return response


@pytest.fixture
def aimlapi_key(monkeypatch):
    monkeypatch.setenv("AIMLAPI_API_KEY", "test-aimlapi-key")


def test_search_sends_key_only_to_toolbox_host(aimlapi_key):
    payload = {
        "status": "completed",
        "is_error": False,
        "output": {"results": [{"title": "T", "url": "https://a.example", "snippet": "S"}]},
    }
    with patch(POST, return_value=_response(payload=payload)) as post:
        result = AimlApiSearchTool().execute(query="quantalogic", max_results=3)

    url = post.call_args.args[0]
    kwargs = post.call_args.kwargs
    assert url == "https://tools.aimlapi.com/v1/tools/run"
    assert kwargs["headers"] == {"Authorization": "Bearer test-aimlapi-key"}
    assert kwargs["allow_redirects"] is False
    assert kwargs["json"] == {"tool": "web/search", "input": {"query": "quantalogic", "max_results": 3}}
    assert "1. T" in result and "https://a.example" in result and "S" in result


def test_fetch_returns_markdown(aimlapi_key):
    payload = {
        "status": "completed",
        "output": {"results": [{"title": "Example Domain", "text": "Body text"}], "errors": []},
    }
    with patch(POST, return_value=_response(payload=payload)) as post:
        result = AimlApiFetchTool().execute(url="https://example.com")

    kwargs = post.call_args.kwargs
    assert post.call_args.args[0] == "https://tools.aimlapi.com/v1/tools/run"
    assert kwargs["json"]["tool"] == "tinyfish/fetch"
    assert kwargs["json"]["input"] == {"urls": ["https://example.com"], "format": "markdown"}
    assert kwargs["json"]["max_cost_usd"] > 0
    assert result == "# Example Domain\n\nBody text"


def test_redirect_is_not_followed(aimlapi_key):
    redirect = _response(status=302, is_redirect=True)
    with patch(POST, return_value=redirect) as post:
        with pytest.raises(RuntimeError, match="redirect"):
            AimlApiSearchTool().execute(query="x")
    assert post.call_count == 1
    assert post.call_args.kwargs["allow_redirects"] is False


@pytest.mark.parametrize(
    "base_url",
    [
        "https://evil.example.com",
        "https://tools.aimlapi.com.evil.example",
        "http://tools.aimlapi.com",
        "https://api.aimlapi.com",
    ],
)
def test_key_never_sent_to_other_hosts(aimlapi_key, base_url):
    with patch(POST) as post:
        with pytest.raises(RuntimeError, match="Refusing"):
            module.run_aimlapi_tool("web/search", {"query": "x"}, base_url=base_url)
    post.assert_not_called()


def test_missing_key(monkeypatch):
    monkeypatch.delenv("AIMLAPI_API_KEY", raising=False)
    with patch(POST) as post:
        with pytest.raises(RuntimeError, match="AIMLAPI_API_KEY"):
            AimlApiSearchTool().execute(query="x")
    post.assert_not_called()


def test_api_error_is_raised(aimlapi_key):
    payload = {"error": {"message": "Invalid key"}}
    with patch(POST, return_value=_response(status=401, payload=payload)):
        with pytest.raises(RuntimeError, match="Invalid key"):
            AimlApiSearchTool().execute(query="x")


def test_tools_registered_for_custom_agents():
    from quantalogic_react.quantalogic.create_custom_agent import TOOL_IMPORTS

    assert "aimlapi_search" in TOOL_IMPORTS
    assert "aimlapi_fetch" in TOOL_IMPORTS
