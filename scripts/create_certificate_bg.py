#!/usr/bin/env python
"""Generate a professional A4 Landscape certificate background for Fantasia Academy.
Output: 3508 x 2480 px (300 DPI) - print ready.
"""
from PIL import Image, ImageDraw, ImageFont
import os

# A4 Landscape @ 300 DPI
W, H = 3508, 2480

# Colors from Fantasia theme
NAVY = (10, 25, 78)        # #0A194E
ORANGE = (240, 85, 0)      # #F05500
ORANGE_LIGHT = (255, 244, 237)  # #FFF4ED
WHITE = (255, 255, 255)
LIGHT_GRAY = (240, 242, 245)    # #F0F2F5
MEDIUM_GRAY = (200, 205, 215)   # #C8CDD7
DARK_GRAY = (80, 85, 95)        # #50555F

# Create base image
img = Image.new('RGB', (W, H), WHITE)
draw = ImageDraw.Draw(img)

# ============================================================
# 1. Subtle background pattern - very light geometric lines
# ============================================================
for x in range(0, W, 80):
    draw.line([(x, 0), (x, H)], fill=(230, 235, 245), width=1)
for y in range(0, H, 80):
    draw.line([(0, y), (W, y)], fill=(230, 235, 245), width=1)

# ============================================================
# 2. Outer border - elegant double line
# ============================================================
margin = 60
draw.rectangle([margin, margin, W-margin, H-margin], outline=NAVY, width=4)
draw.rectangle([margin+10, margin+10, W-margin-10, H-margin-10], outline=ORANGE, width=2)

# ============================================================
# 3. Right decorative panel (28% width) - starts at 72%
# ============================================================
panel_x = int(W * 0.72)
panel_w = W - panel_x - margin
panel_h = H - 2*margin

# Panel background with subtle gradient effect
for i in range(panel_w):
    alpha = int(255 * (0.95 - 0.15 * (i / panel_w)))
    color = (
        int(NAVY[0] * 0.05 + WHITE[0] * 0.95),
        int(NAVY[1] * 0.05 + WHITE[1] * 0.95),
        int(NAVY[2] * 0.05 + WHITE[2] * 0.95)
    )
    draw.line([(panel_x + margin + i, margin), (panel_x + margin + i, H - margin)], fill=color)

# Vertical separator between panels
draw.line([(panel_x, margin), (panel_x, H - margin)], fill=ORANGE, width=3)

# ============================================================
# 4. Top-right: Logo placeholder area
# ============================================================
logo_box_size = 200
logo_x = panel_x + margin + (panel_w - logo_box_size) // 2
logo_y = margin + 40
draw.rounded_rectangle(
    [logo_x, logo_y, logo_x + logo_box_size, logo_y + logo_box_size],
    radius=20, outline=ORANGE, width=3
)
# "LOGO" placeholder text
try:
    font_lg = ImageFont.truetype("arial.ttf", 28)
except:
    font_lg = ImageFont.load_default()
