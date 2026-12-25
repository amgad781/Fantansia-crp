#!/usr/bin/env python
"""Create comprehensive fake test data for Fantasia CRP."""
from __future__ import annotations

import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from core.context import build_context
from core.schemas import (
    Sheet, Role, EntityStatus, EnrollmentStatus, Mode, FeeItem,
    PaymentMethod, SettlementStatus, RecordStatus, PayStatus,
    SessionStatus, AttendanceStatus, CashFlowType, PayCycle
)
from services.students import transliterate_ar_to_en

# Arabic test data
STUDENT_NAMES_AR = [
    "أحمد محمد علي", "محمد عبدالرحمن حسن", "عمر خالد محمود", "يوسف إبراهيم أحمد",
    "محمود سعيد عبدالعزيز", "علي حسام الدين", "حسن عادل محمد", "خالد وليد عبدالرحمن",
    "سارة أحمد محمد", "مريم خالد حسن", "فاطمة عبدالرحمن علي", "نور محمد إبراهيم",
    "ياسمين سعيد محمود", "سلمى عادل خالد", "ملك وليد أحمد", "جنى حسام محمد",
    "ليلى عبدالعزيز حسن", "هناء محمد علي", "فريدة خالد محمود", "ندى إبراهيم سعيد",
]

PARENT_NAMES = [
    "محمد علي", "أحمد حسن", "خالد محمود", "إبراهيم سعيد", "عادل عبدالرحمن",
    "وليد محمد", "حسام علي", "عبدالعزيز حسن", "سعيد خالد", "محمود إبراهيم",
]

PHONES = [
    "01012345678", "01023456789", "01034567890", "01045678901", "01056789012",
    "01067890123", "01078901234", "01089012345", "01090123456", "01001234567",
    "01112345678", "01123456789", "01134567890", "01145678901", "01156789012",
    "01212345678", "01223456789", "01234567890", "01245678901", "01256789012",
]

INSTRUCTOR_NAMES = [
    "م. أحمد محمد", "م. محمد علي", "م. خالد حسن", "م. عمر محمود",
    "م. إبراهيم سعيد", "م. عادل عبدالرحمن", "م. وليد خالد", "م. حسام أحمد",
]

EMPLOYEE_NAMES = [
    ("أحمد محمد علي", "مدير الأكاديمية"),
    ("محمد عبدالرحمن", "محاسب"),
    ("سارة أحمد حسن", "موظفة استقبال"),
    ("خالد محمود سعيد", "مسؤول تسويق"),
    ("فاطمة علي إبراهيم", "مسؤولة شؤون طلاب"),
]

PROGRAMS = ["روبوتيكس", "برمجة", "أردوينو", "ذكاء اصطناعي", "مسابقة"]
TRACKS = ["روبوتيكس", "برمجة", "ذكاء اصطناعي", "أردوينو"]
LEVELS = ["مبتدئ", "متوسط", "متقدم"]
AGE_GROUPS = ["5-7", "8-10", "11-14", "15-18"]
SCHOOLS = ["مدرسة النور الابتدائية", "مدرسة المستقبل النموذجية", "مدرسة الأمل الخاصة", "مدرسة الرواد للغات", "مدرسة الإبداع المتكاملة"]
SOURCES = ["فيسبوك", "إنستجرام", "واتساب", "صديق / معارف", "لافتة / مرور", "أخرى"]

EXPENSE_CATEGORIES = ["إيجار", "كهرباء ومياه", "إنترنت واتصالات", "أدوات ومستلزمات", "صيانة", "ضيافة", "مواصلات", "دعاية وتسويق", "أخرى"]


def clear_all_data(ctx):
    """Clear all existing data for fresh start."""
    print("Clearing existing data...")
    sheets_to_clear = [
        Sheet.ATTENDANCE, Sheet.SESSIONS, Sheet.RECEIPTS, Sheet.FEE_SCHEDULE,
        Sheet.ENROLLMENTS, Sheet.GROUPS, Sheet.ASSESSMENTS, Sheet.STUDENTS,
        Sheet.INSTRUCTOR_PAYMENTS, Sheet.RATE_HISTORY, Sheet.INSTRUCTORS,
        Sheet.EMPLOYEE_PAYMENTS, Sheet.EMPLOYEES, Sheet.EXPENSES, Sheet.CASH_FLOW,
        Sheet.AUDIT_LOG,
    ]
    for sheet in sheets_to_clear:
        try:
            with ctx.repo.transaction() as tx:
                rows = tx.rows(sheet)
                for row in rows:
                    # Can't delete, but we can mark as reversed for non-audit sheets
                    pass
        except Exception:
            pass


