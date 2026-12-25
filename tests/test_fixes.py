"""Tests for the bug fixes + new features from TESTER_REPORT.md.

Run:  python -m pytest -q tests/test_fixes.py
"""
from __future__ import annotations

from datetime import date

import pytest

import config
from core.audit import AuditService
from core.auth import AuthError, AuthService, Session, csrf_token, current_session, validate_csrf
from core.context import AppContext
from core.excel_repo import ExcelRepository
from core.schemas import Sheet
from services.registry import Services
from ui.app import register_all


def _make_ctx(tmp_path, monkeypatch):
    for name in ("RECEIPTS_DIR", "INSTRUCTORS_DIR", "EMPLOYEES_DIR", "EXPORT_DIR", "BACKUP_DIR"):
        monkeypatch.setattr(config, name, tmp_path / name.lower())
    session = Session()
    repo = ExcelRepository(tmp_path / "academy.xlsx", tmp_path / "backups",
                           current_user=lambda: session.username)
    repo.ensure_workbook()
    audit = AuditService(repo, lambda: session.username)
    ctx = AppContext(repo, audit, session, AuthService(repo, audit, session),
                     svc=Services(repo, lambda: session.username))
    ctx.auth.first_run_setup(("owner", "Owner#12345"), ("reception", "Recep#12345"))
    register_all(ctx)
    return ctx


def _populate(ctx):
    s = ctx.svc
    iid = s.instructors.add("كريم حسن", "01199998888", 120)
    gid = s.groups.add("بايثون أونلاين", "برمجة", "مبتدئ", iid, "سبت وثلاثاء", "online")
    sid = s.students.register(dict(name_ar="عمر أحمد سمير", parent_mobile="01012345678"),
                              enrollment=dict(group_id=gid, start_date=date.today(),
                                              monthly_fee=1500, months=3))
    eid = s.ledger().student_enrollments(sid)[0].enrollment_id
    return dict(iid=iid, gid=gid, sid=sid, eid=eid)


# --------------------------------------------------------------------------- UX: remove student from group

