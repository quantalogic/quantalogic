"""Tools backed by the AI/ML API Toolbox (https://tools.aimlapi.com).

Two tools share one client:

- ``AimlApiSearchTool``: web search (Toolbox tool ``web/search``)
- ``AimlApiFetchTool``: read a web page as Markdown (Toolbox tool ``tinyfish/fetch``)

Both read the API key from ``AIMLAPI_API_KEY``. The key is only ever sent to
``https://tools.aimlapi.com``; redirects are not followed.
"""

import os
from typing import Any
from urllib.parse import urlparse

import requests

from quantalogic_react.quantalogic.tools.tool import Tool, ToolArgument

AIMLAPI_TOOLBOX_BASE_URL = "https://tools.aimlapi.com"
AIMLAPI_TOOLBOX_HOST = "tools.aimlapi.com"
AIMLAPI_API_KEY_ENV = "AIMLAPI_API_KEY"


def run_aimlapi_tool(
    tool_id: str,
    tool_input: dict[str, Any],
    base_url: str = AIMLAPI_TOOLBOX_BASE_URL,
    timeout: int = 60,
    max_cost_usd: float | None = None,
) -> Any:
    """Run one AI/ML API Toolbox tool and return its ``output``.

    Args:
        tool_id: Toolbox tool id, e.g. ``web/search``
        tool_input: Input arguments of the tool
        base_url: Toolbox base URL, must be https://tools.aimlapi.com
        timeout: Request timeout in seconds
        max_cost_usd: Spending cap for tools priced by their result

    Raises:
        RuntimeError: If the key is missing, the host is not the Toolbox host,
            or the run fails
    """
    parsed = urlparse(base_url)
    if parsed.scheme != "https" or parsed.hostname != AIMLAPI_TOOLBOX_HOST:
        raise RuntimeError(f"Refusing to send the AI/ML API key to {base_url}")

    api_key = os.getenv(AIMLAPI_API_KEY_ENV)
    if not api_key:
        raise RuntimeError(f"{AIMLAPI_API_KEY_ENV} environment variable is not set")

    payload: dict[str, Any] = {"tool": tool_id, "input": tool_input}
    if max_cost_usd is not None:
        payload["max_cost_usd"] = max_cost_usd

    response = requests.post(
        f"https://{AIMLAPI_TOOLBOX_HOST}/v1/tools/run",
        json=payload,
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=timeout,
        allow_redirects=False,
    )
    if response.is_redirect or 300 <= response.status_code < 400:
        raise RuntimeError(f"Unexpected redirect from AI/ML API Toolbox ({response.status_code})")
    try:
        data = response.json()
    except ValueError:
        raise RuntimeError(f"AI/ML API Toolbox returned HTTP {response.status_code}")
    if response.status_code >= 400 or "error" in data:
        error = data.get("error")
        message = error.get("message") if isinstance(error, dict) else error
        raise RuntimeError(f"AI/ML API Toolbox error: {message or response.status_code}")
    if data.get("is_error") or data.get("status") not in (None, "completed"):
        raise RuntimeError(f"AI/ML API Toolbox run {tool_id} failed: {data.get('status')}")
    return data.get("output")


class AimlApiSearchTool(Tool):
    """Web search through the AI/ML API Toolbox.

    Example usage:
    ```python
    tool = AimlApiSearchTool()
    print(tool.execute(query="machine learning", max_results=5))
    ```
    """

    name: str = "aimlapi_search_tool"
    need_post_process: bool = False
    description: str = (
        "Searches the web through the AI/ML API Toolbox and returns titles, URLs and snippets. "
        "Requires AIMLAPI_API_KEY."
    )
    arguments: list = [
        ToolArgument(
            name="query",
            arg_type="string",
            description="The search query to execute",
            required=True,
            example="machine learning",
        ),
        ToolArgument(
            name="max_results",
            arg_type="int",
            description="Number of results to return (1-20)",
            required=False,
            default="5",
            example="5",
        ),
    ]

    def execute(self, query: str, max_results: int = 5) -> str:
        """Run a web search and return formatted results.

        Raises:
            ValueError: If any parameter is invalid
            RuntimeError: If the API request fails or the key is missing
        """
        if not query or not str(query).strip():
            raise ValueError("Query must be a non-empty string")
        try:
            max_results = int(max_results)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid number of results: {str(e)}")
        if max_results < 1 or max_results > 20:
            raise ValueError("Number of results must be between 1 and 20")

        output = run_aimlapi_tool("web/search", {"query": str(query), "max_results": max_results})
        results = (output or {}).get("results") or []
        if not results:
            return "No results found"

        lines = []
        for idx, result in enumerate(results, 1):
            lines.append(f"{idx}. {result.get('title', 'No title')}")
            lines.append(f"   {result.get('url', 'No URL')}")
            lines.append(f"   {result.get('snippet', 'No description')}")
            lines.append("")
        return "\n".join(lines).rstrip()


class AimlApiFetchTool(Tool):
    """Read a web page as Markdown through the AI/ML API Toolbox.

    Example usage:
    ```python
    tool = AimlApiFetchTool()
    print(tool.execute(url="https://example.com"))
    ```
    """

    name: str = "aimlapi_fetch_tool"
    need_post_process: bool = False
    description: str = (
        "Fetches a web page through the AI/ML API Toolbox and returns its content as Markdown. "
        "Requires AIMLAPI_API_KEY."
    )
    arguments: list = [
        ToolArgument(
            name="url",
            arg_type="string",
            description="The http(s) URL of the page to read",
            required=True,
            example="https://example.com",
        ),
    ]

    def execute(self, url: str) -> str:
        """Fetch a page and return its Markdown content.

        Raises:
            ValueError: If the URL is invalid
            RuntimeError: If the API request fails or the key is missing
        """
        parsed = urlparse(str(url or ""))
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("URL must be an absolute http(s) URL")

        output = run_aimlapi_tool(
            "tinyfish/fetch",
            {"urls": [str(url)], "format": "markdown"},
            max_cost_usd=0.01,
        )
        pages = (output or {}).get("results") or []
        if not pages:
            errors = (output or {}).get("errors") or []
            raise RuntimeError(f"Could not fetch {url}: {errors or 'no content'}")
        page = pages[0]
        title = page.get("title")
        text = page.get("text") or ""
        return f"# {title}\n\n{text}" if title else text


if __name__ == "__main__":
    print(AimlApiSearchTool().execute(query="Python programming", max_results=3))
