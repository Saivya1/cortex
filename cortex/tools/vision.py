import os
from pathlib import Path
from cortex.tools.base import registry, ToolResult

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
