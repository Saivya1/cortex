# [BROWSER/VISION]: Playwright Multi-Modal Vision & DOM Interactive Execution Engine

### 🚀 Goal
Integrate an async Playwright browser engine driven by multimodal LLM vision to inspect complex web applications, click dynamic UI elements, fill forms, and verify visual states.

### 📝 Technical Specification
- Create `cortex/browser_vision.py` wrapping Playwright headless browser instance.
- Provide tools: `browser_navigate(url)`, `browser_click_coordinate(x, y)`, `browser_take_screenshot()`, `browser_fill_input(selector, text)`.
- Use vision model to analyze screenshots and return bounding box coordinates for UI interactions.
