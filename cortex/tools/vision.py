import os
import base64
from pathlib import Path
from typing import Optional
from cortex.tools.base import registry, ToolResult
from cortex.config import load_config

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False


def _encode_image(path: Path) -> Optional[str]:
    """Encode image as base64 for LLM vision API."""
    try:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception:
        return None


@registry.register(
    name="inspect_image",
    description="Inspect a local image file and retrieve dimensions, format, size, and metadata.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to local image file (PNG, JPG, WEBP, etc.)."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def inspect_image(path: str) -> ToolResult:
    try:
        img_path = Path(path).resolve()
        if not img_path.exists():
            return ToolResult(success=False, output="", error=f"Image file not found: {path}")

        file_size = img_path.stat().st_size
        ext = img_path.suffix.lower()

        info = [
            f"File: {img_path.name}",
            f"Format: {ext.replace('.', '').upper()}",
            f"Size: {file_size / 1024:.2f} KB ({file_size} bytes)",
            f"Path: {img_path}"
        ]

        if HAS_PIL:
            try:
                with Image.open(img_path) as img:
                    info.append(f"Dimensions: {img.width} x {img.height} pixels")
                    info.append(f"Mode: {img.mode}")
                    if hasattr(img, '_getexif') and img._getexif():
                        exif = img._getexif()
                        if exif:
                            info.append(f"EXIF Data: Available ({len(exif)} tags)")
            except Exception as e:
                info.append(f"Image processing error: {e}")

        return ToolResult(success=True, output="\n".join(info))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="inspect_pdf_document",
    description="Inspect and extract text from a local PDF document.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to PDF file."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def inspect_pdf_document(path: str) -> ToolResult:
    try:
        pdf_path = Path(path).resolve()
        if not pdf_path.exists():
            return ToolResult(success=False, output="", error=f"PDF not found: {path}")

        file_size = pdf_path.stat().st_size
        output_lines = [
            f"PDF Document: {pdf_path.name}",
            f"Size: {file_size / 1024:.2f} KB",
        ]

        if HAS_PDFPLUMBER:
            try:
                with pdfplumber.open(pdf_path) as pdf:
                    output_lines.append(f"Pages: {len(pdf.pages)}")
                    text_parts = []
                    for i, page in enumerate(pdf.pages):
                        page_text = page.extract_text()
                        if page_text:
                            text_parts.append(f"--- Page {i+1} ---\n{page_text[:2000]}")
                    if text_parts:
                        output_lines.append("\nExtracted Text:\n" + "\n".join(text_parts))
                    else:
                        output_lines.append("No extractable text found (may be scanned/image-based PDF).")
            except Exception as e:
                output_lines.append(f"PDF processing error: {e}")
        else:
            output_lines.append("Status: Document verified and accessible (pdfplumber not installed for text extraction).")

        return ToolResult(success=True, output="\n".join(output_lines))
    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))


@registry.register(
    name="analyze_image",
    description="Analyze image content using vision-capable LLM. Describe what's in the image, extract text, identify objects, etc.",
    parameters={
        "type": "object",
        "properties": {
            "path": {"type": "string", "description": "Path to image file."},
            "prompt": {"type": "string", "description": "Custom analysis prompt (default: describe the image in detail)."}
        },
        "required": ["path"]
    },
    is_dangerous=False
)
def analyze_image(path: str, prompt: str = "Describe this image in detail. Include any text, objects, UI elements, code, diagrams, or other visual information.") -> ToolResult:
    try:
        img_path = Path(path).resolve()
        if not img_path.exists():
            return ToolResult(success=False, output="", error=f"Image file not found: {path}")

        # Check if vision-capable model is available
        config = load_config()
        model = config.default_model
        provider = config.default_provider.lower()
        
        # Only certain providers support vision
        vision_providers = ["openrouter", "openai", "custom"]
        if provider not in vision_providers:
            return ToolResult(success=False, output="", error=f"Vision not supported with provider '{provider}'. Use openrouter, openai, or custom provider with vision model.")
        
        # Encode image
        b64_image = _encode_image(img_path)
        if not b64_image:
            return ToolResult(success=False, output="", error="Failed to encode image")

        # Use vision-capable API
        import requests
        import json
        
        if provider == "custom":
            api_key = config.custom_api_key or os.getenv("CUSTOM_API_KEY") or config.openai_api_key
            base_url = config.custom_base_url
        elif provider == "openrouter":
            api_key = config.openrouter_api_key or os.getenv("OPENROUTER_API_KEY")
            base_url = config.openrouter_base_url
        else:
            api_key = config.openai_api_key or os.getenv("OPENAI_API_KEY")
            base_url = "https://api.openai.com/v1"

        if not api_key:
            return ToolResult(success=False, output="", error=f"API Key not set for provider '{provider}'")

        endpoint = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        # Determine image MIME type
        ext = img_path.suffix.lower()
        mime_type = {
            ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".bmp": "image/bmp"
        }.get(ext, "image/png")

        payload = {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{b64_image}"}
                        }
                    ]
                }
            ],
            "max_tokens": 2000,
            "temperature": 0.2
        }

        response = requests.post(endpoint, headers=headers, json=payload, timeout=60)
        if response.status_code != 200:
            return ToolResult(success=False, output="", error=f"Vision API Error ({response.status_code}): {response.text}")

        data = response.json()
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        
        return ToolResult(success=True, output=f"🖼 Image Analysis ({img_path.name}):\n\n{content}")

    except Exception as e:
        return ToolResult(success=False, output="", error=str(e))
