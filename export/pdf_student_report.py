"""Student Individual Report PDF — configurable sections per student."""
from __future__ import annotations

import gc
from datetime import date
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import Spacer, TableStyle

from export import pdf_common as P
from services.common import money


def _section_heading(title: str, w: float):
    t = P.rtl_table([[title]], [w], header=False, font_size=11, zebra=False, align="RIGHT")
    t.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), P.BOLD, 11),
        ("TEXTCOLOR", (0, 0), (-1, -1), P.NAVY),
        ("BACKGROUND", (0, 0), (-1, -1), P.RED_LIGHT),
        ("LINEBELOW", (0, 0), (-1, -1), 1.0, P.RED),
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def _kv_table(rows: list[tuple[str, Any]], w: float):
    """Two-column key-value table (label | value) in RTL."""
    data = [[label, str(val) if val not in (None, "") else "—"] for label, val in rows]
    t = P.rtl_table(data, [w * 0.38, w * 0.62], header=False, font_size=9.5, zebra=True, align="RIGHT")
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, P.LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, P.LINE),
        ("FONT", (0, 0), (0, -1), P.BOLD, 9.5),
    ]))
    return t


def build_student_report_pdf(
    path: Path,
    data: dict[str, Any],
    sections: dict[str, bool],
    user: str = "",
    *,
    hide_financials: bool = False,
    custom_notes: str = "",
) -> Path:
    """
    Build a customizable student report PDF.

    ``sections`` keys (all bool):
        personal, enrollment, fee_lines, receipts, attendance, assessment, certificates, notes
    """
    P.register_fonts()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    W = A4[0] - 28 * mm
    story = []

    st = data["student"]
    name_ar = st.get("name_ar", "")
    name_en = st.get("name_en", "")

    # ── Main Title ──────────────────────────────────────────────────────────
    title_text = f"تقرير الطالب: {name_ar}"
    if hide_financials:
        title_text += " (التقرير الأكاديمي والتربوي)"
    title_tbl = P.rtl_table([[title_text]], [W], header=False, font_size=15, zebra=False)
    title_tbl.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), P.BOLD, 15),
        ("TEXTCOLOR", (0, 0), (-1, -1), P.RED),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(title_tbl)

    # Header info box (always shown)
    issued = str(date.today())
    info_rows = [["اسم الطالب بالإنجليزية", name_en, "تاريخ إصدار التقرير", issued]]
    if data.get("period_label") or data.get("group_label"):
        info_rows.append([
            "الفترة المحددة", data.get("period_label") or "كل الفترات المسجلة",
            "المجموعة المحددة", data.get("group_label") or "كل المجموعات",
        ])

    info_tbl = P.rtl_table(info_rows, [28 * mm, W * 0.44, 28 * mm, W - 56 * mm - W * 0.44],
                           header=False, font_size=9.5, zebra=False, align="RIGHT")
    info_tbl.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), P.BOLD, 9.5),
        ("BACKGROUND", (0, 0), (-1, -1), P.ZEBRA),
        ("BOX", (0, 0), (-1, -1), 0.6, P.LINE),
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [info_tbl, Spacer(1, 5 * mm)]

    section_num = 0

    def _next_num() -> str:
        nonlocal section_num
        section_num += 1
        ARABIC_ORDINALS = ["أولًا", "ثانيًا", "ثالثًا", "رابعًا", "خامسًا", "سادسًا", "سابعًا", "ثامنًا", "تاسعًا"]
        if section_num - 1 < len(ARABIC_ORDINALS):
            return ARABIC_ORDINALS[section_num - 1]
        return f"({section_num})"

    # ── 1. Personal Data ────────────────────────────────────────────────────
    if sections.get("personal"):
        story += [_section_heading(f"{_next_num()}: البيانات الشخصية", W), Spacer(1, 2 * mm)]
        rows = [
            ("الاسم بالعربية", st.get("name_ar")),
            ("الاسم بالإنجليزية", st.get("name_en")),
            ("تاريخ الميلاد", st.get("dob")),
            ("الفئة العمرية", st.get("age_group")),
            ("المرحلة الدراسية", st.get("grade")),
            ("المدرسة", st.get("school")),
            ("موبايل ولي الأمر", st.get("parent_mobile")),
            ("العنوان", st.get("address")),
            ("كيف عرف الأكاديمية", st.get("source")),
            ("حالة الطالب", "نشط" if st.get("status") == "active" else "غير نشط"),
        ]
        story += [_kv_table(rows, W), Spacer(1, 5 * mm)]

    # ── 2. Enrollments & Fees ───────────────────────────────────────────────
    if sections.get("enrollment"):
        sec_title = f"{_next_num()}: الاشتراكات ومتابعة الحصص" if hide_financials else f"{_next_num()}: الاشتراكات والرسوم"
        story += [_section_heading(sec_title, W), Spacer(1, 2 * mm)]
        enrollments = data.get("enrollments", [])
        if enrollments:
            for enr in enrollments:
                g_label = enr.get("group_label", "—")
                sub_heading = P.rtl_table([[f"المجموعة: {g_label}"]], [W],
                                          header=False, font_size=9.5, zebra=False, align="RIGHT")
                sub_heading.setStyle(TableStyle([
                    ("FONT", (0, 0), (-1, -1), P.BOLD, 9.5),
                    ("TEXTCOLOR", (0, 0), (-1, -1), P.NAVY),
                    ("BACKGROUND", (0, 0), (-1, -1), P.ZEBRA),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]))
                story += [sub_heading, Spacer(1, 1 * mm)]

                if hide_financials:
                    summary_rows = [
                        ("حالة الاشتراك", enr.get("status_ar", "—")),
                        ("تاريخ البداية", enr.get("start_date")),
                        ("الحصص (مشتراة / مستهلكة / متبقية)", f"{enr.get('purchased', 0)} / {enr.get('consumed', 0)} / {enr.get('remaining_lessons', 0)}"),
                        ("إجمالي الغياب", enr.get("absences", 0)),
                    ]
                else:
                    summary_rows = [
                        ("حالة الاشتراك", enr.get("status_ar", "—")),
                        ("تاريخ البداية", enr.get("start_date")),
                        ("إجمالي الرسوم المستحقة", f"{money(enr.get('due', 0))} ج.م"),
                        ("المبلغ المدفوع", f"{money(enr.get('paid', 0))} ج.م"),
                        ("المتبقي من الرسوم", f"{money(enr.get('remaining_fees', 0))} ج.م"),
                        ("رصيد دائن", f"{money(enr.get('credit', 0))} ج.م" if enr.get("credit", 0) > 0 else "لا يوجد"),
                        ("الحصص (مشتراة / مستهلكة / متبقية)", f"{enr.get('purchased', 0)} / {enr.get('consumed', 0)} / {enr.get('remaining_lessons', 0)}"),
                        ("إجمالي الغياب", enr.get("absences", 0)),
                    ]
                story += [_kv_table(summary_rows, W), Spacer(1, 2 * mm)]

                # Fee lines table (only if not hiding financials and fee_lines enabled)
                if not hide_financials and sections.get("fee_lines", True):
                    fee_lines = enr.get("fee_lines", [])
                    if fee_lines:
                        fee_rows = [["البند", "الشهر", "المستحق", "المدفوع", "المتبقي", "الحالة"]]
                        for line in fee_lines:
                            fee_rows.append([
                                line.get("item_ar", line.get("item", "")),
                                line.get("month", ""),
                                f"{money(line.get('due', 0))} ج.م",
                                f"{money(line.get('paid', 0))} ج.م",
                                f"{money(line.get('remaining', 0))} ج.م",
                                line.get("state_ar", "—"),
                            ])
                        story += [
                            P.rtl_table(fee_rows, [W * 0.18, W * 0.17, W * 0.17, W * 0.17, W * 0.17, W * 0.14],
                                        font_size=8.5),
                            Spacer(1, 4 * mm),
                        ]
        else:
            story += [P.rtl_table([["لا توجد اشتراكات مسجلة لهذا الطالب"]], [W],
                                   header=False, font_size=9, zebra=True), Spacer(1, 4 * mm)]

    # ── 3. Receipts ─────────────────────────────────────────────────────────
    if sections.get("receipts") and not hide_financials:
        story += [_section_heading(f"{_next_num()}: سجل المدفوعات (الإيصالات)", W), Spacer(1, 2 * mm)]
        receipts = data.get("receipts", [])
        if receipts:
            rec_rows = [["المسلسل", "التاريخ", "المبلغ", "طريقة الدفع", "البيان", "الحالة"]]
            for r in receipts:
                rec_rows.append([
                    str(r.get("serial", "")),
                    str(r.get("date", "")),
                    f"{money(r.get('amount', 0))} ج.م",
                    r.get("method_ar", r.get("method", "")),
                    r.get("description", "") or "—",
                    r.get("status_ar", "—"),
                ])
            rec_rows.append([
                "الإجمالي", "", f"{money(sum(r.get('amount', 0) for r in receipts if r.get('status') == 'active'))} ج.م",
                "", "", "",
            ])
            story += [
                P.rtl_table(rec_rows, [W * 0.1, W * 0.14, W * 0.16, W * 0.17, W * 0.28, W * 0.15],
                            font_size=8.5),
                Spacer(1, 5 * mm),
            ]
        else:
            story += [P.rtl_table([["لا توجد إيصالات في الفترة المحددة"]], [W], header=False, font_size=9, zebra=True),
                      Spacer(1, 4 * mm)]

    # ── 4. Attendance ───────────────────────────────────────────────────────
    if sections.get("attendance"):
        story += [_section_heading(f"{_next_num()}: سجل ومؤشرات الحضور والغياب", W), Spacer(1, 2 * mm)]
        attendance = data.get("attendance", [])
        if attendance:
            # Summary stats
            total = len(attendance)
            present = sum(1 for a in attendance if a.get("status") in ("present", "late"))
            absent = sum(1 for a in attendance if a.get("status") == "absent")
            excused = sum(1 for a in attendance if a.get("status") == "excused")
            att_pct = round((present / total) * 100, 1) if total else 0

            stat_rows = [
                ("إجمالي الحصص المسجلة", total),
                ("الحضور (حضر / متأخر)", present),
                ("الغياب بدون عذر", absent),
                ("الغياب بعذر", excused),
                ("نسبة الحضور الإجمالية", f"{att_pct}%"),
            ]
            story += [_kv_table(stat_rows, W), Spacer(1, 2 * mm)]

            # Detail table (cap at 60 items if very large to conserve PDF size and memory)
            att_rows = [["التاريخ", "الوقت", "البرنامج / المجموعة", "الحضور", "حالة الحصة"]]
            for a in attendance[:60]:
                att_rows.append([
                    a.get("date", ""),
                    a.get("time", "") or "—",
                    a.get("group", "—"),
                    a.get("status_ar", "—"),
                    a.get("session_status", "—"),
                ])
            if len(attendance) > 60:
                att_rows.append(["...", "...", f"تم عرض أحدث 60 حصة من أصل {len(attendance)}", "...", "..."])

            story += [
                P.rtl_table(att_rows, [W * 0.18, W * 0.14, W * 0.3, W * 0.2, W * 0.18], font_size=8.5),
                Spacer(1, 5 * mm),
            ]
        else:
            story += [P.rtl_table([["لا يوجد سجل حضور في الفترة المحددة"]], [W], header=False, font_size=9, zebra=True),
                      Spacer(1, 4 * mm)]

    # ── 5. Assessment ───────────────────────────────────────────────────────
    if sections.get("assessment"):
        story += [_section_heading(f"{_next_num()}: نتيجة التقييم ومستوى الطالب", W), Spacer(1, 2 * mm)]
        assess = data.get("assessment")
        if assess:
            meta_rows = [
                ("تاريخ التقييم", assess.get("date")),
                ("القائم بالتقييم", assess.get("assessor")),
                ("التوجيه المبدئي (المسار)", assess.get("track")),
                ("مستوى البداية الموصى به", assess.get("start_level")),
            ]
            story += [_kv_table(meta_rows, W), Spacer(1, 2 * mm)]

            criteria_rows = [["المعيار", "الدرجة (من 5)", "الملاحظات"]]
            for crit in assess.get("criteria", []):
                criteria_rows.append([
                    crit.get("label", ""),
                    crit.get("grade", "—"),
                    crit.get("comment", "") or "—",
                ])
            story += [
                P.rtl_table(criteria_rows, [W * 0.4, W * 0.2, W * 0.4], font_size=9),
                Spacer(1, 5 * mm),
            ]
        else:
            story += [P.rtl_table([["لا يوجد تقييم مسجل لهذا الطالب"]], [W],
                                   header=False, font_size=9, zebra=True), Spacer(1, 4 * mm)]

    # ── 6. Certificates ─────────────────────────────────────────────────────
    if sections.get("certificates"):
        story += [_section_heading(f"{_next_num()}: الشهادات والمستويات المُتمّة", W), Spacer(1, 2 * mm)]
        certs = data.get("certificates", [])
        if certs:
            cert_rows = [["رقم الشهادة", "تاريخ الإصدار", "البرنامج", "المستوى", "التقدير", "المدرب المشرف"]]
            for c in certs:
                cert_rows.append([
                    c.get("serial", ""),
                    str(c.get("issue_date", "")),
                    c.get("program", ""),
                    c.get("level", ""),
                    c.get("grade", ""),
                    c.get("instructor", "") or "—",
                ])
            story += [
                P.rtl_table(cert_rows, [W * 0.2, W * 0.17, W * 0.2, W * 0.17, W * 0.17, W * 0.09],
                            font_size=8.5),
                Spacer(1, 5 * mm),
            ]
        else:
            story += [P.rtl_table([["لا توجد شهادات مسجلة"]], [W], header=False, font_size=9, zebra=True),
                      Spacer(1, 4 * mm)]

    # ── 7. Custom Notes & Recommendations ───────────────────────────────────
    notes_val = (custom_notes or data.get("custom_notes", "")).strip()
    if notes_val and sections.get("notes", True):
        story += [_section_heading(f"{_next_num()}: ملاحظات وتوصيات إدارة الأكاديمية", W), Spacer(1, 2 * mm)]
        note_rows = [[notes_val]]
        note_tbl = P.rtl_table(note_rows, [W], header=False, font_size=9.5, zebra=False, align="RIGHT")
        note_tbl.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, -1), P.REG, 9.5),
            ("TEXTCOLOR", (0, 0), (-1, -1), P.NAVY),
            ("BACKGROUND", (0, 0), (-1, -1), P.ZEBRA),
            ("BOX", (0, 0), (-1, -1), 0.6, P.LINE),
            ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ]))
        story += [note_tbl, Spacer(1, 5 * mm)]

    # ── Signature ────────────────────────────────────────────────────────────
    story.append(P.SignatureLines(W, ["إعداد الإدارة / المحاسب", "اعتماد مدير الأكاديمية"]))

    P.build_doc(
        path,
        f"تقرير الطالب — {name_ar}",
        f"تقرير الطالب: {name_ar}  |  {date.today()}",
        story,
        user=user,
    )

    # Free memory immediately to avoid RAM leaks
    story.clear()
    del story
    gc.collect()

    return path
