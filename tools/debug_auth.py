#!/usr/bin/env python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.context import build_context
from core.auth import hash_password, verify_password

# Test password hashing
pwd = "owner123"
h = hash_password(pwd)
print(f"Hash: {h}")
print(f"Verify: {verify_password(pwd, h)}")

ctx = build_context()
print("\nUsers in DB:")
from core.schemas import Sheet
users = ctx.repo.read(Sheet.USERS)
for u in users:
    print(f"  {u.username} | role={u.role} | status={u.status} | hash={u.password_hash}")

# Try reset
print("\nResetting owner password...")
try:
    ctx.auth.reset_password("owner", "owner123")
    print("Reset successful")
except Exception as e:
    print(f"Reset failed: {e}")

# Check again
print("\nUsers after reset:")
users = ctx.repo.read(Sheet.USERS)
for u in users:
    print(f"  {u.username} | role={u.role} | status={u.status} | hash={u.password_hash}")

# Try login
print("\nTrying login...")
try:
    user = ctx.auth.login("owner", "owner123")
    print(f"Login successful: {user.username}")
except Exception as e:
    print(f"Login failed: {e}")