def create_users(ctx):
    """Create test users."""
    print("Creating users...")
    auth = ctx.auth
    
    # Reset passwords for known users since we don't know the original ones
    try:
        auth.reset_password("owner", "owner123")
        print("  Reset owner password")
    except Exception as e:
        print(f"  Owner reset failed: {e}")
    
    try:
        auth.reset_password("reception", "reception123")
        print("  Reset reception password")
    except Exception as e:
        print(f"  Reception reset failed: {e}")
    
    # Add accountant if not exists
    try:
        auth.create_user("accountant", "accountant123", Role.ACCOUNTANT)
        print("  Created accountant")
    except Exception:
        # Might already exist, try reset
        try:
            auth.reset_password("accountant", "accountant123")
            print("  Reset accountant password")
        except Exception:
            pass
    
    print("  Users ready: owner/owner123, reception/reception123, accountant/accountant123")


def create_instructors(ctx):
    """Create test instructors."""
    print("Creating instructors...")
    svc = ctx.svc.instructors
    created = []
    
    for i, name in enumerate(INSTRUCTOR_NAMES):
        try:
            instructor_id = svc.add(
                name=name,
                phone=PHONES[i + 10],
                hourly_rate=200 + (i * 50),
                pay_cycle="monthly" if i % 2 == 0 else "every_4_lessons"
            )
            created.append(instructor_id)
            print("  Created instructor: {} (ID: {})".format(name.encode('ascii', 'replace').decode(), instructor_id))
        except Exception as e:
            print("  Error creating instructor {}: {}".format(i, e))
    
    return created


def create_employees(ctx):
    """Create test employees."""
    print("Creating employees...")
    svc = ctx.svc.employees
    created = []
    
    for name, title in EMPLOYEE_NAMES:
        try:
            emp_id = svc.add(
                name=name,
                job_title=title,
                phone=PHONES[created.__len__() + 5],
                base_salary=8000 + (len(created) * 2000)
            )
            created.append(emp_id)
            print(f"  Created employee: {name} - {title} (ID: {emp_id})")
        except Exception as e:
            print(f"  Error creating {name}: {e}")
    
    return created


def create_groups(ctx, instructor_ids):
    """Create test groups."""
    print("Creating groups...")
    svc = ctx.svc.groups
    created = []
    
    schedules = [
        "السبت 10:00-12:00", "الأحد 16:00-18:00", "الاثنين 10:00-12:00",
        "الثلاثاء 16:00-18:00", "الأربعاء 10:00-12:00", "الخميس 16:00-18:00",
        "السبت 12:00-14:00", "الأحد 18:00-20:00",
    ]
    
    for i, program in enumerate(PROGRAMS):
        for level_idx, level in enumerate(LEVELS):
            try:
                instructor_id = instructor_ids[i % len(instructor_ids)]
                schedule = schedules[(i + level_idx) % len(schedules)]
                
                group_id = svc.add(
                    cost_center=program,
                    track=TRACKS[i % len(TRACKS)],
                    level=level,
                    instructor_id=instructor_id,
                    instructor_hourly_rate=250 + (i * 50),
                    pay_cycle="monthly" if (i + level_idx) % 2 == 0 else "every_4_lessons",
                    schedule=schedule,
                    mode="onsite"
                )
                created.append(group_id)
                print(f"  Created group: {program} - {level} (ID: {group_id}, Instructor: {instructor_id})")
            except Exception as e:
                print(f"  Error creating group {program}-{level}: {e}")
    
    return created


