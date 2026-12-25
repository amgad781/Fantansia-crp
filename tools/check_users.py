#!/usr/bin/env python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.context import build_context
from core.schemas import Sheet

ctx = build_context()
print("Users in DB:")
users = ctx.repo.read(Sheet.USERS)
for u in users:
    print(f"  {u.username} | role={u.role} | status={u.status} | hash={u.password_hash[:20]}...")