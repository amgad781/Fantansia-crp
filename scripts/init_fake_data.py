#!/usr/bin/env python
"""Initialize Fantasia CRP with fake test data for pre-deployment verification."""
from __future__ import annotations

import sys
import random
from datetime import date, time, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from core.context import build_context
from core.schemas import (
    Sheet, Role, PaymentMethod, SettlementStatus,
)
from services.students import transliterate_ar_to_en

STUDENT_NAMES_AR = [
    "أحمد محمد علي", "محمد عبدالرحمن حسن", "عمر خالد محمود", "يوسف إبراهيم أحمد",
    "محمود سعيد عبدالعزيز", "علي حسام الدين", "حسن عادل محمد", "خالد وليد عبدالرحمن",
    "سارة أحمد محمد", "مريم خالد حسن", "فاطمة عبدالرحمن علي", "نور محمد إبراهيم",
]
PHONES = [
    "01012345678", "01023456789", "01034567890", "01045678901", "01056789012",
    "01067890123", "01078901234", "01089012345", "01090123456", "01001234567",
    "01112345678", "01123456789", "01134567890", "01145678901", "01156789012",
    "01212345678", "01223456789", "01234567890", "01245678901", "01256789012",
]
INSTRUCTOR_NAMES = [
    "م. أحمد محمد", "م. محمد علي", "م. خالد حسن", "م. عمر محمود",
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
SCHOOLS = ["مدرسة النور الابتدائية", "مدرسة المستقبل النموذجية", "مدرسة الأمل الخاصة", "مدرسة الرواد للغات"]
SOURCES = ["فيسبوك", "إنستجرام", "واتساب", "صديق / معارف", "لافتة / مرور", "أخرى"]
EXPENSE_CATEGORIES = ["إيجار", "كهرباء ومياه", "إنترنت واتصالات", "أدوات ومستلزمات", "صيانة", "ضيافة", "مواصلات", "دعاية وتسويق", "أخرى"]


def safe(label: str) -> str:
    """Make any string safe for cp1252 console output."""
    return label.encode("ascii", "replace").decode("ascii")


def create_users(ctx):
    """Create test users. Uses first_run_setup if empty, else reset_password."""
    print("Creating users...")
    auth = ctx.auth

    if not auth.has_users():
        auth.first_run_setup(("owner", "owner123"), ("reception", "reception123"))
        print("  Created owner + receptionist via first-run setup")
    else:
        try:
            auth.reset_password("owner", "owner123")
            print("  Reset owner password")
        except Exception:
            pass
        try:
            auth.reset_password("reception", "reception123")
            print("  Reset receptionist password")
        except Exception:
            pass

    try:
        auth.create_user("accountant", "accountant123", Role.ACCOUNTANT)
        print("  Created accountant")
    except Exception:
        try:
            auth.reset_password("accountant", "accountant123")
            print("  Reset accountant password")
        except Exception:
            pass

    print("  Users ready: owner/owner123, reception/reception123, accountant/accountant123")


def create_instructors(ctx):
    print("Creating instructors...")
    svc = ctx.svc.instructors
    created = []
    for i, name in enumerate(INSTRUCTOR_NAMES):
        try:
            iid = svc.add(
                name=name,
                phone=PHONES[i + 10],
                hourly_rate=200 + (i * 50),
                pay_cycle="monthly" if i % 2 == 0 else "every_4_lessons",
            )
            created.append(iid)
            print(f"  Instructor {i}: ID {iid}")
        except Exception as e:
            print(f"  Error instructor {i}: {safe(str(e))}")
    return created


def create_employees(ctx):
    print("Creating employees...")
    svc = ctx.svc.employees
    created = []
    for name, title in EMPLOYEE_NAMES:
        try:
            eid = svc.add(
                name=name,
                job_title=title,
                phone=PHONES[len(created) + 5],
                base_salary=8000 + (len(created) * 2000),
            )
            created.append(eid)
            print(f"  Employee {len(created)}: ID {eid}")
        except Exception as e:
            print(f"  Error employee: {safe(str(e))}")
    return created


def create_groups(ctx, instructor_ids):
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
                iid = instructor_ids[i % len(instructor_ids)]
                schedule = schedules[(i + level_idx) % len(schedules)]
                gid = svc.add(
                    cost_center=program,
                    track=TRACKS[i % len(TRACKS)],
                    level=level,
                    instructor_id=iid,
                    instructor_hourly_rate=250 + (i * 50),
                    pay_cycle="monthly" if (i + level_idx) % 2 == 0 else "every_4_lessons",
                    schedule=schedule,
                    mode="onsite",
                )
                created.append(gid)
                print(f"  Group {len(created)}: ID {gid}")
            except Exception as e:
                print(f"  Error group: {safe(str(e))}")
    return created


def create_students_and_enrollments(ctx, group_ids):
    print("Creating students and enrollments...")
    svc = ctx.svc.students
    ledger = ctx.svc.ledger()
    today = date.today()
    created = []

    for i, name_ar in enumerate(STUDENT_NAMES_AR):
        try:
            name_en = transliterate_ar_to_en(name_ar)
            dob = today.replace(year=today.year - 8 - (i % 8))
            age = today.year - dob.year
            age_group = next(
                (g for g in AGE_GROUPS if int(g.split("-")[0]) <= age <= int(g.split("-")[1])),
                "8-10",
            )
            phone_idx = i % len(PHONES)

            student_data = {
                "name_ar": name_ar,
                "name_en": name_en,
                "dob": dob,
                "grade": f"الصف {3 + (i % 6)}",
                "school": SCHOOLS[i % len(SCHOOLS)],
                "parent_mobile": PHONES[phone_idx],
                "parent_whatsapp": PHONES[(phone_idx + 1) % len(PHONES)],
                "student_mobile": None,
                "address": f"عنوان الطالب {i+1}، القاهرة",
                "source": SOURCES[i % len(SOURCES)],
                "lives_with": "الأب والأم",
                "siblings_count": i % 3,
                "sibling_rank": 1 + (i % 2),
                "age_group": age_group,
            }

            sid = svc.register(student_data)
            created.append(sid)
            print(f"  Student {len(created)}: ID {sid}")

            num_enr = 1 if i % 4 != 0 else 2
            for e_idx in range(num_enr):
                gid = group_ids[(i + e_idx) % len(group_ids)]
                program = ledger.groups[gid].cost_center
                monthly_fee = 800 + (i % 3) * 200
                months = 3 + (i % 3)
                try:
                    svc.add_enrollment(
                        student_id=sid,
                        group_id=gid,
                        start_date=today - timedelta(days=60 - (i * 5)),
                        monthly_fee=monthly_fee,
                        months=months,
                    )
                    print(f"    Enrollment {e_idx+1}: group {gid} ({safe(program)})")
                except Exception as e:
                    print(f"    Enrollment error: {safe(str(e))}")
        except Exception as e:
            print(f"  Error student {i}: {safe(str(e))}")
    return created


def create_receipts(ctx, student_ids):
    print("Creating receipts/payments...")
    svc = ctx.svc.receipts
    ledger = ctx.svc.ledger()
    today = date.today()
    methods = [m for m in list(PaymentMethod) if m != PaymentMethod.OTHER]

    for sid in student_ids:
        enrs = [e for e in ledger.enrollments if e.student_id == sid and e.status == "active"]
        if not enrs:
            continue
        for enr in enrs:
            fees = [f for f in ledger.repo.read(Sheet.FEE_SCHEDULE) if f.enrollment_id == enr.enrollment_id]
            monthly_fees = [f for f in fees if f.item == "monthly"]
            num_paid = min(len(monthly_fees), 2 + (sid % 3))
            for m_idx in range(num_paid):
                fee = monthly_fees[m_idx]
                try:
                    method = methods[(sid + m_idx) % len(methods)]
                    settlement = SettlementStatus.SETTLED if method == PaymentMethod.CASH else SettlementStatus.PENDING
                    svc.create(
                        student_id=sid,
                        enrollment_id=enr.enrollment_id,
                        amount=fee.amount_due,
                        method=method.value,
                        cost_center=enr.group_id and ledger.groups.get(enr.group_id).cost_center,
                        description=f"قسط {fee.month}",
                        on_date=today - timedelta(days=30 * (num_paid - m_idx)),
                        settlement_status=settlement.value,
                    )
                    print(f"    Receipt student {sid}, month {m_idx+1}: {fee.amount_due} ({method.value})")
                except Exception as e:
                    print(f"    Receipt error: {safe(str(e))}")


def create_attendance(ctx, student_ids, group_ids):
    print("Creating attendance...")
    svc = ctx.svc.attendance
    ledger = ctx.svc.ledger()
    today = date.today()

    for week in range(4):
        week_start = today - timedelta(weeks=week)
        for gid in group_ids:
            group = ledger.groups.get(gid)
            if not group or not group.instructor_id:
                continue
            for session_num in range(2):
                session_date = week_start + timedelta(days=session_num * 3)
                if session_date > today:
                    continue
                try:
                    session_id = svc.create_session(
                        group_id=gid,
                        on_date=session_date,
                        start=time(16, 0),
                        end=time(18, 0),
                        instructor_id=group.instructor_id,
                        course_level=f"{group.cost_center} - {group.level}" if group.level else group.cost_center,
                        status="held",
                    )
                    enrs = [e for e in ledger.enrollments if e.group_id == gid and e.status == "active"]
                    for enr in enrs:
                        r = (enr.student_id + session_id + week) % 100
                        status = "present" if r < 85 else ("absent" if r < 95 else "late")
                        try:
                            svc.mark(session_id, enr.student_id, status)
                        except Exception:
                            pass
                except Exception:
                    pass


def create_expenses(ctx):
    print("Creating expenses...")
    svc = ctx.svc.journal
    today = date.today()
    for month_offset in range(3):
        month_start = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
        for _ in range(10):
            exp_date = month_start + timedelta(days=random.randint(0, 27))
            amount = round(random.uniform(100, 5000), 2)
            category = EXPENSE_CATEGORIES[random.randint(0, len(EXPENSE_CATEGORIES) - 1)]
            try:
                svc.add_expense(
                    amount=amount,
                    description=f"مصروف {category} - {exp_date}",
                    category=category,
                    on_date=exp_date,
                    recipient=f"مورد {random.randint(1, 10)}",
                )
            except Exception:
                pass


def main():
    print("=" * 60)
    print("Initializing Fantasia CRP with Fake Data")
    print("=" * 60)

    ctx = build_context()
    create_users(ctx)

    ctx.auth.login("owner", "owner123")
    print(f"Logged in as: owner (Role.OWNER)")

    instructor_ids = create_instructors(ctx)
    employee_ids = create_employees(ctx)
    group_ids = create_groups(ctx, instructor_ids)
    student_ids = create_students_and_enrollments(ctx, group_ids)
    create_receipts(ctx, student_ids)
    create_attendance(ctx, student_ids, group_ids)
    create_expenses(ctx)

    print("\n" + "=" * 60)
    print("Done!")
    print("=" * 60)
    print(f"Students: {len(student_ids)}")
    print(f"Instructors: {len(instructor_ids)}")
    print(f"Employees: {len(employee_ids)}")
    print(f"Groups: {len(group_ids)}")
    print("\nLogin credentials:")
    print("  Owner:      owner     / owner123")
    print("  Reception:  reception / reception123")
    print("  Accountant: accountant / accountant123")


if __name__ == "__main__":
    main()