def test_remove_student_from_group_cancels_enrollment(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    before = ctx.svc.ledger().student_enrollments(ids["sid"])
    assert len(before) == 1 and before[0].status in ("active", "paused")

    ctx.svc.students.remove_from_group(ids["sid"], ids["gid"])

    after = ctx.svc.ledger().student_enrollments(ids["sid"])
    assert len(after) == 1
    assert after[0].status == "cancelled", f"expected cancelled, got {after[0].status}"


def test_remove_student_from_group_raises_when_not_enrolled(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    other_gid = ctx.svc.groups.add("أردوينو", "أردوينو", "مبتدئ", ids["iid"], "", "onsite")
    with pytest.raises(Exception):
        ctx.svc.students.remove_from_group(ids["sid"], other_gid)


# --------------------------------------------------------------------------- UX: delete instructor

def test_delete_instructor_soft_deletes(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    before = ctx.repo.get(Sheet.INSTRUCTORS, instructor_id=ids["iid"])
    assert before.status == "active"

    # cancel the enrollment first so the group is no longer active
    ctx.svc.students.remove_from_group(ids["sid"], ids["gid"])

    ctx.svc.instructors.delete(ids["iid"])

    after = ctx.repo.get(Sheet.INSTRUCTORS, instructor_id=ids["iid"])
    assert after.status == "inactive", f"expected inactive, got {after.status}"


def test_delete_instructor_guards_active_group(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    # instructor has an active group -> delete should be blocked
    with pytest.raises(Exception):
        ctx.svc.instructors.delete(ids["iid"])


# --------------------------------------------------------------------------- Certificate: font + course name + A4

def test_certificate_pdf_builds_with_course_name(tmp_path, monkeypatch):
    from export.pdf_certificate import build_certificate_pdf
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    st = ctx.repo.get(Sheet.STUDENTS, student_id=ids["sid"])

    out = tmp_path / "cert.pdf"
    build_certificate_pdf(out, dict(
        name_ar=st.name_ar, program="دورة بايثون مخصصة", level="مبتدئ",
        grade_label="امتياز", issue_date=date.today().isoformat(),
        academy_name=config.ACADEMY_FULL_NAME_AR))
    assert out.exists() and out.stat().st_size > 0
    assert out.read_bytes()[:5] == b"%PDF-"


def test_certificate_pdf_is_a4_landscape(tmp_path, monkeypatch):
    from export.pdf_certificate import build_certificate_pdf
    from reportlab.lib.pagesizes import A4, landscape as _land
    out = tmp_path / "cert_a4.pdf"
    build_certificate_pdf(out, dict(
        name_ar="أحمد محمد", program="بايثون", level="مبتدئ",
        grade_label="امتياز", issue_date=date.today().isoformat(),
        academy_name=config.ACADEMY_FULL_NAME_AR))
    assert out.exists()
    try:
        from pypdf import PdfReader
        r = PdfReader(str(out))
        w = float(r.pages[0].mediabox.width)
        h = float(r.pages[0].mediabox.height)
        exp_w, exp_h = _land(A4)
        assert abs(w - exp_w) < 2 and abs(h - exp_h) < 2, f"not A4 landscape: {w}x{h}"
    except ImportError:
        pass


# --------------------------------------------------------------------------- Receipt: "استلمنا من" configurable

def test_receipt_create_saves_received_from(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    rec = ctx.svc.receipts.create(
        student_id=ids["sid"], amount=1500, method="cash",
        enrollment_id=ids["eid"], received_from="أبو الطالب")
    stored = ctx.repo.get(Sheet.RECEIPTS, serial=rec.serial)
    assert stored.received_from == "أبو الطالب"


def test_receipt_pdf_data_uses_received_from(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    rec = ctx.svc.receipts.create(
        student_id=ids["sid"], amount=1500, method="cash",
        enrollment_id=ids["eid"], received_from="أم الطالب")
    data = ctx.svc.receipts.pdf_data(rec.serial)
    assert data["received_from"] == "أم الطالب"

    # falls back to student name when not provided
    rec2 = ctx.svc.receipts.create(student_id=ids["sid"], amount=500, method="cash",
                                   enrollment_id=ids["eid"])
    data2 = ctx.svc.receipts.pdf_data(rec2.serial)
    st = ctx.repo.get(Sheet.STUDENTS, student_id=ids["sid"])
    assert data2["received_from"] == st.name_ar


def test_receipt_pdf_builds_with_received_from(tmp_path, monkeypatch):
    from export.pdf_receipt import build_receipt_pdf
    out = tmp_path / "receipt_rf.pdf"
    build_receipt_pdf(out, dict(
        serial=221, date=date.today(), student_name="عمر أحمد سمير",
        received_from="أبو عمر", amount=1500, method="cash",
        description="اشتراك", cost_center="بايثون أونلاين",
        remaining=3000, user="reception", status="active"))
    assert out.exists() and out.stat().st_size > 0


# --------------------------------------------------------------------------- A4 receipt PDF

def test_receipt_pdf_is_a4(tmp_path, monkeypatch):
    from export.pdf_receipt import build_receipt_pdf
    from reportlab.lib.pagesizes import A4
    out = tmp_path / "receipt_a4.pdf"
    build_receipt_pdf(out, dict(
        serial=222, date=date.today(), student_name="أحمد", amount=1000,
        method="cash", description="رسوم", user="reception", status="active"))
    assert out.exists()
    try:
        from pypdf import PdfReader
        r = PdfReader(str(out))
        w = float(r.pages[0].mediabox.width)
        h = float(r.pages[0].mediabox.height)
        exp_w, exp_h = A4
        assert abs(w - exp_w) < 2 and abs(h - exp_h) < 2, f"not A4: {w}x{h}"
    except ImportError:
        pass


# --------------------------------------------------------------------------- Security A3: per-client sessions

def test_current_session_returns_session_outside_request(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    s = current_session()
    assert isinstance(s, Session)


# --------------------------------------------------------------------------- Security A4: CSRF helpers

def test_csrf_token_and_validate(tmp_path, monkeypatch):
    _make_ctx(tmp_path, monkeypatch)
    t = csrf_token()
    assert isinstance(t, str) and len(t) > 20
    validate_csrf(t)  # should not raise
    with pytest.raises(AuthError):
        validate_csrf("wrong-token")


# --------------------------------------------------------------------------- Security A1: /data serves only screenshots dir

def test_data_route_serves_screenshots_only(tmp_path, monkeypatch):
    assert config.PAYMENT_SCREENSHOTS_DIR.name == "payment_screenshots"
    assert config.DATA_DIR.name == "data"
    assert config.PAYMENT_SCREENSHOTS_DIR != config.DATA_DIR


# --------------------------------------------------------------------------- Login session persistence across client navigations

def test_login_persists_across_page_clients_and_isolates_browsers(tmp_path, monkeypatch):
    from core.context import build_context
    import core.auth as auth_mod

    monkeypatch.setattr(config, "DB_PATH", tmp_path / "academy.db")
    monkeypatch.setattr(config, "BACKUP_DIR", tmp_path / "backups")
    auth_mod._client_sessions.clear()

    ctx = build_context()
    ctx.auth.first_run_setup(("owner", "Owner#12345"), ("reception", "Recep#12345"))

    # Simulate Browser A: client 1 on /login, then client 2 on /dashboard
    user_storage_a: dict = {}
    client_1 = object()
    client_2 = object()

    class _FakeStorage:
        secret = "test-secret"

        def __init__(self, store):
            self.user = store

    class _FakeUI:
        class context:
            client = None

    class _FakeApp:
        storage = _FakeStorage(user_storage_a)

    import nicegui
    monkeypatch.setattr(nicegui, "ui", _FakeUI)
    monkeypatch.setattr(nicegui, "app", _FakeApp)

    # Login on Client 1 (/login)
    _FakeUI.context.client = client_1
    ctx.auth.login("owner", "Owner#12345")
    assert ctx.session.is_authenticated
    assert ctx.session.username == "owner"

    # Navigate to /dashboard -> new Client 2, same browser storage
    _FakeUI.context.client = client_2
    assert ctx.session.is_authenticated
    assert ctx.session.username == "owner"

    # Simulate Browser B: different user_storage_b -> must NOT be logged in as owner
    _FakeApp.storage = _FakeStorage({})
    _FakeUI.context.client = object()
    assert not ctx.session.is_authenticated
    auth_mod._client_sessions.clear()


def test_no_undefined_config_attributes():
    import ast
    import glob
    misses = []
    for pat in ("*.py", "core/**/*.py", "services/**/*.py", "ui/**/*.py", "export/**/*.py"):
        for f in glob.glob(pat, recursive=True):
            tree = ast.parse(open(f, encoding="utf-8").read())
            for n in ast.walk(tree):
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "config":
                    if not hasattr(config, n.attr):
                        misses.append((f, n.lineno, n.attr))
    assert misses == [], f"Undefined config attributes: {misses}"


# --------------------------------------------------------------------------- Print & PDF hardening

def test_receipt_pdf_has_no_alpha_or_smask_and_is_a4(tmp_path):
    from export.pdf_receipt import build_receipt_pdf
    for kw in (dict(reprint=False, status="active"),
               dict(reprint=True, status="active"),
               dict(reprint=False, status="reversed")):
        out = tmp_path / f"rec_{kw['reprint']}_{kw['status']}.pdf"
        build_receipt_pdf(out, dict(
            serial=225, date=date.today(), student_name="أحمد علي",
            amount=1000, method="cash", description="اشتراك",
            user="reception", status=kw["status"]), reprint=kw["reprint"])
        raw = out.read_bytes()
        assert b"/CA " not in raw and b"/ca " not in raw, "Unexpected alpha ExtGState in receipt PDF"
        assert b"/SMask" not in raw, "Unexpected SMask alpha stream in receipt PDF"
        assert b"595.2756 841.8898" in raw, "Receipt PDF is not A4"


def test_certificate_pdf_has_no_smask(tmp_path):
    from export.pdf_certificate import build_certificate_pdf
    out = tmp_path / "cert_no_smask.pdf"
    build_certificate_pdf(out, dict(
        name_ar="أحمد محمد", program="بايثون", level="مبتدئ",
        grade_label="امتياز", issue_date=date.today().isoformat(),
        academy_name=config.ACADEMY_FULL_NAME_AR))
    raw = out.read_bytes()
    assert b"/SMask" not in raw, "Unexpected SMask alpha stream in certificate PDF"


def test_print_path_uses_gdi_and_raises_clear_error_on_failure(tmp_path, monkeypatch):
    import sys
    from export import service as ex
    from services.common import ServiceError

    with pytest.raises(ServiceError):
        ex.print_path(tmp_path / "missing.pdf")

    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    called = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(ex, "_print_pdf_gdi_windows", lambda p: called.append(p))
    ex.print_path(pdf)
    assert called == [pdf]

    def fail_gdi(_p):
        raise RuntimeError("no printer")

    def fail_startfile(*_a, **_kw):
        raise OSError("WinError 1155")

    monkeypatch.setattr(ex, "_print_pdf_gdi_windows", fail_gdi)
    monkeypatch.setattr(ex.os, "startfile", fail_startfile, raising=False)
    with pytest.raises(ServiceError):
        ex.print_path(pdf)


# --------------------------------------------------------------------------- Group delete & Instructor monthly salary

def test_delete_group_success(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 120)
    gid = ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "", "onsite")
    ctx.svc.groups.delete_group(gid)
    g = ctx.repo.get(Sheet.GROUPS, group_id=gid)
    assert g.status == "inactive"


def test_delete_group_blocked_active_enrollment(tmp_path, monkeypatch):
    from services.common import ServiceError
    ctx = _make_ctx(tmp_path, monkeypatch)
    ids = _populate(ctx)
    with pytest.raises(ServiceError):
        ctx.svc.groups.delete_group(ids["gid"])


def test_delete_group_blocked_held_session(tmp_path, monkeypatch):
    from datetime import time as dt_time
    from services.common import ServiceError
    ctx = _make_ctx(tmp_path, monkeypatch)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 120)
    gid = ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "", "onsite")
    ctx.svc.attendance.create_session(gid, date.today(), dt_time(17, 0), dt_time(18, 30))
    with pytest.raises(ServiceError):
        ctx.svc.groups.delete_group(gid)


def test_monthly_expected_gross(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 100)
    ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "", "onsite",
                       instructor_hourly_rate=150, pay_cycle="monthly",
                       hours_per_lesson=2.0, lessons_per_month=4)
    ctx.svc.groups.add("أردوينو", "أردوينو", "مبتدئ", iid, "", "onsite",
                       instructor_hourly_rate=100, pay_cycle="monthly",
                       hours_per_lesson=1.5, lessons_per_month=8)
    # every_4_lessons group should be excluded from monthly expected gross
    ctx.svc.groups.add("روبوتيكس", "روبوتيكس", "مبتدئ", iid, "", "onsite",
                       instructor_hourly_rate=200, pay_cycle="every_4_lessons",
                       hours_per_lesson=2.0, lessons_per_month=4)

    res = ctx.svc.instructors.monthly_expected_gross(iid, date.today().year, date.today().month)
    # 150*2*4 + 100*1.5*8 = 1200 + 1200 = 2400
    assert res["expected"] == 2400.0
    assert len(res["per_group"]) == 2


def test_monthly_due_partial_payment(tmp_path, monkeypatch):
    from datetime import time as dt_time, timedelta
    ctx = _make_ctx(tmp_path, monkeypatch)
    t = date.today()
    month_start = t.replace(day=1)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 100)
    gid = ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "", "onsite",
                             instructor_hourly_rate=100, pay_cycle="monthly",
                             hours_per_lesson=2.0, lessons_per_month=4)
    # Create held sessions on distinct days in the current month so record_payment has accrued gross >= partial amounts
    for day_offset in range(4):
        ctx.svc.attendance.create_session(gid, month_start + timedelta(days=day_offset), dt_time(17, 0), dt_time(19, 0))

    d_from, d_to = t.replace(day=1), t
    ctx.svc.instructors.record_payment(iid, d_from, d_to, 300, method="cash")
    due1 = ctx.svc.instructors.monthly_due(iid, t.year, t.month)
    assert due1["expected"] == 800.0
    assert due1["paid"] == 300.0
    assert due1["remaining"] == 500.0

    ctx.svc.instructors.record_payment(iid, d_from, d_to, 200, method="cash")
    due2 = ctx.svc.instructors.monthly_due(iid, t.year, t.month)
    assert due2["paid"] == 500.0
    assert due2["remaining"] == 300.0

    # Statement PDF renders with monthly_summary
    from export.pdf_instructor import build_instructor_pdf
    st = ctx.svc.instructors.statement(iid, d_from, d_to)
    assert st["monthly_summary"] is not None
    out = tmp_path / "inst_monthly.pdf"
    build_instructor_pdf(out, st, user="owner")
    assert out.exists() and out.stat().st_size > 0


def test_monthly_without_hours_or_lessons(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 120)
    ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "", "onsite", pay_cycle="monthly")
    res = ctx.svc.instructors.monthly_due(iid, date.today().year, date.today().month)
    assert res["expected"] == 0.0
    assert res["per_group"] == []


