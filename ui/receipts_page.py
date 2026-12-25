"""Cash receipts: issue, list, export PDF, cancel (build-plan step 3)."""
from __future__ import annotations

import asyncio
import hashlib
import re
import shutil
from pathlib import Path
from typing import Any, Optional

from nicegui import events, ui

import config
from core.context import AppContext
from export import service as ex
from services.common import ServiceError, month_label, money, today
from ui import components as C
from ui.components import (DateField, STATUS_AR, STATUS_COLOR, card, col, data_table, guarded, ok, set_rows)

ITEM_AR = {"monthly": "اشتراك شهري", "contest": "تسجيل مسابقة", "other": "أخرى"}

# Payment methods that require a screenshot
_SCREENSHOT_METHODS = {"instapay", "vodafone_cash"}


def body(ctx: AppContext) -> None:
    svc = ctx.svc
    state: dict[str, Any] = {"student": ctx.nav.pop("student_id", None), "enr": None,
                              "screenshot_path": None}
    flt: dict[str, Any] = {"q": "", "method": "", "settlement": "", "status": ""}

    # ------------------------------------------------------------------ helpers
    def student_options() -> dict[int, str]:
        return {s.student_id: f"{s.name_ar} — {s.student_id}"
                for s in sorted(svc.ledger().students.values(), key=lambda s: s.name_ar)}

    def enrollment_options(sid: Optional[int]) -> dict[int, str]:
        if not sid:
            return {}
        led = svc.ledger()
        out = {}
        for e in led.student_enrollments(sid):
            if e.status not in ("active", "paused"):
                continue
            sm = led.summary(e.enrollment_id)
            label = f"{sm.group.cost_center if sm.group else 'مجموعة ' + str(e.group_id)} — متبقي {money(sm.remaining_fees)}"
            out[e.enrollment_id] = label
        return out

    def suggest() -> None:
        """Pre-fill amount / description / cost-center from the enrollment's next unpaid fee."""
        eid = enr.value
        if not eid:
            return
        sm = svc.ledger().summary(int(eid))
        if sm.group:
            cost.set_value(sm.group.cost_center)
        wanted = item.value
        line = next((l for l in sm.lines if l.remaining > 0.005 and (l.item == wanted or wanted == "other")), None)
        if line:
            amount.set_value(line.remaining)
            desc.set_value(f"{ITEM_AR.get(line.item, line.item)} — {month_label(line.month)}")
        elif wanted == "other":
            desc.set_value("")

    def on_student(e=None) -> None:
        opts = enrollment_options(student.value)
        enr.set_options(opts, value=next(iter(opts), None))
        suggest()

    def on_method_change(e) -> None:
        is_visa = e.value == "visa"
        is_screenshot = e.value in _SCREENSHOT_METHODS
        visa_box.set_visibility(is_visa)
        screenshot_box.set_visibility(is_screenshot)

    # ----------------------------------------------------------------- layout
    with ui.row().classes("w-full items-center justify-between"):
        C.section_title("الإيصالات", "إيصال استلام نقدية / مدفوعات إلكترونية وفيزا")
        ui.button("متابعة تحصيل الفيزا والبنك", icon="credit_score",
                  on_click=lambda: ui.navigate.to("/settlements")).props("outline no-caps")

    with ui.row().classes("w-full gap-4 items-start no-wrap").style("flex-wrap:wrap"):
        # --- form
        with card("إيصال استلام نقدية", style="width:430px;max-width:100%;flex:none"):
            serial_label = ui.label("").classes("text-sm muted")
            student = ui.select(student_options(), label="الطالب *", value=state["student"], with_input=True,
                                on_change=on_student).props("outlined dense use-input").classes("w-full")
            enr = ui.select({}, label="الاشتراك *", on_change=lambda e: suggest()).props("outlined dense").classes("w-full")
            item = ui.select(ITEM_AR, label="بند الدفع", value="monthly", on_change=lambda e: suggest()) \
                .props("outlined dense").classes("w-full")
            amount = C.num_input("المبلغ *", None, "100%", "ج.م", min_=0)
            ui.label("طريقة الدفع").classes("muted text-sm")
            method = ui.toggle(
                config.PAYMENT_METHODS_AR, value="cash",
                on_change=on_method_change,
            ).props("no-caps unelevated toggle-color=primary")

            # Visa box — shown only for visa
            with ui.column().classes("w-full gap-1 p-2 rounded-lg").style("background:#FFF7ED;border:1px solid #FED7AA") as visa_box:
                ui.label("يظل إجمالي الإيصال مسجلًا على الطالب. أدخل المبلغ المستلم فعليًا عند متابعة التسوية البنكية.") \
                    .classes("text-xs text-warning")
                bank_ref = ui.input("رقم مرجع الفيزا / Auth Code (اختياري)").props("outlined dense").classes("w-full")
            visa_box.set_visibility(False)

            # Screenshot box — shown for instapay & vodafone_cash
            with ui.column().classes("w-full gap-2 p-3 rounded-lg").style("background:#F0FDF4;border:1px solid #86EFAC") as screenshot_box:
                ui.label("📎 أرفق صورة إيصال الدفع الإلكتروني").classes("text-sm font-bold text-positive")
                screenshot_preview = ui.image("").classes("w-full rounded-lg").style("max-height:180px;object-fit:contain;display:none")
                upload_lock = asyncio.Lock()

                async def handle_upload(e: events.UploadEventArguments) -> None:
                    """Save the uploaded screenshot to disk and update state."""
                    config.PAYMENT_SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
                    # Validate content type (server-side; client accept=image/* is spoofable).
                    # e.file exposes the MIME type as .type (real UploadFile) or .content_type
                    # (nicegui testing SmallFileUpload); be tolerant of both.
                    content_type = (
                        getattr(e.file, "type", None)
                        or getattr(e.file, "content_type", None)
                        or getattr(e.file, "mimetype", None)
                        or ""
                    )
                    content_type = (content_type or "").lower()
                    if content_type not in ("image/jpeg", "image/png", "image/jpg"):
                        ui.notify("يُسمح فقط برفع صور من نوع JPG أو PNG.", type="warning", position="top")
                        return
                    async with upload_lock:
                        image_bytes = await e.file.read()
                        # Validate magic bytes (real file content, not just extension / MIME header)
                        is_jpeg = image_bytes[:3] == b"\xff\xd8\xff"
                        is_png = image_bytes[:8] == b"\x89PNG\r\n\x1a\n"
                        if not (is_jpeg or is_png):
                            ui.notify("ملف الصورة غير صالح (ليست صورة JPG أو PNG حقيقية).", type="warning", position="top")
                            return
                        # Enforce .jpg/.png extension only
                        suffix = Path(e.file.name).suffix.lower()
                        if suffix not in (".jpg", ".jpeg", ".png"):
                            ui.notify("يُسمح فقط بملزمات ذات امتدادات .jpg أو .png.", type="warning", position="top")
                            return
                        if suffix == ".jpeg":
                            suffix = ".jpg"
                        digest = hashlib.sha256(image_bytes).hexdigest()
                        dest = config.PAYMENT_SCREENSHOTS_DIR / f"pay_{digest}{suffix}"
                        if not dest.exists():
                            dest.write_bytes(image_bytes)
                    state["screenshot_path"] = str(dest)
                    # Show preview via /data static route (serves PAYMENT_SCREENSHOTS_DIR only)
                    screenshot_preview.set_source(f"/data/{dest.name}")
                    screenshot_preview.style("display:block")
                    ok("تم رفع صورة الإيصال ✓")

                uploader = ui.upload(
                    label="اختر صورة أو اسحبها هنا",
                    on_upload=handle_upload,
                    on_rejected=lambda: ui.notify("تعذر رفع الصورة. تأكد أن حجمها أقل من 5 ميجابايت.", type="warning"),
                    auto_upload=True,
                    max_file_size=5_000_000,
                ).props("accept=image/* flat bordered").classes("w-full")

                def clear_screenshot() -> None:
                    state["screenshot_path"] = None
                    screenshot_preview.set_source("")
                    screenshot_preview.style("display:none")
                    uploader.reset()

                ui.button("إزالة الصورة", icon="delete", on_click=clear_screenshot) \
                    .props("flat no-caps dense color=negative").classes("self-end")

            screenshot_box.set_visibility(False)

            cost = ui.select(svc.groups.list_programs(), label="مركز التكلفة", value=None, with_input=True,
                             new_value_mode="add-unique", clearable=True).props("outlined dense").classes("w-full")
            desc = ui.input("البيان").props("outlined dense").classes("w-full")
            received_from = ui.input("استلمنا من السيد/ة (اختياري — اسم ولي الأمر أو الدافع)") \
                .props("outlined dense").classes("w-full")
            rdate = DateField("التاريخ", today(), width="100%")
            ui.button("حفظ الإيصال", icon="save", on_click=lambda: save()).props("unelevated no-caps").classes("w-full")

        # --- list
        with card("آخر الإيصالات", style="flex:1 1 560px;min-width:0"):
            with ui.row().classes("w-full items-center gap-2"):
                C.search_box("بحث بالمسلسل أو اسم الطالب أو البيان", lambda v: (flt.update(q=v), refresh()), "280px")
                methods_flt = {"": "كل طرق الدفع"}
                methods_flt.update(config.PAYMENT_METHODS_AR)
                ui.select(methods_flt, value="", label="طريقة الدفع",
                          on_change=lambda e: (flt.update(method=e.value or ""), refresh())) \
                    .props("outlined dense").style("width:155px")
                settle_flt = {"": "كل التحصيل", "pending": "معلّق (قيد التحصيل)", "settled": "في الحساب"}
                ui.select(settle_flt, value="", label="حالة التحصيل",
                          on_change=lambda e: (flt.update(settlement=e.value or ""), refresh())) \
                    .props("outlined dense").style("width:165px")
            table = data_table([col("serial", "المسلسل", sortable=True), col("date", "التاريخ", sortable=True),
                                col("student", "الطالب"), col("amount_label", "المبلغ"), col("method", "الطريقة"),
                                col("settlement_label", "التحصيل"), col("description", "البيان"),
                                col("has_screenshot", "إيصال صورة"), col("status_label", "الحالة"), col("actions", "")],
                               [], "serial", page_size=12, no_data="لا توجد إيصالات")
            C.badge_cell(table, "status_label", "color", "status_label")
            C.badge_cell(table, "settlement_label", "settlement_color", "settlement_label")
            C.action_buttons(table, [("pdf", "picture_as_pdf", "تصدير PDF", "primary"),
                                     ("screenshot", "image", "عرض صورة الدفع", "teal", "props.row.has_screenshot_bool"),
                                     ("cancel", "block", "إلغاء الإيصال", "negative", "props.row.can_cancel")])

            @guarded
            def pdf(e) -> None:
                C.pdf_dialog(ex.export_receipt(ctx, e.args["serial"], reprint=True), "تم تصدير الإيصال")
            table.on("pdf", pdf)

            @guarded
            def view_screenshot(e) -> None:
                rows = svc.receipts.rows(student_id=None)
                row = next((r for r in rows if r["serial"] == e.args["serial"]), None)
                if not row or not row.get("payment_screenshot"):
                    ui.notify("لا توجد صورة مرفقة لهذا الإيصال", type="warning")
                    return
                img_path = Path(row["payment_screenshot"])
                if not img_path.exists():
                    ui.notify("ملف الصورة غير موجود", type="warning")
                    return
                with ui.dialog() as img_dialog, ui.card().classes("p-4 items-center gap-3"):
                    ui.label(f"صورة إيصال الدفع — رقم {e.args['serial']}").classes("font-bold")
                    # /data static route now serves PAYMENT_SCREENSHOTS_DIR only → use filename
                    ui.image(f"/data/{img_path.name}").classes("rounded-lg").style("max-width:600px;max-height:500px")
                    ui.button("إغلاق", on_click=img_dialog.close).props("flat no-caps")
                img_dialog.open()

            table.on("screenshot", view_screenshot)
            table.on("cancel", lambda e: C.reason_dialog(
                f"إلغاء الإيصال رقم {e.args['serial']}",
                lambda reason, s=e.args["serial"]: (svc.receipts.reverse(s, reason), ok("تم إلغاء الإيصال"), refresh())))

    # ------------------------------------------------------------------ actions
    def refresh() -> None:
        rows = svc.receipts.rows(flt["q"], method=flt["method"], status=flt["status"], settlement_status=flt["settlement"])
        for r in rows:
            r["amount_label"] = money(r["amount"])
            r["status_label"] = STATUS_AR.get(r["status"], r["status"])
            r["color"] = STATUS_COLOR.get(r["status"], "grey")
            st = r.get("settlement_status", "settled")
            r["settlement_label"] = "معلّق" if st == "pending" else "في الحساب"
            r["settlement_color"] = "warning" if st == "pending" else "positive"
            r["can_cancel"] = r["status"] == "active"
            has = bool(r.get("payment_screenshot"))
            r["has_screenshot_bool"] = has
            r["has_screenshot"] = "✅ مرفقة" if has else "—"
        set_rows(table, rows)
        serial_label.set_text(f"رقم الإيصال القادم: {svc.receipts.next_serial()}")

    @guarded
    def save() -> None:
        if not student.value:
            raise ServiceError("اختر الطالب.")
        # Validate screenshot for instapay/vodafone_cash
        if method.value in _SCREENSHOT_METHODS and not state.get("screenshot_path"):
            ui.notify("يرجى إرفاق صورة إيصال الدفع لطريقة الدفع المختارة", type="warning", position="top")
            return
        screenshot_path = state.get("screenshot_path")
        serial = svc.receipts.next_serial()
        if screenshot_path:
            source = Path(screenshot_path)
            student_record = svc.ledger().students.get(int(student.value))
            student_name = re.sub(r"\s+", "_", student_record.name_ar if student_record else "student")
            student_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", student_name).strip(" ._")[:80]
            filename = f"{student_name or 'student'}_payment_{serial}{source.suffix.lower()}"
            destination = source.with_name(filename)
            if source != destination and source.exists():
                source.replace(destination)
            screenshot_path = str(destination)
            state["screenshot_path"] = screenshot_path
        rec = svc.receipts.create(
            student_id=int(student.value), amount=float(amount.value or 0),
            method=method.value, enrollment_id=int(enr.value) if enr.value else None,
            cost_center=cost.value, description=desc.value, on_date=rdate.get(),
            bank_ref=(bank_ref.value or "").strip() or None,
            payment_screenshot=screenshot_path,
            received_from=(received_from.value or "").strip() or None,
        )
        refresh()
        amount.set_value(None)
        desc.set_value("")
        received_from.set_value("")
        bank_ref.set_value("")
        clear_screenshot()
        state["screenshot_path"] = None
        _success_dialog(ctx, rec)
        suggest()

    on_student()
    refresh()


def _success_dialog(ctx: AppContext, rec) -> None:
    with ui.dialog() as d, ui.card().classes("p-6 gap-3 items-center").style("min-width:380px"):
        ui.icon("check_circle", size="56px").classes("text-positive")
        ui.label(f"تم حفظ الإيصال رقم {rec.serial}").classes("text-lg font-bold")
        ui.label(f"{money(rec.amount)} ج.م").classes("muted")

        @guarded
        def export(open_it: bool) -> None:
            path = ex.export_receipt(ctx, rec.serial)
            if open_it:
                ex.print_path(path)
            else:
                C.pdf_dialog(path, "تم تصدير الإيصال")
        with ui.row().classes("gap-2 justify-center"):
            ui.button("تصدير PDF", icon="picture_as_pdf", on_click=lambda: export(False)).props("unelevated no-caps")
            ui.button("طباعة", icon="print", on_click=lambda: export(True)).props("outline no-caps")
            ui.button("إغلاق", on_click=d.close).props("flat no-caps")
    d.open()