def create_students_and_enrollments(ctx, group_ids):
    """Create test students with enrollments."""
    print("Creating students and enrollments...")
    svc = ctx.svc.students
    ledger = ctx.svc.ledger()
    
    today = date.today()
    created_students = []
    
    for i, name_ar in enumerate(STUDENT_NAMES_AR):
        try:
            # Personal info
            name_en = transliterate_ar_to_en(name_ar)
            dob = today.replace(year=today.year - 8 - (i % 8))  # Ages 8-15
            age = today.year - dob.year
            age_group = next((g for g in AGE_GROUPS if int(g.split("-")[0]) <= age <= int(g.split("-")[1])), "8-10")
            
            phone_idx = i % len(PHONES)
            parent_phone = PHONES[phone_idx]
            whatsapp = PHONES[(phone_idx + 1) % len(PHONES)]
            
            student_data = {
                "name_ar": name_ar,
                "name_en": name_en,
                "dob": dob,
                "grade": f"الصف {3 + (i % 6)}",
                "school": SCHOOLS[i % len(SCHOOLS)],
                "parent_mobile": parent_phone,
                "parent_whatsapp": whatsapp,
                "student_mobile": None,
                "address": f"عنوان الطالب {i+1}، القاهرة",
                "source": SOURCES[i % len(SOURCES)],
                "lives_with": "الأب والأم",
                "siblings_count": i % 3,
                "sibling_rank": 1 + (i % 2),
                "age_group": age_group,
            }
            
            # Register student
            student_id = svc.register(student_data)
            created_students.append(student_id)
            print(f"  Created student: {name_ar} (ID: {student_id})")
            
            # Add assessment for some students
            if i % 3 == 0:
                assessment = {
                    "expressing_ideas_grade": str(3 + (i % 3)),
                    "expressing_ideas_comment": "جيد في التعبير",
                    "communication_grade": str(4 + (i % 2)),
                    "communication_comment": "يتواصل بشكل ممتاز",
                    "following_instructions_grade": str(4),
                    "following_instructions_comment": "يلتزم بالتعليمات",
                    "thinking_grade": str(3 + (i % 3)),
                    "thinking_comment": "مهارات تفكير جيدة",
                    "technical_grade": str(4 + (i % 2)),
                    "technical_comment": "مهارات تقنية قوية",
                    "track": TRACKS[i % len(TRACKS)],
                    "start_level": LEVELS[i % len(LEVELS)],
                    "assessor": "م. أحمد محمد",
                }
                svc.save_assessment(student_id, assessment, today - timedelta(days=30))
            
            # Enroll in 1-2 groups
            num_enrollments = 1 if i % 4 != 0 else 2
            for e_idx in range(num_enrollments):
                group_id = group_ids[(i + e_idx) % len(group_ids)]
                program = ledger.groups[group_id].cost_center
                
                monthly_fee = 800 + (i % 3) * 200  # 800, 1000, 1200
                months = 3 + (i % 3)  # 3, 4, 5 months
                contest_fee = 500 if i % 5 == 0 else 0
                discount = 10.0 if i % 7 == 0 else 0.0  # Sibling discount
                
                try:
                    svc.add_enrollment(
                        student_id=student_id,
                        group_id=group_id,
                        start_date=today - timedelta(days=60 - (i * 5)),
                        monthly_fee=monthly_fee,
                        months=months,
                        contest_fee=contest_fee,
                        discount_pct=discount,
                    )
                    print(f"    Enrolled in group {group_id} ({program})")
                except Exception as e:
                    print(f"    Enrollment error: {e}")
                    
        except Exception as e:
            print(f"  Error creating student {name_ar}: {e}")
    
    return created_students


