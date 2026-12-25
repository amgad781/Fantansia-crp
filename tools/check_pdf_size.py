import PyPDF2

for name in ['test_receipt_a4.pdf', 'test_payslip_a4.pdf', 'test_certificate.pdf']:
    print(f"\n=== {name} ===")
    with open(name, 'rb') as f:
        reader = PyPDF2.PdfReader(f)
        print(f"Pages: {len(reader.pages)}")
        for i, page in enumerate(reader.pages):
            # Get page dimensions in points (1 point = 1/72 inch)
            mb = page.mediabox
            w = float(mb.width)
            h = float(mb.height)
            # Convert to mm
            w_mm = w * 25.4 / 72
            h_mm = h * 25.4 / 72
            print(f"  Page {i+1}: {w:.0f}x{h:.0f} pts = {w_mm:.1f}x{h_mm:.1f} mm")
            # A4 = 210x297 mm, A5 = 148x210 mm
            if abs(w_mm - 210) < 5 and abs(h_mm - 297) < 5:
                print("    -> A4 Portrait")
            elif abs(w_mm - 297) < 5 and abs(h_mm - 210) < 5:
                print("    -> A4 Landscape")
            elif abs(w_mm - 148) < 5 and abs(h_mm - 210) < 5:
                print("    -> A5 Portrait")
            else:
                print("    -> Other size")