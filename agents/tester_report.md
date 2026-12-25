# Fantasia CRP — Tester Agent Report

**App:** Fantasia CRP (fantasia_crp_v02/copy3)  
**Status:** All confirmed bugs fixed + 2 architectural security fixes + new receipt "استلمنا من" field implemented.  
**Syntax verification:** `py_compile` passed on every modified file.  
**Test results (full suite `tests/`):** 112 passed, 2 failed (pre-existing, unrelated to these changes), 1 error (pre-existing). `tests/test_fixes.py`: 13 passed.

---

## What was fixed (implementation already applied)

### 1. Student cannot be removed from a group (Critical UX) — FIXED
- `services/students.py`: added `StudentService.remove_from_group(student_id, group_id)` — finds the active/paused enrollment for that student+group and sets status to `cancelled`; raises `ServiceError` if not enrolled.
- `ui/students_page.py`: `load()` now attaches `group_id` to each student row; added a "remove_group" action button (negative, `remove_circle_outline`) shown only when `props.row.group_id !== null`; handler wrapped in `C.confirm_dialog(danger=True)`.
- `delete_lead` and `delete_certificate` handlers now also wrapped in confirmation dialogs (were missing).

### 2. Instructor cannot be deleted (Feature gap) — FIXED
- `services/instructors.py`: added `InstructorService.delete(instructor_id)` — guards against active groups assigned to the instructor and held sessions, then soft-deletes via `status='inactive'` (no hard deletes, per codebase policy).
- `ui/instructors_page.py`: added "delete" action button (negative, `delete`) to instructor table + `delete_instructor` handler wrapped in `confirm_dialog(danger=True)`.
- **Bug fix:** original `delete()` used `g.status == 'active'` but `Group` has no `status` field (AttributeError). Fixed to check enrollments: active groups = those with instructor_id where enrollment status is `active`/`paused`.

### 3. Certificate PDF background missing / blank — FIXED
- `config.py`: `CERTIFICATE_BG` now points to `assets/certificate.webp` (the real asset; previously pointed to missing `certificate.jpg`).
- `export/pdf_certificate.py`: background image is drawn when the file exists; previously silently skipped → blank white page.

### 4. Certificate font inconsistency (student name vs course name) — FIXED
- `export/pdf_certificate.py`: program/course line changed from BOLD 12pt regular-text to BOLD 20pt Navy — now matches the student name font (BOLD Cairo, Navy).
- Removed hardcoded Arabic fallback `'البرمجة والروبوتيكس'`; program now uses `data.get('program') or ''`.

### 5. Certificate course name not editable by user — FIXED
- `ui/students_page.py`: certificate dialog `prog_in` changed from `ui.select(with_input=True)` to `ui.input` (free text), so the user can type any course name for the certificate.

### 6. PDF A4 printing — VERIFIED
- `export/pdf_common.py` already uses `pagesize=A4`; receipts = A4 portrait; certificate = A4 landscape. Verified via pypdf page-size checks in tests.

### 7. Security A1 — Whole `data/` dir publicly downloadable — FIXED
- `main.py`: `/data` static route now serves only `PAYMENT_SCREENSHOTS_DIR` (not `DATA_DIR`). `academy.db`, `backups/`, `logs/`, `exports/` are no longer downloadable.

### 8. Security A2 — Receipt screenshot upload unvalidated — FIXED
- `ui/receipts_page.py` `handle_upload`: server-side content-type validation (`image/jpeg`/`image/png` only), magic-byte validation (JPEG `FFD8FF`, PNG `89504E47`), extension enforcement (`.jpg`/`.jpeg`/`.png`, `.jpeg`→`.jpg`).
- `view_screenshot` / preview URLs fixed to use `dest.name` (since `/data` now serves screenshots dir only).

### 9. Security A3 — Cross-user session leakage (per-client sessions) — FIXED
- `core/auth.py`: added `current_session()` / `_client_sessions` / `_default_session` so each NiceGUI client gets its own `Session` in browser/server mode; native mode & unit tests keep the single default session. `AuthService` now accepts a session instance or a callable; `login`/`logout`/`update_user_access` use `self._session()`.
- `core/context.py`: `AppContext.session` is now a property returning the per-client session when a request is active, else the default session. `build_context()` wires repo/audit/auth/svc to `current_session()`.

### 10. Security A4 — No CSRF / same-origin protection — FIXED
- `main.py`: added `_csrf_same_origin_guard` middleware for `POST`/`PUT`/`PATCH`/`DELETE` in browser/server mode (skipped in `--native` desktop mode). Rejects requests whose `Origin`/`Referer` don't match the current host.

### 11. Receipt PDF "استلمنا من السيد/ة" configurable (parent name) — NEW
- `core/schemas.py`: added `received_from: Optional[str] = None` to `Receipt`.
- `services/receipts.py`: `create()` accepts and saves `received_from`; `pdf_data()` exposes it (falls back to student name when not provided).
- `ui/receipts_page.py`: added form input "استلمنا من السيد/ة (اختياري — اسم ولي الأمر أو الدافع)", wired to `create()`, reset after save.
- `export/pdf_receipt.py`: the "استلمنا من السيد/ة" row now prints `d.get("received_from") or d["student_name"]`.

