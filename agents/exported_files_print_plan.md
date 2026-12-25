# Plan: Fix Exported Files & PDF Printing Issues

**Target:** `copy3` (`export/service.py`, `export/pdf_common.py`, `export/pdf_*.py`, `ui/components.py`, `main.py`)  
**Reported Symptoms:**
1. Clicking **طباعة** (Print) inside the app does not print receipts, reports, or exported files.
2. Opening an exported PDF directly in the PC's PDF reader and printing to a physical A4 printer also fails (while other A4 PDFs print normally on the same printer).

---

## Root Causes Identified

### A. In-App Print Action (`export/service.py` -> `print_path`)
- `print_path()` currently calls `os.startfile(str(target), "print")` on Windows.
- On Windows 10/11, the default PDF handler (`MSEdgePDF` / Microsoft Edge) **does not register** `HKCR\MSEdgePDF\shell\print\command`.
- `os.startfile(..., "print")` raises `WinError 1155` (no application associated with the `print` verb), which is **silently swallowed** (`except Exception: pass`), falling back to `open_path(target)` (only opens the file without printing).
- `.xlsx` exports also fail the same way if no desktop Excel `print` verb is registered.

### B. Exported PDFs Failing to Print from the PC PDF Reader
1. **Stale A5 files in `data/exports/receipts/`:**
   - Existing `data/exports/receipts/receipt_220.pdf` has `MediaBox [0 0 419.5276 595.2756]` (**A5**, 148×210 mm), even though `export/pdf_receipt.py` was later updated to A4. Printers configured for A4-only trays can reject or stall A5 jobs.
2. **ReportLab PDF internals that commonly fail on Windows GDI/PCL printer drivers:**
   - **Subsetted `CIDFontType2` (`Identity-H`)** for `Cairo-Regular.ttf` / `Cairo-Bold.ttf` (`AAAAAA+Cairo-Regular`): some Windows printer drivers fail to spool or render ReportLab's subsetted TrueType CID fonts.
   - **Image `mask="auto"` on an RGB PNG:** `assets/logo.png` is `PNG RGB (640, 640)` (no alpha channel), yet `pdf_common.py` and `pdf_receipt.py` pass `mask="auto"`.
   - **Alpha transparency (`ExtGState /CA`)** on receipt watermarks (`colors.Color(..., alpha=0.28)` / `alpha=0.16` in `pdf_receipt.py`), which older PCL/PostScript drivers often fail to flatten.
   - **Arabic / non-ASCII filenames & UTF-16BE `/Title` metadata** (e.g., `student_report_1_عمر_أحمد_سمير_...pdf`, `certificate_1_Roborics_مبتدئ.pdf`), which can break spooler/CLI print commands.

---

## Implementation Plan

### Step 1 — Isolate the exact printer-driver failure (Quick Diagnostic)
Before changing all builders, generate 3 minimal test A4 PDFs and test them on the target PC printer:
1. A4 PDF with `Helvetica` only (no Cairo font, no logo).
2. A4 PDF with `Cairo-Regular.ttf` / `Cairo-Bold.ttf` (no logo, no `mask="auto"`, no alpha).
3. A4 PDF rendered to high-DPI (300 DPI) RGB image / flattened PDF (via `pypdfium2` or `pdf2image`/Pillow).
- **Goal:** Confirm whether the printer driver is choking on ReportLab's `CIDFontType2` subsetting, `mask="auto"`, or transparency.

### Step 2 — Clean & Harden ReportLab PDF Generation (`export/pdf_common.py`, `export/pdf_*.py`)
1. **Remove `mask="auto"`** when drawing `assets/logo.png` (since it is `RGB`, not `RGBA`) or convert any image with alpha cleanly onto a white background before embedding.
2. **Replace transparent watermarks** (`alpha=0.16` / `0.28` in `export/pdf_receipt.py`) with opaque light-tinted colors (e.g. `#FCA5A5` / `#D1D5DB`) drawn **behind** the foreground content so no `/CA` transparency `ExtGState` is emitted.
3. **Verify A4 `MediaBox` everywhere** and ensure `export_receipt(..., reprint=...)` overwrites any stale A5 files in `data/exports/receipts/` (or add a one-time cleanup/regeneration check).
4. **Optional Printer-Safe Flattening Fallback (if Step 1 shows CIDFontType2 fails on the printer):**
   - Add a `flatten_pdf_for_print(pdf_path)` helper (using `pypdfium2` + `Pillow` -> single-page/multi-page 300 DPI A4 PDF) so that any ReportLab PDF can be printed reliably on *any* Windows printer driver regardless of font/CID support.

### Step 3 — Fix In-App Printing (`export/service.py`, `main.py`, `ui/components.py`)
1. **Expose exported PDFs safely for in-app viewing/printing** (or trigger native Windows printing without relying on `shell\print`):
   - **Option 1 (Browser / App-mode print dialog):** Serve `EXPORT_DIR` (authenticated-only route in `main.py` checking session, never public) or open an inline PDF preview dialog with `window.print()` so Edge/Chrome's built-in print dialog opens directly for the user.
   - **Option 2 (Direct Windows GDI print / `win32print`):** Render pages via `pypdfium2` -> `PIL.ImageWin.Dib` directly to the Windows default printer, or fall back to opening the PDF in Edge/browser print preview.
   - **Never silently swallow print errors:** If printing cannot start, show an explicit Arabic notification (`ui.notify(..., type="warning")`) instead of silently falling back to `open_path()`.

### Step 4 — Handle Excel (`.xlsx`) Exports Clearly
- In `ui/components.py` (`pdf_dialog` when given an `.xlsx` file such as in `reports_page.py` / `users_page.py`), either hide/disable the **طباعة** button for non-PDF files (keeping **فتح** and **فتح المجلد**) or open the file in Excel/LibreOffice rather than calling `os.startfile(..., "print")` on `.xlsx`.

### Step 5 — Verification & Tests
1. Add unit tests in `tests/test_pdf.py` / `tests/test_fixes.py` verifying:
   - All generated PDFs (`receipt`, `report`, `student_report`, `instructor`, `payslip`, `certificate`) have A4 `MediaBox` (`595.28 x 841.89` or landscape `841.89 x 595.28`).
   - No `ExtGState /CA` transparency in receipt PDFs.
   - `print_path()` does not silently swallow errors and handles `.xlsx` vs `.pdf` cleanly.
2. Run `pytest -q` to verify all tests pass, then test printing a receipt, a report, and a student report on the physical A4 printer.
