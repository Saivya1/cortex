import requests
from typing import Dict, Any, List
from cortex.tools.base import registry, ToolResult

@registry.register(
    name="web_search",
    description="Search the web for current information, news, or real-time data. Use when the user asks about recent events, current prices, weather, or anything that requires up-to-date information.",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search query string."
            },
            "num_results": {
                "type": "integer",
                "description": "Number of results to return (default 5, max 10)."
            }
        },
        "required": ["query"]
    },
    is_dangerous=False
)
def web_search(query: str, num_results: int = 5) -> ToolResult:
    try:
        # Using DuckDuckGo HTML search (no API key required)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        params = {"q": query, "nojs": "1", "nl": "en-US"}
        response = requests.get("https://html.duckduckgo.com/html/", params=params, headers=headers, timeout=15)

        if response.status_code != 200:
            return ToolResult(success=False, output="", error=f"Search failed with status {response.status_code}")

        # Parse results from HTML
        results = []
        import re
        result_blocks = re.findall(r'class="result__body"[^>]*>(.*?)</div>\s*</div>\s*</div>', response.text, re.DOTALL)
        if not result_blocks:
            result_blocks = re.findall(r'class="results__item[^"]*"[^>]*>(.*?)</div>\s*(?:</div>\s*)?</article>', response.text, re.DOTALL)

        for block in result_blocks[:num_results]:
            title_match = re.search(r'class="result__a"[^>]*>(.*?)</a>', block, re.DOTALL)
            url_match = re.search(r'href="(https?://[^"]+)"', block)
            snippet_match = re.search(r'class="result__snippet[^"]*"[^>]*>(.*?)</a>', block, re.DOTALL)

            if title_match and url_match:
                title = re.sub(r'<[^>]+>', '', title_match.group(1)).strip()
                url = url_match.group(1)
                snippet = re.sub(r'<[^>]+>', '', snippet_match.group(1)).strip() if snippet_match else ""
                results.append({"title": title, "url": url, "snippet": snippet})

        if not results:
            # Fallback: try alternative parsing
            links = re.findall(r'<a[^>]*class="result__a"[^>]*>(.*?)</a>', response.text, re.DOTALL)
            urls = re.findall(r'<a[^>]*class="result__a"[^>]*href="(https?://[^"]+)"', response.text)
            snippets = re.findall(r'<a[^>]*class="result__snippet"[^>]*>(.*?)</a>', response.text, re.DOTALL)

            for i, link in enumerate(links[:num_results]):
                title = re.sub(r'<[^>]+>', '', link).strip()
                url = urls[i] if i < len(urls) else ""
                snippet = re.sub(r'<[^>]+>', '', snippets[i]).strip() if i < len(snippets) else ""
                if title and url:
                    results.append({"title": title, "url": url, "snippet": snippet})

        if not results:
            return ToolResult(success=True, output=f"No results found for: {query}")

        output_lines = [f"Search results for: {query}\n"]
        for i, r in enumerate(results, 1):
            output_lines.append(f"{i}. {r['title']}")
            output_lines.append(f"   URL: {r['url']}")
            if r['snippet']:
                output_lines.append(f"   {r['snippet']}")
            output_lines.append("")

        return ToolResult(success=True, output="\n".join(output_lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="fetch_url",
    description="Fetch the content of a specific URL. Use to read webpage content, API responses, or any web resource.",
    parameters={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "The URL to fetch."
            },
            "max_length": {
                "type": "integer",
                "description": "Maximum characters to return (default 5000)."
            }
        },
        "required": ["url"]
    },
    is_dangerous=False
)
def fetch_url(url: str, max_length: int = 5000) -> ToolResult:
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        response = requests.get(url, headers=headers, timeout=15)

        if response.status_code != 200:
            return ToolResult(success=False, output="", error=f"Failed to fetch URL (status {response.status_code})")

        content = response.text[:max_length]
        if len(response.text) > max_length:
            content += f"\n... [Truncated, total length: {len(response.text)} chars]"

        return ToolResult(success=True, output=f"Content from {url}:\n\n{content}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