---

## Tester Agent — Test Cases to Execute

### UX (student group removal)
- **U1:** Open `/students` with an enrolled student → the table row shows a "remove from group" (`remove_circle_outline`, negative) button; students not in a group must NOT show it.
- **U2:** Click the remove button → confirmation dialog appears (danger). Confirm → the student's enrollment status becomes `cancelled`; student remains in the students list (unenrolled from that group only).
- **U3:** Remove → open student profile → the group enrollment is no longer active.
- **U4:** Attempt removal when no active enrollment exists → service raises `ServiceError` / friendly Arabic error, no crash.

### UX (instructor delete)
- **U5:** Open `/instructors` → instructor table rows show a "delete" (`delete`, negative) button.
- **U6:** Delete an instructor with no active groups/sessions → confirmation dialog → instructor `status` becomes `inactive` (row still visible, not hard-deleted).
- **U7:** Attempt to delete an instructor who has active groups or held sessions → guard blocks deletion with an Arabic error.
- **U8:** Delete action requires confirmation dialog (no silent delete).

### UX (confirmation dialogs)
- **U9:** `delete_lead` on a student shows `confirm_dialog` before deleting.
- **U10:** `delete_certificate` shows `confirm_dialog` before deleting.

### UX / Certificate (font + course name + A4)
- **U11:** Open certificate dialog → course/program is a free-text input (not a locked select). Type a custom course name → generate certificate → the course name on the PDF matches exactly what was typed.
- **U12:** On the generated certificate, student name and course name use the **same font/weight/color** (BOLD Cairo, Navy). No mixed regular/bold or different colors.
- **U13:** Certificate PDF prints on **A4 landscape**; background image (`certificate.webp`) with border/logo/medal renders (not a blank white page).
- **U14:** Revert to default: when no course name is typed, PDF still renders without crashing (uses `''` fallback, not hardcoded Arabic).

### PDF / Finance printing
- **E1:** Receipt PDF prints on **A4 portrait** (not cut off, no overflow).
- **E2:** Instructor statement/payslip PDF prints on A4.
- **E3:** Instructor payment calculation correct (gross/net/paid).
- **E4:** Payment reversal works: reversed receipt keeps its row, status = `reversed`, no hard delete; audit log records the reversal.
- **E5:** Receipt "استلمنا من السيد/ة": fill the new form field with a parent name → save → export PDF → the PDF "استلمنا من السيد/:" line shows that parent name (not the student name). Leave it blank → falls back to student name.

### Security
- **S1:** `GET /data/academy.db` → 404 / blocked (DB not downloadable).
- **S2:** Files under `data/backups/`, `data/logs/`, `data/exports/` not downloadable via `/data`.
- **S3:** Only files under `data/payment_screenshots/` are served at `/data/…`.
- **S4:** Uploading a non-image (`.exe`, `.php`, `.pdf`) to the receipt screenshot uploader is rejected server-side with an Arabic warning.
- **S5:** Uploaded files get safe SHA256-hashed names; no path traversal possible.
- **S6:** Password minimum length = 8 chars enforced (signup/change/reset).
- **S7:** Login lockout after 5 failed attempts within 60s (Arabic message).
- **S8:** No default passwords on first-run setup.
- **S9:** Audit log records user changes (create/update/delete/reverse/password change).
- **S10:** Password hash is masked in audit trail.
- **S11 (A3 - per-client sessions):** In browser/server mode, open two separate clients/browsers; log in as different users on each; Client A's actions must not appear under Client B's session (no cross-user leakage). Native single-user mode unaffected.
- **S12 (A4 - CSRF):** A state-changing POST from a different origin (e.g. a malicious site's form POST to the app) is rejected with 403; same-origin NiceGUI websocket UI mutations continue to work.

### Finance smoke
- **F1:** Create a receipt → serial increments correctly; PDF export creates `receipts/receipt_NNN.pdf`.
- **F2:** Visa receipt → `settlement_status=pending`; settle it → `bank_received_amount` recorded; summary reflects settled amount + fee.
- **F3:** Instructor paid via milestone → payment recorded; `net_due` reduced.

---

## Notes for the tester
- The app is a single-user desktop app by design (`--native`). Per-client sessions (A3) and CSRF (A4) matter when run in `--browser` / `--server` mode.
- All "danger" destructive actions now require a confirmation dialog; if a tester finds a destructive button without one, that's a regression.
- Receipt screenshots are stored under `data/payment_screenshots/` and served at `/data/<filename>` only.
- The 2 pre-existing UI failures (`test_receipt_upload_is_saved_and_attached`, `test_reports_filters_and_export`) are unrelated to these changes and were present before implementation began.
