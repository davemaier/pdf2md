#!/usr/bin/env python3
"""
Convert PDF files to Markdown using Mistral's OCR API.

Usage:
    uv run pdf2md.py input.pdf
    uv run pdf2md.py input.pdf -o output_folder
    uv run pdf2md.py input.pdf --model mistral-ocr-latest

Creates a folder containing the markdown file and extracted images.
Requires MISTRAL_API_KEY environment variable to be set.
"""

import argparse
import base64
import os
import re
import sys
from pathlib import Path

from mistralai import Mistral


def pdf_to_data_url(pdf_path: Path) -> str:
    """Read a PDF and return a data: URL with base64 content."""
    b64 = base64.b64encode(pdf_path.read_bytes()).decode("utf-8")
    return f"data:application/pdf;base64,{b64}"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert a PDF to Markdown using Mistral OCR."
    )
    parser.add_argument(
        "pdf",
        type=Path,
        help="Path to a local PDF file",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Optional output folder path (defaults to same name as the PDF)",
    )
    parser.add_argument(
        "--model",
        default="mistral-ocr-latest",
        help="Mistral OCR model to use (default: mistral-ocr-latest)",
    )
    args = parser.parse_args()

    pdf_path: Path = args.pdf
    if not pdf_path.is_file():
        print(f"Error: file not found: {pdf_path}", file=sys.stderr)
        return 1
    if pdf_path.suffix.lower() != ".pdf":
        print("Error: input must be a .pdf file", file=sys.stderr)
        return 1

    # Create output folder (not a file)
    out_folder = args.output if args.output else pdf_path.with_suffix("")
    out_folder.mkdir(parents=True, exist_ok=True)

    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        print(
            "Error: MISTRAL_API_KEY environment variable is not set.", file=sys.stderr
        )
        return 1

    # Prepare request
    print(f"Reading PDF: {pdf_path}")
    data_url = pdf_to_data_url(pdf_path)
    client = Mistral(api_key=api_key)

    # Call OCR: send the Base64 data URL as a 'document_url'
    print(f"Processing with Mistral OCR ({args.model})...")
    try:
        ocr_response = client.ocr.process(
            model=args.model,
            document={
                "type": "document_url",
                "document_url": data_url,
                "document_name": pdf_path.stem,
            },
            # Enable image extraction
            include_image_base64=True,
        )
    except Exception as e:
        print(f"OCR request failed: {e}", file=sys.stderr)
        return 1

    # Extract Markdown and images
    try:
        pages = getattr(ocr_response, "pages", None)
        if not pages:
            raise ValueError("No pages in OCR response.")

        # Concatenate all page markdown first
        md_parts = []
        for i, page in enumerate(pages):
            pg_md = getattr(page, "markdown", "")
            md_parts.append(pg_md.rstrip())
            if i < len(pages) - 1:
                md_parts.append("\n\n<!-- page break -->\n\n")

        markdown = "".join(md_parts)

        # Extract all image references from markdown using regex
        # Matches ![alt](filename.ext) pattern
        image_pattern = r"!\[[^\]]*\]\(([^\)]+)\)"
        image_refs = re.findall(image_pattern, markdown)

        # Track extracted images
        image_counter = 0

        # Now extract and save images from response
        for i, page in enumerate(pages):
            images = getattr(page, "images", [])
            if images:
                print(f"Extracting {len(images)} image(s) from page {i + 1}...")
                for img in images:
                    # Get base64 data
                    img_base64 = getattr(img, "image_base64", None)

                    if img_base64 and image_counter < len(image_refs):
                        # Use the filename from the markdown reference
                        img_filename = image_refs[image_counter]
                        img_path = out_folder / img_filename

                        # Strip data URL prefix if present (e.g., "data:image/jpeg;base64,")
                        if "," in img_base64 and img_base64.startswith("data:"):
                            img_base64 = img_base64.split(",", 1)[1]

                        # Decode and save image
                        img_data = base64.b64decode(img_base64)
                        img_path.write_bytes(img_data)
                        image_counter += 1

        if image_counter > 0:
            print(f"Extracted {image_counter} image(s) to {out_folder}")
    except Exception as e:
        print(f"Failed to parse OCR response: {e}", file=sys.stderr)
        return 1

    # Write markdown output
    md_path = out_folder / f"{pdf_path.stem}.md"
    md_path.write_text(markdown, encoding="utf-8")
    print(f"Successfully created: {out_folder}")
    print(f"  - Markdown: {md_path.name}")
    if image_counter > 0:
        print(f"  - Images: {image_counter} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
