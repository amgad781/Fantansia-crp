"""Student Graduation Certificate (A4 Landscape) PDF builder."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as rl_canvas

import config
from export.pdf_common import BOLD, LINE, MUTED, NAVY, RED, RED_LIGHT, REG, TEXT, draw_c, draw_image_safe, draw_l, draw_r, register_fonts


def build_certificate_pdf(out_path: Path, data: dict[str, Any]) -> Path:
    """Generate a Graduation / Level Completion Certificate using certificate.jpg as the
    full-page background image (A4 Landscape).

    Template layout (Fantasia certificate.jpg):
      ┌──────────────────────────────────────────────┬──────────┐
      │  CERTIFICATE  /  Of Participation banner     │  Logo +  │
      │                                              │  Medal   │
      │  "Fantasia Academy Certifies That Trainee"   │          │
      │                                              │          │
      │  ★★★  STUDENT NAME  (centre, large, navy)    │  3D      │
      │                                              │  Thinking│
      │  Successfully Passed / program / period      │  logo    │
      │                                              │          │
      │  [CEO sig]   [centre logo]   Instructor ◄─── │          │
      └──────────────────────────────────────────────┴──────────┘

    Position fractions from bottom-left (ReportLab convention):
        Student name (AR) : content_cx,  ~52 % height  (large, bold, NAVY)
        Student name (EN) : content_cx,  ~46 % height
        Program line      : content_cx,  ~39 % height
        Level / grade     : content_cx,  ~33 % height
        Issue date        : content_cx,  ~26 % height
        Student ID        : content_cx,  ~21 % height
        Instructor name   : x=68 % W,   ~16 % height  (right-bottom "Trainer" slot)
        Instructor label  : x=68 % W,   ~11 % height
    """
    register_fonts()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    W, H = landscape(A4)
    c = rl_canvas.Canvas(str(out_path), pagesize=(W, H))
    c.setTitle(f"شهادة إتمام مستوى — {data.get('name_ar', '')}")

    # ------------------------------------------------------------------ background
    # Draw the new Fantasia certificate.jpg as a full-page background.
    if config.CERTIFICATE_BG.exists():
        try:
            draw_image_safe(c, config.CERTIFICATE_BG, 0, 0, W, H, preserve_aspect_ratio=False)
        except Exception:
            pass  # silently skip if image is corrupt / unreadable

    # ------------------------------------------------------------------ layout constants
    # The right panel (logos / medal / 3D Thinking) occupies ~28 % of the page width.
    # Keep all dynamic text within the left ~72 % content area.
    content_cx = W * 0.36   # horizontal centre of the left content panel

    # ------------------------------------------------------------------ student name  ← CENTRE
    name_ar = data.get("name_ar") or "—"
    name_en = (data.get("name_en") or "").strip()

    # Arabic name — large, bold, NAVY, centred in the content panel
    draw_c(c, content_cx, H * 0.52, name_ar, BOLD, 26, NAVY)

    # English name below, slightly smaller
    if name_en:
        draw_c(c, content_cx, H * 0.46, name_en.upper(), BOLD, 14, NAVY)

    # ------------------------------------------------------------------ program / level / grade
    program     = data.get("program")     or ""
    level       = data.get("level")       or "مبتدئ"
    grade_label = data.get("grade_label") or "امتياز"
    issue_date  = str(data.get("issue_date") or date.today())

    # "Successfully Passed — <program>" line — same BOLD Cairo font as student name
    draw_c(c, content_cx, H * 0.39,
           f"Successfully Passed  —  {program}",
           BOLD, 20, NAVY)

    # Level + grade
    draw_c(c, content_cx, H * 0.33,
           f"المستوى: {level}   |   التقدير: {grade_label}",
           REG, 11, MUTED)

    # ------------------------------------------------------------------ issue date + student ID
    draw_c(c, content_cx, H * 0.26,
           f"تاريخ الإصدار: {issue_date}", REG, 9.5, MUTED)
    draw_c(c, content_cx, H * 0.21,
           f"رقم قيد الطالب: #{data.get('student_id', '')}", BOLD, 9.5, NAVY)

    # ------------------------------------------------------------------ instructor name  ← RIGHT BOTTOM
    # Placed in the "Trainer" slot on the right side of the bottom area.
    instructor = (data.get("instructor") or "").strip()
    if instructor:
        draw_c(c, W * 0.68, H * 0.16, instructor, BOLD, 12, NAVY)
        draw_c(c, W * 0.68, H * 0.11, "المدرّب / Trainer", REG, 9.5, MUTED)

    c.showPage()
    c.save()
    return out_path

