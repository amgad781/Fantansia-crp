# Fantasia Academy CRP (Enterprise Resource Planning)

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Framework: NiceGUI](https://img.shields.io/badge/UI-NiceGUI%203.0+-orange.svg)](https://nicegui.io/)
[![Database: SQLite WAL](https://img.shields.io/badge/Database-SQLite%20(WAL)-blue.svg)](https://www.sqlite.org/)
[![Tested with Pytest](https://img.shields.io/badge/tests-pytest-green.svg)](https://pytest.org/)

[العربية (دليل الاستخدام العربي)](README_AR.md) | **English**

A production-grade, offline-first desktop **Customer & Resource Planning (CRP / ERP)** system built specifically for **Fantasia Academy** (an Egyptian educational academy specializing in Robotics, Coding, AI, and Electronics for youth). 

Engineered with an **Arabic-first (RTL)** user interface powered by Cairo typography, matching the official brand identity (`#F05500` Vibrant Orange & `#0A194E` Deep Navy), while maintaining full bilingual data support (Arabic & English), strict accounting principles, and local database resilience.

---

## 🌟 Key Highlights & Domain Workflows

Unlike generic CRUD tutorial projects, Fantasia CRP is built around rigorous, real-world educational academy operations:

- **Bilingual Student Registry & Smart Placement:**
  - Bilingual records with Arabic names (`name_ar`) and English names (`name_en`).
  - Real-time automatic Arabic-to-English transliteration for graduation certificates and ID cards.
  - 6-question interactive placement assessment evaluating technical competence, abstract thinking, and communication to recommend optimal track, level, and group.
  - Automatic sibling detection by parent phone number with automated sibling and scholarship discount suggestions.
  - Built-in Leads & Waiting List CRM (`New` → `Contacted` → `Waitlist` → `Enrolled`).
- **Accounting & FIFO Payment Allocation:**
  - Automated serial receipt numbering continuing from existing paper receipt pads.
  - **FIFO (First-In, First-Out)** receipt allocation automatically covering the oldest unpaid monthly fees.
  - 4-lesson pay cycle synchronization: each fully paid month automatically credits 4 purchased lessons.
  - **No-Deletion Financial Policy**: Records are never destroyed; cancellations create transparent reversal entries (`status = "reversed"`) with required audit notes.
  - Automatic Arabic currency-in-words formatting (*Tafqeet*) on printable A5 PDF receipts.
- **Electronic Payment & Visa Reconciliation Pipeline:**
  - Distinct workflow for digital payments (Visa POS, InstaPay, Vodafone Cash).
  - Transactions start in `pending` status until confirmed as cleared in the academy bank account with bank transaction reference and settlement timestamp.
- **Session Attendance & Instant QR Check-In:**
  - Attendance grid with real-time status tracking (`Present`, `Late`, `Absent`, `Excused`).
  - Printable student membership cards with scannable QR codes (`FANTASIA-SID:<id>`).
  - Instant barcode/QR/ID check-in on `/attendance` for quick front-desk verification.
  - Automatic absence threshold warnings (flagging students missing >1 session per diploma).
- **Per-Group Instructor Compensation with Historical Rate Freezing:**
  - Instructors can have custom hourly rates configured per group (overriding default instructor rates).
  - Upon session completion, the applied hourly rate is frozen in the session record, preventing future rate adjustments from altering historical payroll.
  - Full tracking of discretionary bonuses and deductions with explanatory audit notes.
  - Custom PDF statement and receipt generator supporting filtering by group, month, individual session checklist, or custom service item.
- **Cash Journal & Daily Drawer:**
  - Multi-day and single-day cash drawer tracking: cash revenue, operating expenses, petty cash, and formal cash handover to the owner.
- **Security & Granular Role-Based Access Control (RBAC):**
  - Roles: `Owner`, `Accountant`, `Receptionist`, and `Custom` (admin-selected per-page permissions).
  - Passwords hashed with `bcrypt` (12 rounds) with constant-time dummy verification on nonexistent usernames.
  - Multi-attempt lockout protection (5 failed attempts locks login for 60 seconds).
  - System-wide audit log capturing `before` and `after` JSON state diffs on all write transactions.
  - Single-instance OS guard via Windows Named Mutex (`Local\FantasiaCRP_SingleInstance`) preventing database corruption.

---

## 🏛 Architecture & Engineering Design

```mermaid
graph TD
    subgraph UI Layer
        NiceGUI[NiceGUI RTL Interface]
        PyWebView[PyWebView Native Window]
        Components[Reusable Components & ECharts]
    end

    subgraph Service & Domain Layer
        Services[Services Facade]
        Ledger[Ledger Engine - Dynamic Calculations]
        Export[ReportLab PDF Engine]
    end

    subgraph Core Layer
        ExcelRepo[ExcelRepository - Transaction Coordinator]
        Audit[AuditService - JSON Diffs]
        Auth[AuthService - bcrypt & RBAC]
        Schemas[Pydantic v2 Models - 17 Schemas]
    end

    subgraph Storage Layer
        SQLite[(SQLite WAL: data/academy.db)]
        Backups[(Automated Backups: data/backups/)]
        ExcelExport[Excel Snapshot: data/academy.xlsx]
    end

    PyWebView --> NiceGUI
    NiceGUI --> Services
    Services --> Ledger
    Services --> Export
    Services --> ExcelRepo
    ExcelRepo --> SQLite
    ExcelRepo --> Backups
    ExcelRepo --> ExcelExport
    ExcelRepo --> Audit
    ExcelRepo --> Schemas
```

### Core Architecture Principles:
1. **Single Source of Truth**: Primary database is SQLite in Write-Ahead Logging (`WAL`) mode with `NORMAL` synchronous mode and ACID transaction isolation.
2. **Computed, Never Typed Twice**: Overdue lists, collection matrices, consumed vs. remaining lessons, instructor net pay, and cash balances are dynamically calculated on demand by `Ledger`.
3. **Automated Rolling Backups**: SQLite Online Backup API runs before modifications, automatically pruning backups to retain the newest 150 hourly snapshots and 60 days of daily backups.
4. **Excel Compatibility**: Bidirectional interoperability with Microsoft Excel via `openpyxl` and `pandas`. Full Excel snapshots can be exported in 1 click with native RTL formatting and colored headers.

---

## 💻 Tech Stack

| Layer | Technologies |
|---|---|
| **GUI & Frontend** | [NiceGUI](https://nicegui.io/) (FastAPI + Starlette + Quasar/Vue 3 + Tailwind CSS), [pywebview](https://pywebview.flowrl.com/) |
| **Data Engine** | Python `sqlite3` (WAL mode, foreign keys, ACID), `openpyxl`, `pandas` |
| **Validation** | [Pydantic v2](https://docs.pydantic.dev/) (Strict type coercion, constraints, custom validators) |
| **Security** | [bcrypt](https://pypi.org/project/bcrypt/) (12 rounds), Win32 API Named Mutex (`ctypes`) |
| **PDF Generation** | [ReportLab](https://www.reportlab.com/), `arabic-reshaper`, `python-bidi`, `num2words` |
| **Testing** | [pytest](https://pytest.org/), `pytest-asyncio` (90+ automated tests) |
| **Packaging** | [PyInstaller](https://pyinstaller.org/), Inno Setup |

---

## 📁 Repository Structure

```
fantasia_crp/
├── main.py                     # Application startup, SingleInstance mutex, logging
├── config.py                   # Paths, business constants, lookups, theme tokens
├── FantasiaCRP.spec            # PyInstaller build specification
├── START_FANTASIA.bat          # Desktop launch batch file
├── installer.iss               # Inno Setup Windows installer script
├── requirements.txt            # Production and development dependencies
├── assets/
│   ├── logo.png                # Official Fantasia Academy logo
│   ├── icon.ico                # Desktop application icon
│   └── fonts/                  # Cairo font family (Regular, Bold, Variable)
├── core/                       # Core system infrastructure
│   ├── excel_repo.py           # Dual SQLite + Excel transaction engine
│   ├── schemas.py              # Pydantic models for all 17 database entities
│   ├── auth.py                 # Authentication, lockout, and permission matrix
│   ├── audit.py                # Transaction audit logging with JSON diffs
│   └── context.py              # Dependency injection container (AppContext)
├── services/                   # Business domain services
│   ├── ledger.py               # Read-only calculation engine (FIFO, balances, lessons)
│   ├── students.py             # Student registration, placement assessment, leads CRM
│   ├── receipts.py             # Receipts, serial numbers, Visa/bank settlements
│   ├── attendance.py           # Class sessions, QR check-in, attendance logs
│   ├── instructors.py          # Instructor pay calculation, bonuses/deductions
│   ├── employees.py            # Employee payroll management
│   ├── journal.py              # Daily cash drawer and operating expenses
│   ├── reports.py              # Financial and KPI reporting
│   └── registry.py             # Service locator facade
├── export/                     # PDF generation engine
│   ├── pdf_common.py           # Cairo font registration, RTL shaping, colors
│   ├── pdf_receipt.py          # Student A5 payment receipt
│   ├── pdf_certificate.py      # A4 graduation certificate and student QR card
│   ├── pdf_instructor.py       # Custom instructor account statements & receipts
│   ├── pdf_payslip.py          # Employee A5 payslips and combined payroll sheets
│   └── pdf_report.py           # Comprehensive A4 period financial & KPI report
├── ui/                         # Presentation layer (NiceGUI pages)
│   ├── layout.py               # RTL layout shell, sidebar, and navbar
│   ├── components.py           # UI component library (tables, dialogs, badges)
│   └── *_page.py               # Page implementations (12 functional modules)
└── tests/                      # Automated test suite
    ├── test_services.py        # Business logic & FIFO allocation tests
    ├── test_sqlite_and_new_features.py  # Database engine & feature tests
    ├── test_four_lessons_pay_cycle.py   # Pay cycle & lesson credit tests
    ├── test_pdf.py             # PDF rendering and typography tests
    └── test_ui.py              # NiceGUI simulated user interaction tests
```

---

## 🚀 Getting Started

### Prerequisites
- Windows 10/11 (64-bit)
- Python 3.10, 3.11, or 3.12

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/amgad781/Fantansia-crp.git
   cd Fantansia-crp
   ```

2. **Create and activate a virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

### Running the Application

- **Native Desktop Window (Default production mode):**
  ```powershell
  python main.py
  ```
  *(Or double-click `START_FANTASIA.bat`)*

- **Browser Development Mode:**
  ```powershell
  python main.py --browser
  ```
  Access the web interface at `http://127.0.0.1:8765`.

On the first launch with an empty database, the system will prompt you to initialize the **Owner** and default **Receptionist** accounts.

---

## 🧪 Running Automated Tests

Run the full automated test suite with pytest:

```powershell
pytest -v
```

To run domain and financial business-logic tests specifically:
```powershell
pytest tests/test_services.py tests/test_four_lessons_pay_cycle.py tests/test_sqlite_and_new_features.py -v
```

---

## 📦 Building Standalone Windows Executable & Installer

### 1. Build Portable Executable (PyInstaller)
Compile the application into a standalone folder using the optimized `.spec` file:
```powershell
pyinstaller FantasiaCRP.spec
```
The output executable will be generated at `dist/FantasiaCRP/FantasiaCRP.exe`.

### 2. Build Inno Setup Installer
Open `installer.iss` in [Inno Setup 6](https://jrsoftware.org/isinfo.php) and click **Compile** (or run `ISCC.exe installer.iss`). This generates `Output/FantasiaCRP_Setup_v0.2.0.exe`, providing a standard Windows setup wizard with desktop shortcut creation and proper write permissions for the user data directory.

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
