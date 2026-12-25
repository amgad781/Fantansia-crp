"""Glue between services and the PDF builders: choose file names, write, audit-log, open."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import webbrowser
from datetime import date
from pathlib import Path
from typing import Optional

import config
from core.audit import Action
from core.schemas import Sheet


def _safe(name: str) -> str:
    return re.sub(r"[\\/:*?\"<>|\s]+", "_", name).strip("_") or "x"


def export_student_certificate(
    ctx,
    student_id: int,
    program: str = "",
    level: str = "",
    grade: str = "",
    grade_label: str = "امتياز",
    instructor_name: str = "",
    notes: str = "",
    issue_date: Optional[date | str] = None,
    record_history: bool = True,
) -> Path:
    from export.pdf_certificate import build_certificate_pdf

    from services.students import transliterate_ar_to_en
    led = ctx.svc.ledger()
    st = led.students.get(student_id)
    if not st:
        from services.common import ServiceError
        raise ServiceError("الطالب غير موجود.")
    enrs = led.student_enrollments(student_id)
    grp = led.groups.get(enrs[0].group_id) if enrs else None
    prog = program or (grp.cost_center if grp else "البرمجة والروبوتيكس")
    lvl = level or (grp.level if grp and grp.level else "مبتدئ")
    eff_grade = grade or grade_label or "امتياز"
    eff_date = issue_date or date.today()
    name_en = getattr(st, "name_en", None) or transliterate_ar_to_en(st.name_ar)
    eff_notes = notes or (f"بإشراف المدرب: {instructor_name}" if instructor_name else "")
    data = dict(
        student_id=st.student_id,
        name_ar=st.name_ar,
        name_en=name_en,
        program=prog,
        level=lvl,
        grade=eff_grade,
        grade_label=eff_grade,
        instructor=instructor_name,
        notes=eff_notes,
        issue_date=eff_date,
    )
    path = config.EXPORT_DIR / "certificates" / f"certificate_{st.student_id}_{_safe(prog)}_{_safe(lvl)}.pdf"
    build_certificate_pdf(path, data)
    if record_history:
        ctx.svc.students.add_certificate(
            student_id=st.student_id,
            program=prog,
            level=lvl,
            grade=eff_grade,
            instructor=instructor_name,
            issue_date=eff_date,
            notes=eff_notes,
            pdf_path=str(path),
        )
    ctx.audit.log(Action.EXPORT_PDF, Sheet.STUDENTS.value, f"cert|{student_id}")
    return path


def export_period_report_pdf(ctx, d_from: date | str, d_to: date | str, program: str = "") -> Path:
    from export.pdf_report import build_report_pdf

    data = ctx.svc.reports.period_analysis(d_from, d_to, program=program)
    lo, hi = data["period_from"], data["period_to"]
    prog_tag = f"_{_safe(program)}" if program else ""
    path = config.EXPORT_DIR / f"report_analysis_{lo:%Y-%m-%d}_{hi:%Y-%m-%d}{prog_tag}.pdf"
    build_report_pdf(path, data, user=ctx.session.username)
    ctx.audit.log(Action.EXPORT_PDF, "Reports", f"{lo}..{hi}")
    return path


def export_receipt(ctx, serial: int, reprint: bool = False) -> Path:
    from export.pdf_receipt import build_receipt_pdf

    d = ctx.svc.receipts.pdf_data(serial)
    path = config.RECEIPTS_DIR / f"receipt_{serial}.pdf"
    build_receipt_pdf(path, d, reprint=reprint)
    ctx.audit.log(Action.EXPORT_PDF, Sheet.RECEIPTS.value, serial)
    return path


def export_instructor_statement(ctx, instructor_id: int, d_from: Optional[date] = None, d_to: Optional[date] = None,
                                *, group_id: Optional[int] = None, group_ids: Optional[list[int]] = None,
                                months: Optional[list[str]] = None, session_ids: Optional[list[int]] = None,
                                custom_title: Optional[str] = None, custom_item_label: Optional[str] = None,
                                custom_item_amount: float = 0.0, notes: Optional[str] = None,
                                payment_id: Optional[int] = None) -> Path:
    from export.pdf_instructor import build_instructor_pdf

    st = ctx.svc.instructors.statement(
        instructor_id, d_from, d_to,
        group_id=group_id, group_ids=group_ids,
        months=months, session_ids=session_ids,
        custom_title=custom_title, custom_item_label=custom_item_label,
        custom_item_amount=custom_item_amount, notes=notes,
        payment_id=payment_id,
    )
    lo, hi = st["period_from"], st["period_to"]
    tag = f"{lo:%Y-%m-%d}_{hi:%Y-%m-%d}" if (lo.day != 1 or lo.month != hi.month) else f"{lo:%Y-%m}"
    if st.get("group_label"):
        tag += f"_{_safe(st['group_label'])}"
    if payment_id is not None:
        tag += f"_pay{payment_id}"
    path = config.INSTRUCTORS_DIR / f"instructor_{_safe(st['name'])}_{tag}.pdf"
    build_instructor_pdf(path, st, user=ctx.session.username)
    ctx.audit.log(Action.EXPORT_PDF, Sheet.INSTRUCTORS.value, instructor_id)
    return path


def export_payslip(ctx, employee_id: int, month: str) -> Path:
    from export.pdf_payslip import build_payslip_pdf

    d = ctx.svc.employees.payslip_data(employee_id, month)
    path = config.EMPLOYEES_DIR / f"payslip_{_safe(d['name'])}_{month}.pdf"
    build_payslip_pdf(path, d, user=ctx.session.username)
    ctx.audit.log(Action.EXPORT_PDF, Sheet.EMPLOYEE_PAYMENTS.value, f"{employee_id}|{month}")
    return path


def export_all_payslips(ctx, month: str) -> tuple[Path, list[Path]]:
    """One payslip per employee + a summary PDF. Returns (summary_path, payslip_paths)."""
    from export.pdf_payslip import build_payroll_summary_pdf

    from services.common import ServiceError
    rows = ctx.svc.employees.month_rows(month)
    if not rows:
        raise ServiceError("لا يوجد موظفون.")
    slips = [export_payslip(ctx, r["employee_id"], month) for r in rows]
    rows = ctx.svc.employees.month_rows(month)                    # refreshed (rows now saved)
    summary = config.EMPLOYEES_DIR / f"payroll_{month}.pdf"
    build_payroll_summary_pdf(summary, month, rows, user=ctx.session.username)
    ctx.audit.log(Action.EXPORT_PDF, Sheet.EMPLOYEE_PAYMENTS.value, f"all|{month}")
    return summary, slips


def open_path(path: Path | str, folder: bool = False) -> None:
    """Open a file (or its folder) with the OS default app. Local desktop use only."""
    target = Path(path)
    if folder:
        target = target.parent
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(target))                              # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
    except Exception:
        webbrowser.open(target.as_uri())


def _print_pdf_gdi_windows(target: Path) -> None:
    """Render each PDF page at 300 DPI via pypdfium2 and send directly to the default Windows printer."""
    import pypdfium2 as pdfium
    import win32print
    import win32ui
    from PIL import ImageWin

    printer_name = win32print.GetDefaultPrinter()
    if not printer_name:
        raise RuntimeError("No default printer configured")

    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(printer_name)
    try:
        pw = dc.GetDeviceCaps(8)   # HORZRES
        ph = dc.GetDeviceCaps(10)  # VERTRES
        doc = pdfium.PdfDocument(str(target))
        try:
            dc.StartDoc(target.name)
            try:
                for page in doc:
                    bitmap = page.render(scale=300 / 72)
                    img = bitmap.to_pil().convert("RGB")
                    # Fit image within printable area while preserving aspect ratio
                    iw, ih = img.size
                    ratio = min(pw / max(iw, 1), ph / max(ih, 1))
                    dw, dh = max(1, int(iw * ratio)), max(1, int(ih * ratio))
                    x0 = max(0, (pw - dw) // 2)
                    y0 = max(0, (ph - dh) // 2)
                    dc.StartPage()
                    ImageWin.Dib(img).draw(dc.GetHandleOutput(), (x0, y0, x0 + dw, y0 + dh))
                    dc.EndPage()
                dc.EndDoc()
            except Exception:
                try:
                    dc.AbortDoc()
                except Exception:
                    pass
                raise
        finally:
            doc.close()
    finally:
        dc.DeleteDC()


def print_path(path: Path | str) -> None:
    """Print a PDF directly via Windows GDI (works even when Edge/MSEdgePDF has no print verb),
    falling back to shell print or raising a clear ServiceError on failure."""
    from services.common import ServiceError

    target = Path(path)
    if not target.exists():
        raise ServiceError("الملف غير موجود للطباعة.")

    if sys.platform.startswith("win"):
        if target.suffix.lower() == ".pdf":
            try:
                _print_pdf_gdi_windows(target)
                return
            except Exception:
                pass
        try:
            os.startfile(str(target), "print")  # type: ignore[attr-defined]
            return
        except Exception as exc:
            raise ServiceError(
                "تعذر إرسال الملف للطباعة مباشرة. تأكد من توصيل الطابعة الافتراضية أو افتح الملف للطباعة يدويًا."
            ) from exc

    open_path(target)


def open_url(url: str) -> None:
    webbrowser.open(url)


def export_student_report(
    ctx,
    student_id: int,
    sections: dict[str, bool],
    *,
    group_id: Optional[int] = None,
    d_from: Optional[date | str] = None,
    d_to: Optional[date | str] = None,
    hide_financials: bool = False,
    custom_notes: str = "",
) -> Path:
    """Generate a configurable student report PDF.

    ``sections`` is a dict with bool values for any of:
        personal, enrollment, fee_lines, receipts, attendance, assessment, certificates, notes
    """
    from export.pdf_student_report import build_student_report_pdf

    import config as _cfg

    # Normalise date bounds
    if isinstance(d_from, str) and d_from.strip():
        d_from = date.fromisoformat(d_from.strip()[:10])
    elif not isinstance(d_from, date):
        d_from = None

    if isinstance(d_to, str) and d_to.strip():
        d_to = date.fromisoformat(d_to.strip()[:10])
    elif not isinstance(d_to, date):
        d_to = None

    if group_id:
        try:
            group_id = int(group_id)
        except (ValueError, TypeError):
            group_id = None

    led = ctx.svc.ledger()
    st = led.students.get(student_id)
    if not st:
        from services.common import ServiceError
        raise ServiceError("الطالب غير موجود.")

    from services.students import transliterate_ar_to_en

    # ── Personal ──────────────────────────────────────────────────────────
    student_dict = {
        "student_id": st.student_id,
        "name_ar": st.name_ar,
        "name_en": getattr(st, "name_en", None) or transliterate_ar_to_en(st.name_ar),
        "dob": st.dob,
        "age_group": st.age_group,
        "grade": st.grade,
        "school": st.school,
        "parent_mobile": st.parent_mobile,
        "address": st.address,
        "source": st.source,
        "status": st.status,
    }

    # ── Enrollments ───────────────────────────────────────────────────────
    enrollments_data = []
    if sections.get("enrollment"):
        STATUS_AR_ENR = {"active": "نشط", "paused": "متوقف مؤقتًا", "completed": "منتهي", "cancelled": "ملغي"}
        ITEM_AR = {"monthly": "اشتراك شهري", "contest": "رسوم مسابقة", "other": "أخرى"}
        STATE_AR = {"paid": "مسدد", "partial": "جزئي", "unpaid": "غير مسدد"}

        enrs = led.student_enrollments(student_id)
        if group_id:
            enrs = [e for e in enrs if e.group_id == group_id]

        for enr in enrs:
            sm = led.summary(enr.enrollment_id)
            g = led.groups.get(enr.group_id)
            from services.common import month_label

            fee_lines = []
            if sections.get("fee_lines", True) and not hide_financials:
                fee_lines = [
                    dict(
                        item=line.item,
                        item_ar=ITEM_AR.get(line.item, line.item),
                        month=month_label(line.month),
                        due=line.due,
                        paid=line.paid,
                        remaining=line.remaining,
                        state_ar=STATE_AR.get(line.state, line.state),
                    )
                    for line in sm.lines
                ]

            enrollments_data.append(dict(
                enrollment_id=enr.enrollment_id,
                group_label=ctx.svc.groups.label(g) if g else f"مجموعة {enr.group_id}",
                status_ar=STATUS_AR_ENR.get(enr.status, enr.status),
                start_date=str(enr.start_date),
                due=sm.due,
                paid=sm.paid,
                remaining_fees=sm.remaining_fees,
                credit=sm.credit,
                purchased=sm.purchased,
                consumed=sm.consumed,
                remaining_lessons=sm.remaining_lessons,
                absences=sm.absences,
                fee_lines=fee_lines,
            ))

    # ── Receipts ──────────────────────────────────────────────────────────
    receipts_data = []
    if sections.get("receipts") and not hide_financials:
        METHOD_AR = _cfg.PAYMENT_METHODS_AR
        STATUS_REC_AR = {"active": "فعال", "reversed": "ملغي"}
        for r in led.receipts:
            if r.student_id == student_id:
                if d_from and r.date < d_from:
                    continue
                if d_to and r.date > d_to:
                    continue
                receipts_data.append(dict(
                    serial=r.serial,
                    date=str(r.date),
                    amount=r.amount,
                    method=r.method,
                    method_ar=METHOD_AR.get(r.method, r.method),
                    description=r.description,
                    status=r.status,
                    status_ar=STATUS_REC_AR.get(r.status, r.status),
                ))
        receipts_data.sort(key=lambda x: x["serial"], reverse=True)

    # ── Attendance ────────────────────────────────────────────────────────
    attendance_data = []
    if sections.get("attendance"):
        from services.attendance import STATUS_AR as ATT_STATUS_AR
        ATT_AR = ATT_STATUS_AR
        SESSION_STATUS_AR = {"held": "منعقدة", "cancelled": "ملغاة", "postponed": "مؤجلة"}
        for a in led.attendance:
            if a.student_id != student_id:
                continue
            s = led.sessions.get(a.session_id)
            if not s:
                continue
            if group_id and s.group_id != group_id:
                continue
            if d_from and s.date < d_from:
                continue
            if d_to and s.date > d_to:
                continue
            g = led.groups.get(s.group_id)
            attendance_data.append(dict(
                date=str(s.date),
                time=f"{s.start_time:%H:%M}" if s.start_time else "",
                group=g.cost_center if g else "—",
                status=a.status,
                status_ar=ATT_AR.get(a.status, a.status),
                session_status=SESSION_STATUS_AR.get(s.status, s.status),
            ))
        attendance_data.sort(key=lambda x: x["date"], reverse=True)

    # ── Assessment ────────────────────────────────────────────────────────
    assessment_data = None
    if sections.get("assessment"):
        assess_obj = ctx.svc.students.latest_assessment(student_id)
        if assess_obj:
            criteria = []
            for key, label in _cfg.ASSESSMENT_CRITERIA:
                criteria.append(dict(
                    key=key,
                    label=label,
                    grade=getattr(assess_obj, f"{key}_grade", None) or "—",
                    comment=getattr(assess_obj, f"{key}_comment", None) or "",
                ))
            assessment_data = dict(
                date=str(assess_obj.date),
                assessor=assess_obj.assessor or "—",
                track=assess_obj.track or "—",
                start_level=assess_obj.start_level or "—",
                criteria=criteria,
            )

    # ── Certificates ──────────────────────────────────────────────────────
    certificates_data = []
    if sections.get("certificates"):
        certificates_data = ctx.svc.students.list_certificates(student_id)

    # Human-readable labels for header
    period_label = ""
    if d_from and d_to:
        period_label = f"من {d_from} إلى {d_to}"
    elif d_from:
        period_label = f"من {d_from} حتى اليوم"
    elif d_to:
        period_label = f"حتى {d_to}"

    group_label = ""
    if group_id:
        grp = led.groups.get(group_id)
        group_label = ctx.svc.groups.label(grp) if grp else f"مجموعة #{group_id}"

    data = dict(
        student=student_dict,
        enrollments=enrollments_data,
        receipts=receipts_data,
        attendance=attendance_data,
        assessment=assessment_data,
        certificates=certificates_data,
        period_label=period_label,
        group_label=group_label,
        hide_financials=hide_financials,
        custom_notes=custom_notes.strip() if custom_notes else "",
    )

    safe_name = _safe(st.name_ar)
    tag = ""
    if group_id:
        tag += f"_g{group_id}"
    if d_from or d_to:
        tag += f"_{d_from or 'start'}_to_{d_to or 'end'}"
    if hide_financials:
        tag += "_academic"

    path = _cfg.EXPORT_DIR / "student_reports" / f"student_report_{student_id}_{safe_name}{tag}.pdf"
    build_student_report_pdf(
        path,
        data,
        sections,
        user=ctx.session.username,
        hide_financials=hide_financials,
        custom_notes=custom_notes,
    )
    ctx.audit.log(Action.EXPORT_PDF, "Students", f"report|{student_id}")
    return path


def export_student_evaluation(ctx, student_id: int, scores: dict = None,
                               recommendation: str = "", group_id: int = None) -> Path:
    """Generate and save a printable evaluation form for a student."""
    from export.pdf_evaluation import build_evaluation_pdf

    led = ctx.svc.ledger()
    st = led.students.get(student_id)
    if not st:
        from services.common import ServiceError
        raise ServiceError("الطالب غير موجود.")
    enrs = led.student_enrollments(student_id)
    grp = None
    if group_id:
        grp = led.groups.get(group_id)
    elif enrs:
        grp = led.groups.get(enrs[0].group_id)
    data = {
        'student_name': st.name_ar,
        'level': (grp.level if grp and grp.level else ""),
        'group_label': (f"#{grp.group_id} \u2014 {grp.cost_center}" if grp else ""),
        'date': str(date.today()),
        'scores': scores or {},
        'recommendation': recommendation,
        'user': ctx.session.username,
    }
    path = config.EXPORT_DIR / "evaluations" / f"eval_{student_id}.pdf"
    build_evaluation_pdf(path, data)
    ctx.audit.log(Action.EXPORT_PDF, "Students", f"eval|{student_id}")
    return path
