import asyncio
import json
import base64
from typing import Dict, Any, List, Optional
from pathlib import Path
from cortex.tools.base import registry, ToolResult

try:
    from playwright.async_api import async_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    HAS_PLAYWRIGHT = False

_PLAYWRIGHT_BROWSER = None
_PLAYWRIGHT_CONTEXT = None
_PLAYWRIGHT_PAGE = None


async def _get_browser():
    global _PLAYWRIGHT_BROWSER, _PLAYWRIGHT_CONTEXT, _PLAYWRIGHT_PAGE
    if _PLAYWRIGHT_BROWSER is None:
        playwright = await async_playwright().start()
        _PLAYWRIGHT_BROWSER = await playwright.chromium.launch(headless=True)
        _PLAYWRIGHT_CONTEXT = await _PLAYWRIGHT_BROWSER.new_context()
        _PLAYWRIGHT_PAGE = await _PLAYWRIGHT_CONTEXT.new_page()
    return _PLAYWRIGHT_PAGE


def _run_async(coro):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


@registry.register(
    name="browser_navigate",
    description="Navigate to a URL and return page content using Playwright (full browser automation).",
    parameters={
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "URL to navigate to."},
            "wait_for": {"type": "string", "description": "Optional selector to wait for before returning."},
            "timeout": {"type": "integer", "description": "Timeout in milliseconds (default 30000)."}
        },
        "required": ["url"]
    },
    is_dangerous=False
)
def browser_navigate(url: str, wait_for: str = None, timeout: int = 30000) -> ToolResult:
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed. Run: pip install playwright && playwright install")
    
    async def _navigate():
        page = await _get_browser()
        await page.goto(url, timeout=timeout)
        if wait_for:
            await page.wait_for_selector(wait_for, timeout=timeout)
        content = await page.content()
        title = await page.title()
        return {"title": title, "content": content, "url": page.url}
    
    try:
        result = _run_async(_navigate())
        output = f"Title: {result['title']}\nURL: {result['url']}\n\nContent (first 5000 chars):\n{result['content'][:5000]}"
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="browser_click",
    description="Click an element on the current page using CSS selector.",
    parameters={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector of element to click."},
            "wait_for": {"type": "string", "description": "Optional selector to wait for after click."}
        },
        "required": ["selector"]
    },
    is_dangerous=False
)
def browser_click(selector: str, wait_for: str = None) -> ToolResult:
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed")
    
    async def _click():
        page = await _get_browser()
        await page.click(selector)
        if wait_for:
            await page.wait_for_selector(wait_for)
        return {"url": page.url, "title": await page.title()}
    
    try:
        result = _run_async(_click())
        return ToolResult(success=True, output=f"Clicked {selector}. Now at: {result['url']}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="browser_type",
    description="Type text into an input field using CSS selector.",
    parameters={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector of input element."},
            "text": {"type": "string", "description": "Text to type."},
            "delay": {"type": "integer", "description": "Delay between keystrokes in ms (default 50)."}
        },
        "required": ["selector", "text"]
    },
    is_dangerous=False
)
def browser_type(selector: str, text: str, delay: int = 50) -> ToolResult:
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed")
    
    async def _type():
        page = await _get_browser()
        await page.fill(selector, "")
        await page.type(selector, text, delay=delay)
        return {"value": await page.input_value(selector)}
    
    try:
        _run_async(_type())
        return ToolResult(success=True, output=f"Typed into {selector}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="browser_screenshot",
    description="Take a screenshot of the current page or specific element.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to save screenshot."},
            "selector": {"type": "string", "description": "Optional CSS selector for element screenshot."},
            "full_page": {"type": "boolean", "description": "Capture full page (default false)."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def browser_screenshot(path: str, selector: str = None, full_page: bool = False) -> ToolResult:
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed")
    
    async def _screenshot():
        page = await _get_browser()
        if selector:
            element = await page.query_selector(selector)
            if element:
                await element.screenshot(path=path)
            else:
                raise ValueError(f"Element not found: {selector}")
        else:
            await page.screenshot(path=path, full_page=full_page)
        return {"path": path}
    
    try:
        _run_async(_screenshot())
        return ToolResult(success=True, output=f"Screenshot saved to {path}")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="browser_evaluate",
    description="Execute JavaScript in the browser context and return result.",
    parameters={
        "type": "object",
        "properties": {
            "script": {"type": "string", "description": "JavaScript code to execute."}
        },
        "required": ["script"]
    },
    is_dangerous=False
)
def browser_evaluate(script: str) -> ToolResult:
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed")
    
    async def _evaluate():
        page = await _get_browser()
        return await page.evaluate(script)
    
    try:
        result = _run_async(_evaluate())
        return ToolResult(success=True, output=json.dumps(result, indent=2, default=str))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="browser_get_text",
    description="Extract text content from elements matching CSS selector.",
    parameters={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector."},
            "all": {"type": "boolean", "description": "Return all matches (default false)."}
        },
        "required": ["selector"]
    },
    is_dangerous=False
)
def browser_get_text(selector: str, all: bool = False) -> ToolResult:
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed")
    
    async def _get_text():
        page = await _get_browser()
        if all:
            elements = await page.query_selector_all(selector)
            texts = []
            for el in elements:
                text = await el.text_content()
                if text:
                    texts.append(text.strip())
            return texts
        else:
            element = await page.query_selector(selector)
            if element:
                return await element.text_content()
            return None
    
    try:
        result = _run_async(_get_text())
        if isinstance(result, list):
            output = "\n".join(f"- {t}" for t in result if t)
        else:
            output = result or "No text found"
        return ToolResult(success=True, output=output)
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="browser_wait",
    description="Wait for a selector, navigation, or timeout.",
    parameters={
        "type": "object",
        "properties": {
            "selector": {"type": "string", "description": "CSS selector to wait for."},
            "state": {"type": "string", "description": "Wait state: attached, detached, visible, hidden (default visible)."},
            "timeout": {"type": "integer", "description": "Timeout in ms (default 30000)."}
        },
        "required": []
    },
    is_dangerous=False
)
def browser_wait(selector: str = None, state: str = "visible", timeout: int = 30000) -> ToolResult:
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed")
    
    async def _wait():
        page = await _get_browser()
        if selector:
            await page.wait_for_selector(selector, state=state, timeout=timeout)
        else:
            await page.wait_for_timeout(timeout)
        return {"url": page.url}
    
    try:
        _run_async(_wait())
        return ToolResult(success=True, output=f"Wait completed")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="browser_close",
    description="Close the browser and clean up resources.",
    parameters={"type": "object", "properties": {}, "required": []},
    is_dangerous=False
)
def browser_close() -> ToolResult:
    global _PLAYWRIGHT_BROWSER, _PLAYWRIGHT_CONTEXT, _PLAYWRIGHT_PAGE
    
    if not HAS_PLAYWRIGHT:
        return ToolResult(success=False, output="", error="Playwright not installed")
    
    async def _close():
        global _PLAYWRIGHT_BROWSER, _PLAYWRIGHT_CONTEXT, _PLAYWRIGHT_PAGE
        if _PLAYWRIGHT_PAGE:
            await _PLAYWRIGHT_PAGE.close()
            _PLAYWRIGHT_PAGE = None
        if _PLAYWRIGHT_CONTEXT:
            await _PLAYWRIGHT_CONTEXT.close()
            _PLAYWRIGHT_CONTEXT = None
        if _PLAYWRIGHT_BROWSER:
            await _PLAYWRIGHT_BROWSER.close()
            _PLAYWRIGHT_BROWSER = None
    
    try:
        _run_async(_close())
        return ToolResult(success=True, output="Browser closed")
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))