def create_receipts(ctx, student_ids, group_ids):
    """Create test receipts (payments)."""
    print("Creating receipts/payments...")
    svc = ctx.svc.receipts
    ledger = ctx.svc.ledger()
    
    today = date.today()
    methods = list(PaymentMethod)
    methods = [m for m in methods if m != PaymentMethod.OTHER]
    
    for student_id in student_ids:
        enrs = [e for e in ledger.enrollments if e.student_id == student_id and e.status == "active"]
        if not enrs:
            continue
            
        for enr in enrs:
            # Get fee schedule for this enrollment
            fees = [f for f in ledger.repo.read(Sheet.FEE_SCHEDULE) if f.enrollment_id == enr.enrollment_id]
            monthly_fees = [f for f in fees if f.item == "monthly"]
            
            # Pay for some months (not all)
            num_paid = min(len(monthly_fees), 2 + (student_id % 3))
            
            for m_idx in range(num_paid):
                fee = monthly_fees[m_idx]
                try:
                    method = methods[(student_id + m_idx) % len(methods)]
                    settlement = SettlementStatus.SETTLED if method == PaymentMethod.CASH else SettlementStatus.PENDING
                    
                    svc.create(
                        student_id=student_id,
                        enrollment_id=enr.enrollment_id,
                        amount=fee.amount_due,
                        method=method.value,
                        cost_center=enr.group_id and ledger.groups.get(enr.group_id).cost_center,
                        description=f"قسط {fee.month} - {ledger.groups.get(enr.group_id).cost_center if enr.group_id else ''}",
                        on_date=today - timedelta(days=30 * (num_paid - m_idx)),
                        settlement_status=settlement.value,
                        bank_ref=f"BANK{student_id:03d}{m_idx:02d}" if method == PaymentMethod.VISA else None,
                    )
                    print(f"    Receipt for student {student_id}, enrollment {enr.enrollment_id}, month {fee.month}: {fee.amount_due} ({method.value})")
                except Exception as e:
                    print(f"    Receipt error: {e}")


def create_attendance(ctx, student_ids, group_ids):
    """Create test attendance records."""
    print("Creating attendance...")
    svc = ctx.svc.attendance
    ledger = ctx.svc.ledger()
    
    today = date.today()
    statuses = list(AttendanceStatus)
    
    # Create sessions for the past 8 weeks
    for week in range(8):
        week_start = today - timedelta(weeks=week)
        for group_id in group_ids:
            group = ledger.groups.get(group_id)
            if not group or not group.instructor_id:
                continue
            
            # 2 sessions per week per group
            for session_num in range(2):
                session_date = week_start + timedelta(days=session_num * 3)
                if session_date > today:
                    continue
                
                try:
                    # Create session
                    session_id = svc.create_session(
                        group_id=group_id,
                        on_date=session_date,
                        start=time(16, 0),
                        end=time(18, 0),
                        instructor_id=group.instructor_id,
                        course_level=f"{group.cost_center} - {group.level}" if group.level else group.cost_center,
                        status="held"
                    )
                    
                    # Mark attendance for enrolled students
                    enrs = [e for e in ledger.enrollments if e.group_id == group_id and e.status == "active"]
                    for enr in enrs:
                        # 85% present, 10% absent, 5% late
                        r = (enr.student_id + session_id + week) % 100
                        if r < 85:
                            status = "present"
                        elif r < 95:
                            status = "absent"
                        else:
                            status = "late"
                        
                        check_in = time(15, 55) if status in ["present", "late"] else None
                        check_out = time(18, 5) if status == "present" else (time(17, 30) if status == "late" else None)
                        
                        try:
                            svc.mark(session_id, enr.student_id, status, check_in, check_out)
                        except Exception:
                            pass
                            
                except Exception as e:
                    pass  # Session might already exist


def create_expenses_and_cashflow(ctx):
    """Create test expenses and cash flow entries."""
    print("Creating expenses and cash flow...")
    svc = ctx.svc.journal
    ledger = ctx.svc.ledger()
    
    today = date.today()
    
    # Expenses for past 3 months
    for month_offset in range(3):
        month_start = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        for _ in range(15):  # ~15 expenses per month
            exp_date = month_start + timedelta(days=__import__('random').randint(0, 27))
            amount = round(__import__('random').uniform(100, 5000), 2)
            category = EXPENSE_CATEGORIES[__import__('random').randint(0, len(EXPENSE_CATEGORIES)-1)]
            
            try:
                svc.add_expense(
                    amount=amount,
                    description=f"مصروف {category} - {exp_date}",
                    category=category,
                    on_date=exp_date,
                    recipient=f"مورد {__import__('random').randint(1, 10)}",
                )
            except Exception:
                pass
    
    # Cash flow - handovers and petty cash
    for day_offset in range(60):
        d = today - timedelta(days=day_offset)
        # Daily handover
        try:
            cash_receipts = sum(r.amount for r in ledger.receipts if r.date == d and r.method == "cash")
            if cash_receipts > 0:
                svc.add_cashflow("handover", cash_receipts * 0.8, on_date=d)  # 80% handed over
        except Exception:
            pass
        
        # Random petty cash
        if __import__('random').random() < 0.2:
            try:
                svc.add_cashflow("petty_cash", round(__import__('random').uniform(50, 500), 2), on_date=d)
            except Exception:
                pass


