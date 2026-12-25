# Plan: Analyze Instructor Screenshots & Align `ui/instructors_page.py` in `copy3`

**Source Images:**
- `agents/instructor page.png` (`/instructors` main table & filters)
- `agents/special one.png` (`_edit_instructor_dialog` — "تعديل نظام صرف وبيانات المدرب")

---

## 1. Visual Analysis of the Two Screenshots vs `copy3`

### A. `instructor page.png` (`/instructors`)
- **Header:** `المدرّبون` with formula subtitle `الراتب المحسوب = أجر الحصص المنفذة + المكافآت − الخصومات − المدفوع` and top action buttons (`طباعة إيصال / كشف مخصص`, `تصدير كشوف الجميع PDF`, `+ مدرب جديد`).
- **Filters:** Search box (`ابحث باسم المدرب`), `المجموعة` (`كل المجموعات`), `الفترة` (`الشهر الحالي حتى اليوم`), and date range label (`من 2026-12-01 إلى 2026-12-25`).
- **Table & Summary:** Columns `#`, `المدرب`, `نظام الصرف`, `السعر الأساسي`, `المجموعات وأسعارها`, `الحصص`, `الساعات`, `أجر الحصص`, `مكافآت`, `خصومات`, `المدفوع`, `الصافي المستحق`, row actions, and footer totals bar.
- **Status in `copy3`:** Already implemented in `ui/instructors_page.py` (plus the `delete` row button).

### B. `special one.png` (`_edit_instructor_dialog`)
Three stacked sections inside the dialog (`ID #1` badge):
1. **البيانات الأساسية للمدرب:** `اسم المدرب *`, `الموبايل`, `حالة المدرب` (`نشط` / `موقوف / غير نشط`).
2. **نظام وسعر الصرف الأساسي:** `سعر الساعة الأساسي *`, `تاريخ سريان السعر`, note on effective date, and default `نظام صرف المستحقات الافتراضي` (`شهري` / `كل 4 حصص`).
3. **أنظمة صرف المجموعات المسندة للمدرب:** `تعميم الأساسي على كل المجموعات` button, helper note, and per-group cards showing group label, `الحصص المنفذة`, `سعر ساعة المجموعة`, and per-group cycle toggle (`شهري` / `كل 4 حصص`).

---

## 2. Gaps & Bugs Found in `copy3`

1. **Duplicated schedule in per-group card header (visible in `special one.png`):**
   - `special one.png` shows `1 — بايثون أونلاين | مبتدئ | السبت 5-7 — السبت 5-7`.
   - Cause: `svc.groups.label(g)` already appends `g.schedule`, and `ui/instructors_page.py:365` appends `— {g['schedule']}` a second time.
2. **Inactive (soft-deleted) groups not filtered in `groups_for_instructor()`:**
   - `services/instructors.py` `groups_for_instructor()` should skip groups with `status == "inactive"`.
3. **Monthly salary fields (`hours_per_lesson`, `lessons_per_month`) missing from `_edit_instructor_dialog`:**
   - `copy3` now supports `Group.hours_per_lesson` and `Group.lessons_per_month` for monthly salary calculation (`rate × hours_per_lesson × lessons_per_month`), but `_edit_instructor_dialog` in `ui/instructors_page.py` only edits `rate` and `pay_cycle`.
   - Adding `ساعات الحصة` and `عدد الحصص في الشهر` (visible when group `pay_cycle == "monthly"`) lets the owner configure everything in one place without leaving `/instructors`.
4. **Long input suffix crowds `سعر ساعة المجموعة`:**
   - In `special one.png`, `"ج.م / س (فارغ = أساسي)"` takes most of the input width. Shortening the suffix to `"ج.م/س"` keeps the field clean.

---

## 3. Implementation Plan

1. **`services/instructors.py`:**
   - In `groups_for_instructor(instructor_id)`: skip groups where `getattr(g, "status", "active") == "inactive"`, and include `hours_per_lesson` and `lessons_per_month` in each returned dict.
   - In `update_payment_system(..., group_settings=...)`: accept optional `"hours_per_lesson"` and `"lessons_per_month"` per group and validate non-negative values before updating `Sheet.GROUPS`.
2. **`ui/instructors_page.py`:**
   - In `_edit_instructor_dialog`:
     - Fix the duplicated schedule by displaying `g["label"]` directly (since `GroupService.label` already includes `schedule`).
     - Shorten the `سعر ساعة المجموعة` suffix to `"ج.م/س"`.
     - Add per-group `ساعات الحصة` (`hours_per_lesson`) and `عدد الحصص في الشهر` (`lessons_per_month`) number inputs, bound to `g_cycle.value == "monthly"`, and pass them in `g_cfg` to `update_payment_system()`.
   - In `refresh()` / filter dropdown (`grp_opts`): filter out `status == "inactive"` groups.
3. **Tests (`tests/test_fixes.py`):**
   - Add a test verifying `update_payment_system(..., group_settings={gid: {"rate": ..., "pay_cycle": "monthly", "hours_per_lesson": ..., "lessons_per_month": ...}})` persists all fields and `groups_for_instructor()` excludes `inactive` groups.
   - Run `python -m py_compile services/instructors.py ui/instructors_page.py tests/test_fixes.py` and `pytest -q tests/test_fixes.py`.
