#!/usr/bin/env python
"""Move remaining files."""
import shutil
from pathlib import Path

root = Path(r"D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3")
docs = root / "docs"
tools = root / "tools"
test_output = root / "test_output"

tools.mkdir(exist_ok=True)
test_output.mkdir(exist_ok=True)

# Move any remaining .docx files to docs
for f in root.glob("*.docx"):
    try:
        shutil.move(str(f), str(docs / f.name))
        print("Moved docx to docs")
    except Exception as e:
        print("Error moving docx:", e)

# Move test files from root to test_output
for pattern in ["test_*.pdf", "test_*.py"]:
    for f in root.glob(pattern):
        try:
            shutil.move(str(f), str(test_output / f.name))
            print("Moved test file to test_output")
        except Exception as e:
            print("Error moving test file:", e)

# Move any remaining debug/check scripts to tools
for pattern in ["check_*.py", "check_*.bat", "debug_*.py", "organize_*.py", "move_*.py"]:
    for f in root.glob(pattern):
        try:
            shutil.move(str(f), str(tools / f.name))
            print("Moved tool to tools")
        except Exception as e:
            print("Error moving tool:", e)

print("Done!")