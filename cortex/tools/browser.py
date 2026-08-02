import re
import requests
from cortex.tools.base import registry, ToolResult

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False

@registry.register(
    name="browse_webpage",
    description="Fetch and parse text content, headings, and links from a web URL.",
    parameters={
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "Web URL to fetch and parse."}
        },
        "required": ["url"]
    },
    is_dangerous=False
)
def browse_webpage(url: str) -> ToolResult:
    try:
        if not url.startswith("http"):
            url = f"https://{url}"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        res = requests.get(url, headers=headers, timeout=15)
        if res.status_code != 200:
            return ToolResult(success=False, output="", error=f"HTTP Error {res.status_code}")

        if HAS_BS4:
            soup = BeautifulSoup(res.text, "html.parser")
            for script in soup(["script", "style", "nav", "footer"]):
                script.extract()
            title = soup.title.string if soup.title else "No Title"
            text = soup.get_text(separator="\n")
        else:
            # Fallback regex parser
            title_match = re.search(r"<title>(.*?)</title>", res.text, re.IGNORECASE)
            title = title_match.group(1) if title_match else "No Title"
            text = re.sub(r"<[^>]+>", "\n", res.text)

        lines = [line.strip() for line in text.splitlines() if line.strip()]
        clean_text = "\n".join(lines[:100])

        output = f"Title: {title}\nURL: {url}\n\nContent:\n{clean_text}"
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
