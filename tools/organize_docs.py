#!/usr/bin/env python
"""Move documentation files to docs folder."""
import shutil
from pathlib import Path

root = Path(r"D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3")
docs = root / "docs"
docs.mkdir(exist_ok=True)

files_to_move = [
    "Evaluation.docx",
    "infographic_crp_student.pdf",
    "README.md",
    "README_AR.md",
    "Fantasia CRP Analysis.md",
    "Fantasia_CRP_Project.md",
    "requirements.txt",  # Keep in root actually - let me not move this
]

# Find Arabic-named files
for f in root.iterdir():
    if f.is_file() and f.suffix in [".docx", ".txt", ".md", ".pdf"]:
        if f.name not in ["requirements.txt", "pytest.ini"]:  # Keep these in root
            try:
                dest = docs / f.name
                shutil.move(str(f), str(dest))
                print(f"Moved: {f.name} -> docs/")
            except Exception as e:
                print(f"Failed to move {f.name}: {e}")

# Also move any remaining .docx, .txt, .md files (except requirements.txt, pytest.ini)
for f in root.glob("*.docx"):
    try:
        shutil.move(str(f), str(docs / f.name))
        print(f"Moved: {f.name} -> docs/")
    except Exception as e:
        print(f"Failed to move {f.name}: {e}")

for f in root.glob("*.txt"):
    if f.name not in ["requirements.txt"]:
        try:
            shutil.move(str(f), str(docs / f.name))
            print(f"Moved: {f.name} -> docs/")
        except Exception as e:
            print(f"Failed to move {f.name}: {e}")

for f in root.glob("*.md"):
    try:
        shutil.move(str(f), str(docs / f.name))
        print(f"Moved: {f.name} -> docs/")
    except Exception as e:
        print(f"Failed to move {f.name}: {e}")

print("Done!")