#!/usr/bin/env python
"""Check PDF font embedding."""
import sys
sys.path.insert(0, r"D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3")

try:
    import PyPDF2
except ImportError:
    print("PyPDF2 not installed")
    sys.exit(0)

for name in ["test_receipt.pdf", "test_certificate.pdf"]:
    print(f"\n=== {name} ===")
    with open(name, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        print(f"Pages: {len(reader.pages)}")
        for i, page in enumerate(reader.pages):
            resources = page.get("/Resources", {})
            fonts = resources.get("/Font", {})
            font_keys = list(fonts.keys()) if fonts else "None"
            print(f"  Page {i+1} fonts: {font_keys}")
            for font_name, font_dict in fonts.items():
                if isinstance(font_dict, dict):
                    base_font = font_dict.get("/BaseFont", "Unknown")
                    subtype = font_dict.get("/Subtype", "Unknown")
                    print(f"    {font_name}: BaseFont={base_font}, Subtype={subtype}")
                    descriptor = font_dict.get("/FontDescriptor")
                    if descriptor:
                        print(f"      -> FontDescriptor PRESENT (embedded)")
                    else:
                        print(f"      -> NO FontDescriptor (NOT embedded!)")
except Exception as e:
    print(f"Error: {e}")