draw.text((logo_x + logo_box_size//2, logo_y + logo_box_size//2 - 14), "LOGO", font=font_lg, fill=NAVY, anchor="mm")

# ============================================================
# 5. "3D Thinking" badge - right panel middle
# ============================================================
badge_w = int(panel_w * 0.8)
badge_h = 100
badge_x = panel_x + margin + (panel_w - badge_w) // 2
badge_y = logo_y + logo_box_size + 60

# Badge background
draw.rounded_rectangle(
    [badge_x, badge_y, badge_x + badge_w, badge_y + badge_h],
    radius=20, fill=ORANGE
)
# Badge text
try:
    font_badge = ImageFont.truetype("arial.ttf", 36)
except:
    font_badge = ImageFont.load_default()
draw.text(
    (badge_x + badge_w//2, badge_y + badge_h//2),
    "3D Thinking", font=font_badge, fill=WHITE, anchor="mm"
)

# ============================================================
# 6. Medal/Achievement icon area
# ============================================================
medal_y = badge_y + badge_h + 80
medal_size = 160
medal_x = panel_x + margin + (panel_w - medal_size) // 2

# Draw a medal-like circle with star
draw.ellipse([medal_x, medal_y, medal_x + medal_size, medal_y + medal_size], outline=ORANGE, width=4)
draw.ellipse([medal_x + 15, medal_y + 15, medal_x + medal_size - 15, medal_y + medal_size - 15], outline=ORANGE, width=2)

# Star in center
star_points = []
cx, cy = medal_x + medal_size//2, medal_y + medal_size//2
for i in range(10):
    angle = i * 36 - 90
    r = medal_size//3 if i % 2 == 0 else medal_size//6
    import math
    star_points.append((
        cx + r * math.cos(math.radians(angle)),
        cy + r * math.sin(math.radians(angle))
    ))
draw.polygon(star_points, fill=ORANGE, outline=ORANGE)

# ============================================================
# 7. Bottom-right: "Trainer" label area
# ============================================================
trainer_y = H - margin - 120
trainer_font_size = 22
try:
    font_trainer = ImageFont.truetype("arial.ttf", trainer_font_size)
except:
    font_trainer = ImageFont.load_default()

draw.text(
    (panel_x + panel_w//2, trainer_y),
    "المدرب / Trainer", font=font_trainer, fill=NAVY, anchor="mm"
)

# Line for instructor name
line_y = trainer_y + 40
draw.line([(panel_x + margin + 40, line_y), (W - margin - 40, line_y)], fill=MEDIUM_GRAY, width=2)

# ============================================================
# 8. Left panel: Content area markers (subtle guides)
# ============================================================
content_cx = int(W * 0.36)  # center of left 72%

# Student name position (52% height) - main placeholder
name_y = int(H * 0.52)
draw.line([(margin + 80, name_y), (panel_x - 80, name_y)], fill=(230, 230, 230), width=2)
# Small "Name" label
try:
    font_small = ImageFont.truetype("arial.ttf", 16)
except:
    font_small = ImageFont.load_default()
draw.text((content_cx, name_y + 30), "Student Name / اسم الطالب", font=font_small, fill=MEDIUM_GRAY, anchor="mm")

# English name position (46% height)
en_y = int(H * 0.46)
draw.line([(margin + 80, en_y), (panel_x - 80, en_y)], fill=(230, 230, 230), width=1)

# Program line (39% height)
prog_y = int(H * 0.39)
draw.line([(margin + 80, prog_y), (panel_x - 80, prog_y)], fill=(230, 230, 230), width=1)

# Level/Grade (33% height)
level_y = int(H * 0.33)
draw.line([(margin + 80, level_y), (panel_x - 80, level_y)], fill=(230, 230, 230), width=1)

# Issue date (26% height)
date_y = int(H * 0.26)
draw.line([(margin + 80, date_y), (panel_x - 80, date_y)], fill=(230, 230, 230), width=1)

# Student ID (21% height)
id_y = int(H * 0.21)
draw.line([(margin + 80, id_y), (panel_x - 80, id_y)], fill=(230, 230, 230), width=1)

# ============================================================
# 9. Decorative corner accents
# ============================================================
corner_size = 80
# Top-left
draw.line([(margin + 20, margin + 20), (margin + 20 + corner_size, margin + 20)], fill=ORANGE, width=4)
draw.line([(margin + 20, margin + 20), (margin + 20, margin + 20 + corner_size)], fill=ORANGE, width=4)
# Top-right (left panel)
draw.line([(panel_x - 20, margin + 20), (panel_x - 20 - corner_size, margin + 20)], fill=ORANGE, width=4)
draw.line([(panel_x - 20, margin + 20), (panel_x - 20, margin + 20 + corner_size)], fill=ORANGE, width=4)
# Bottom-left
draw.line([(margin + 20, H - margin - 20), (margin + 20 + corner_size, H - margin - 20)], fill=ORANGE, width=4)
draw.line([(margin + 20, H - margin - 20), (margin + 20, H - margin - 20 - corner_size)], fill=ORANGE, width=4)
# Bottom-right (left panel)
draw.line([(panel_x - 20, H - margin - 20), (panel_x - 20 - corner_size, H - margin - 20)], fill=ORANGE, width=4)
draw.line([(panel_x - 20, H - margin - 20), (panel_x - 20, H - margin - 20 - corner_size)], fill=ORANGE, width=4)

# ============================================================
# 10. Subtle "Fantasia Academy" watermark (very light)
# ============================================================
try:
    font_wm = ImageFont.truetype("arial.ttf", 180)
except:
    font_wm = ImageFont.load_default()
# Draw very faint text diagonally
watermark = "Fantasia Academy"
# We'll skip the diagonal watermark to keep it clean

# ============================================================
# Save
# ============================================================
output_path = r"D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3\assets\certificate_new.jpg"
img.save(output_path, quality=95, dpi=(300, 300))
print(f"Saved to: {output_path}")
print(f"Size: {W}x{H}px @ 300 DPI (A4 Landscape)")
print("Ready for use in pdf_certificate.py")