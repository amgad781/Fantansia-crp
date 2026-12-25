import sys
sys.path.insert(0, r'.')
from export.pdf_receipt import build_receipt_pdf
from export.pdf_payslip import build_payslip_pdf
from pathlib import Path
from datetime import date

# Test receipt
d = {'serial': 220, 'date': date.today(), 'student_name': 'أحمد محمد', 'amount': 1500, 'method': 'cash', 'description': 'اشتراك', 'cost_center': 'برمجة', 'remaining': 500, 'user': 'admin', 'status': 'active'}
build_receipt_pdf(Path('test_receipt_a4.pdf'), d)
import os
print('Receipt A4:', os.path.getsize('test_receipt_a4.pdf'), 'bytes')

# Test payslip
d2 = {'name': 'أحمد علي', 'job_title': 'محاسب', 'month': '2024-01', 'base': 8000, 'bonuses': 500, 'deductions': 200, 'net': 8300, 'status': 'paid', 'method': 'cash', 'paid_on': date.today()}
build_payslip_pdf(Path('test_payslip_a4.pdf'), d2)
print('Payslip A4:', os.path.getsize('test_payslip_a4.pdf'), 'bytes')