# --------------------------------------------------------------------------- Instructor salary algorithm bug fixes

def test_summary_group_filter_isolates_paid(tmp_path, monkeypatch):
    from datetime import time as dt_time, timedelta
    ctx = _make_ctx(tmp_path, monkeypatch)
    t = date.today()
    d0 = t.replace(day=1)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 100)
    g1 = ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "", "onsite")
    g2 = ctx.svc.groups.add("أردوينو", "أردوينو", "مبتدئ", iid, "", "onsite")
    ctx.svc.attendance.create_session(g1, d0, dt_time(17, 0), dt_time(19, 0))
    ctx.svc.attendance.create_session(g2, d0 + timedelta(days=1), dt_time(17, 0), dt_time(19, 0))

    # Pay only for Group 1
    ctx.svc.instructors.record_payment(iid, d0, t, 200, method="cash", group_id=g1)

    row_g1 = ctx.svc.instructors.summary(d0, t, group_id=g1)[0]
    row_g2 = ctx.svc.instructors.summary(d0, t, group_id=g2)[0]
    assert row_g1["paid"] == 200.0 and row_g1["net_due"] == 0.0
    assert row_g2["paid"] == 0.0 and row_g2["net_due"] == 200.0


def test_group_custom_rate_preserved_after_base_rate_change(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 100)
    gid = ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "", "onsite", instructor_hourly_rate=250)
    ctx.svc.instructors.change_rate(iid, 150, date.today())
    assert ctx.svc.instructors.rate_for(iid, date.today(), group_id=gid) == 250.0