def create_instructor_payments(ctx):
    """Create test instructor payments."""
    print("Creating instructor payments...")
    svc = ctx.svc.instructors
    ledger = ctx.svc.ledger()
    
    today = date.today()
    
    for instructor in ledger.instructors.values():
        if instructor.status != "active":
            continue
        
        # Monthly payment for past 3 months
        for month_offset in range(3):
            period_start = (today.replace(day=1) - timedelta(days=month_offset * 30)).replace(day=1)
            period_end = (period_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            
            try:
                pid = svc.set_adjustments(
                    instructor_id=instructor.instructor_id,
                    d_from=period_start,
                    d_to=period_end,
                    bonuses=round(__import__('random').uniform(0, 500), 2),
                    deductions=round(__import__('random').uniform(0, 200), 2),
                    notes=f"راتب شهر {period_start.strftime('%Y-%m')}"
                )
                
                # Record payment
                row = next((r for r in svc.summary(period_start, period_end) if r["instructor_id"] == instructor.instructor_id), None)
                if row and row["net_due"] > 0:
                    svc.record_payment(
                        instructor_id=instructor.instructor_id,
                        d_from=period_start,
                        d_to=period_end,
                        amount=row["net_due"],
                        method="cash",
                        approved_by="owner"
                    )
                    print(f"    Paid instructor {instructor.name}: {row['net_due']} for {period_start}")
            except Exception as e:
                pass


def create_employee_payments(ctx):
    """Create test employee payments (payslips)."""
    print("Creating employee payments...")
    svc = ctx.svc.employees
    ledger = ctx.svc.ledger()
    
    today = date.today()
    
    for employee in ledger.employees.values():
        if employee.status != "active":
            continue
        
        for month_offset in range(3):
            month = (today.replace(day=1) - timedelta(days=month_offset * 30)).strftime("%Y-%m")
            
            try:
                pid = svc.record_payment(
                    employee_id=employee.employee_id,
                    month=month,
                    base_salary=employee.base_salary,
                    bonuses=round(__import__('random').uniform(0, 1000), 2),
                    deductions=round(__import__('random').uniform(0, 500), 2),
                    method="cash",
                    notes=f"راتب شهر {month}"
                )
                print(f"    Payslip for {employee.name} ({month})")
            except Exception as e:
                pass


def main():
    print("=" * 60)
    print("Creating Test Data for Fantasia CRP")
    print("=" * 60)
    
    # Build context
    ctx = build_context()
    
    # First create/reset users
    create_users(ctx)
    
    # Then login as owner to have permissions
    ctx.auth.login("owner", "owner123")
    print(f"Logged in as: {ctx.session.username} ({ctx.session.role})")
    
    # Create data in order (dependencies)
    instructor_ids = create_instructors(ctx)
    employee_ids = create_employees(ctx)
    group_ids = create_groups(ctx, instructor_ids)
    student_ids = create_students_and_enrollments(ctx, group_ids)
    create_receipts(ctx, student_ids, group_ids)
    create_attendance(ctx, student_ids, group_ids)
    create_expenses_and_cashflow(ctx)
    create_instructor_payments(ctx)
    create_employee_payments(ctx)
    
    print("\n" + "=" * 60)
    print("Test data creation complete!")
    print("=" * 60)
    print(f"Students: {len(student_ids)}")
    print(f"Instructors: {len(instructor_ids)}")
    print(f"Employees: {len(employee_ids)}")
    print(f"Groups: {len(group_ids)}")
    print("\nLogin credentials:")
    print("  Owner:      owner / owner123")
    print("  Reception:  reception / reception123")
    print("  Accountant: accountant / accountant123")


if __name__ == "__main__":
    main()