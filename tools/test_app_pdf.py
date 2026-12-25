#!/usr/bin/env python
"""Test the actual application's PDF generation."""
import sys
sys.path.insert(0, r"D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3")

from export.pdf_receipt import build_receipt_pdf
from export.pdf_certificate import build_certificate_pdf
from export.pdf_instructor import build_instructor_pdf
from pathlib import Path
from datetime import date

# Test receipt
print("Testing receipt PDF...")
receipt_data = {
    "serial": 220,
    "date": date.today(),
    "student_name": "أحمد محمد علي",
    "amount": 1500.00,
    "method": "cash",
    "description": "اشتراك شهري - برمجة",
    "cost_center": "برمجة",
    "remaining": 500.00,
    "user": "admin",
    "status": "active"
}

try:
    path = build_receipt_pdf(Path("test_receipt.pdf"), receipt_data)
    print(f"OK Receipt PDF created: {path} ({path.stat().st_size / 1024:.1f} KB)")
except Exception as e:
    print(f"FAIL Receipt PDF failed: {e}")

# Test certificate
print("\nTesting certificate PDF...")
cert_data = {
    "student_id": 1,
    "name_ar": "أحمد محمد علي",
    "name_en": "Ahmed Mohamed Ali",
    "program": "برمجة",
    "level": "متوسط",
    "grade": "امتياز",
    "grade_label": "امتياز",
    "instructor": "محمد أحمد",
    "issue_date": date.today(),
}

try:
    path = build_certificate_pdf(Path("test_certificate.pdf"), cert_data)
    print(f"OK Certificate PDF created: {path} ({path.stat().st_size / 1024:.1f} KB)")
except Exception as e:
    print(f"FAIL Certificate PDF failed: {e}")

# Test instructor statement
print("\nTesting instructor PDF...")
ins_data = {
    "name": "محمد أحمد",
    "phone": "01012345678",
    "period_from": date(2024, 1, 1),
    "period_to": date(2024, 1, 31),
    "lines": [
        {"session_id": 1, "group_id": 1, "date": date(2024, 1, 5), "start": "16:00", "end": "18:00", 
         "group": "برمجة - متوسط", "course_level": "برمجة - متوسط", "hours": 2, "rate": 200, "amount": 400},
    ],
    "total_hours": 2,
    "gross": 400,
    "bonuses": 0,
    "deductions": 0,
    "previous_paid": 0,
    "net_due": 400,
    "methods": ["cash"],
    "group_label": "برمجة - متوسط",
    "months_label": "يناير 2024",
    "custom_title": "",
    "custom_item_label": "",
    "custom_item_amount": 0,
    "notes": "",
    "payment_id": None,
}

try:
    path = build_instructor_pdf(Path("test_instructor.pdf"), ins_data, user="admin")
    print(f"OK Instructor PDF created: {path} ({path.stat().st_size / 1024:.1f} KB)")
except Exception as e:
    print(f"FAIL Instructor PDF failed: {e}")

print("\nDone! Check the generated PDFs and try printing them.")