def test_4_lesson_milestone_not_hidden_by_general_payment(tmp_path, monkeypatch):
    from datetime import time as dt_time, timedelta
    ctx = _make_ctx(tmp_path, monkeypatch)
    t = date.today()
    d0 = t.replace(day=1)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 100)
    g_monthly = ctx.svc.groups.add("شهري", "برمجة", "مبتدئ", iid, "", "onsite", pay_cycle="monthly")
    g_4 = ctx.svc.groups.add("كل4", "روبوتيكس", "مبتدئ", iid, "", "onsite", pay_cycle="every_4_lessons")

    ctx.svc.attendance.create_session(g_monthly, d0, dt_time(15, 0), dt_time(17, 0))
    for i in range(4):
        ctx.svc.attendance.create_session(g_4, d0 + timedelta(days=i), dt_time(17, 0), dt_time(19, 0))

    # General payment (group_id=None) for the monthly session
    ctx.svc.instructors.record_payment(iid, d0, t, 200, method="cash", group_id=None)

    milestones = ctx.svc.instructors.pending_4_lesson_milestones(iid)
    assert len(milestones) == 1 and milestones[0]["group_id"] == g_4


def test_session_ids_payment_isolates_period_adjustments(tmp_path, monkeypatch):
    from datetime import time as dt_time, timedelta
    ctx = _make_ctx(tmp_path, monkeypatch)
    t = date.today()
    d0 = t.replace(day=1)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 100)
    gid = ctx.svc.groups.add("كل4", "روبوتيكس", "مبتدئ", iid, "", "onsite", pay_cycle="every_4_lessons")
    sids = [
        ctx.svc.attendance.create_session(gid, d0 + timedelta(days=i), dt_time(17, 0), dt_time(19, 0))
        for i in range(4)
    ]
    ctx.svc.instructors.set_adjustments(iid, d0, t, bonuses=500, deductions=0)

    pid = ctx.svc.instructors.record_payment(iid, d0, t, 800, method="cash", group_id=gid, session_ids=sids)
    pay_rec = ctx.repo.get(Sheet.INSTRUCTOR_PAYMENTS, id=pid)
    assert pay_rec.bonuses == 0.0 and pay_rec.deductions == 0.0 and pay_rec.net == 800.0


def test_update_payment_system_monthly_settings_and_excludes_inactive_groups(tmp_path, monkeypatch):
    ctx = _make_ctx(tmp_path, monkeypatch)
    iid = ctx.svc.instructors.add("كريم حسن", "01199998888", 100)
    g1 = ctx.svc.groups.add("بايثون", "برمجة", "مبتدئ", iid, "السبت 5-7", "onsite")
    g2 = ctx.svc.groups.add("مجموعة محذوفة", "برمجة", "مبتدئ", iid, "", "onsite")
    ctx.svc.groups.delete_group(g2)

    groups = ctx.svc.instructors.groups_for_instructor(iid)
    assert [g["group_id"] for g in groups] == [g1]

    ctx.svc.instructors.update_payment_system(
        iid,
        group_settings={
            g1: {"rate": 180, "pay_cycle": "monthly", "hours_per_lesson": 2.0, "lessons_per_month": 4}
        },
    )
    updated = ctx.svc.instructors.groups_for_instructor(iid)[0]
    assert updated["custom_rate"] == 180.0
    assert updated["hours_per_lesson"] == 2.0
    assert updated["lessons_per_month"] == 4
