#!/usr/bin/env python
"""Test PDF generation and verify it's printable."""
import os
from pathlib import Path
from reportlab.lib.pagesizes import A4, A5
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Test 1: Basic PDF with Cairo font
print("Test 1: Basic PDF with Cairo font")
FONT_DIR = Path(r"D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3\assets\fonts")
REGULAR = FONT_DIR / "Cairo-Regular.ttf"
BOLD = FONT_DIR / "Cairo-Bold.ttf"

print(f"Regular font exists: {REGULAR.exists()}")
print(f"Bold font exists: {BOLD.exists()}")

# Register fonts
pdfmetrics.registerFont(TTFont("Cairo", str(REGULAR)))
pdfmetrics.registerFont(TTFont("Cairo-Bold", str(BOLD)))
pdfmetrics.registerFontFamily("Cairo", normal="Cairo", bold="Cairo-Bold")

# Create test PDF
test_path = Path(r"D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3\test_print.pdf")
c = canvas.Canvas(str(test_path), pagesize=A4)
c.setTitle("Test Print PDF")

# Draw some Arabic text
c.setFont("Cairo", 24)
c.drawCentredString(297, 700, "اختبار الطباعة")
c.setFont("Cairo", 16)
c.drawCentredString(297, 650, "Print Test - Fantasia Academy")
c.drawCentredString(297, 600, "أكاديمية فانتازيا")

# Draw a rectangle
c.rect(50, 500, 500, 100, stroke=1, fill=0)

c.showPage()
c.save()

print(f"Created: {test_path}")
print(f"File size: {test_path.stat().st_size / 1024:.1f} KB")

# Test 2: Check if fonts are embedded by examining the PDF
print("\nTest 2: Checking PDF structure...")
import subprocess
try:
    # Use pdffonts if available (from poppler-utils)
    result = subprocess.run(["pdffonts", str(test_path)], capture_output=True, text=True, timeout=5)
    print("pdffonts output:")
    print(result.stdout)
    if result.stderr:
        print("stderr:", result.stderr)
except FileNotFoundError:
    print("pdffonts not available (poppler-utils not installed)")

# Test 3: Try with PyPDF2 to check
try:
    import PyPDF2
    with open(test_path, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        print(f"\nPDF pages: {len(reader.pages)}")
        print(f"PDF metadata: {reader.metadata}")
        # Check fonts in resources
        for i, page in enumerate(reader.pages):
            resources = page.get("/Resources", {})
            fonts = resources.get("/Font", {})
            print(f"Page {i+1} fonts: {list(fonts.keys()) if fonts else 'None'}")
except ImportError:
    print("PyPDF2 not available")
except Exception as e:
    print(f"PyPDF2 error: {e}")

print("\nTest complete. Try opening test_print.pdf and printing it.")