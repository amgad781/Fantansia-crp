# Fantasia CRP — Build Agent Plan: Instructor Monthly Salary + Group Delete

**App:** Fantasia CRP (fantasia_crp_v02/copy3)  
**Status:** PLAN — not yet implemented  
**Target files:** `core/schemas.py`, `services/instructors.py`, `services/students.py`, `ui/groups_page.py`, `ui/instructors_page.py`, `export/pdf_instructor.py`, `tests/`  
**Related (already works, confirm no regression):** per-group `pay_cycle`, `record_payment` partial payments, `reverse_payment`, `pending_4_lesson_milestones`, instructor `summary`/`statement`

---

## What the user wants

1. **Monthly instructor salary:** hourly rate per group × hours per lesson × lessons per month.
2. **Partial payments:** academy may pay part of the salary, not the full amount at once (already supported by `record_payment`; plan must confirm no regression).
3. **Per-group pay cycle choice:** some instructors prefer "every 4 lessons" for one group and "monthly" for another (already supported by `Group.pay_cycle`; plan must confirm/document).
4. **Delete any group:** new feature — soft-delete a group with guards.

---

## Already exists (verify, do not rebuild)

| Feature | Location | Status |
|---------|----------|--------|
| `Group.pay_cycle` (`monthly` / `every_4_lessons`) | `core/schemas.py:255` | Exists |
| `set_group_pay_cycle(group_id, pay_cycle)` | `services/instructors.py:416` | Exists |
| `GroupService.add(..., pay_cycle=...)` | `services/students.py:733` | Exists |
| `GroupService.update(group_id, changes)` | `services/students.py:762` | Exists |
| UI pay-cycle toggle in group dialog | `ui/groups_page.py:69-72` | Exists |
| Per-group cycle column in groups table | `ui/groups_page.py:249-253, 284` | Exists |
| `pending_4_lesson_milestones()` (per-group every-4-lessons) | `services/instructors.py:474` | Exists |
| Partial payments (`amount` can be < `net_due`) | `services/instructors.py:record_payment` | Exists |
| Payment reversal | `services/instructors.py:reverse_payment` | Exists |
| Instructor statement PDF | `export/pdf_instructor.py` | Exists |

---

## Phase 1 — Schema (`core/schemas.py`)

Add three optional fields to `Group`:

```python
class Group(Row):
    group_id: int
    cost_center: str
    track: Optional[str] = None
    level: Optional[str] = None
    instructor_id: Optional[int] = None
    instructor_hourly_rate: Optional[Money] = Field(default=None, ge=0)
    pay_cycle: PayCycle = PayCycle.MONTHLY
    schedule: Optional[str] = None
    mode: Mode = Mode.ONSITE
    # NEW:
    status: EntityStatus = EntityStatus.ACTIVE          # for soft-delete (matches Instructor pattern)
    hours_per_lesson: Optional[float] = Field(default=None, ge=0)   # planned hours per lesson
    lessons_per_month: Optional[int] = Field(default=None, ge=0)   # planned lessons per month
```

Reason: `hours_per_lesson` and `lessons_per_month` are per-group (different groups meet different frequencies/lengths), so they belong on `Group`, not `Instructor`.

---

## Phase 2 — Service layer

### A. Group deletion (`services/students.py` — `GroupService`)

```python
def delete_group(self, group_id: int) -> None:
    """Soft-delete a group. Guards against active enrollments and held sessions."""
    g = self.repo.get(Sheet.GROUPS, group_id=group_id)
    if not g:
        raise ServiceError("المجموعة غير موجودة.")
    # Guard 1: active/paused enrollments
    active_enr = [e for e in self.repo.read(Sheet.ENROLLMENTS)
                  if e.group_id == group_id and e.status in ("active", "paused")]
    if active_enr:
        raise ServiceError("لا يمكن حذف المجموعة؛ يوجد طلاب منضمين نشطين. أزل الطلاب أولاً.")
    # Guard 2: held sessions
    held_sessions = [s for s in self.repo.read(Sheet.SESSIONS)
                     if s.group_id == group_id and s.status == "held"]
    if held_sessions:
        raise ServiceError("لا يمكن حذف المجموعة؛ هناك حصص منفذة مسجلة لها.")
    # Soft-delete (no hard deletes, per codebase policy)
    self.repo.update(Sheet.GROUPS, {"group_id": group_id}, {"status": "inactive"})
```

### B. Monthly salary calculation (`services/instructors.py` — `InstructorService`)

**`monthly_expected_gross(instructor_id, year, month) -> dict`**
- For each group where `group.instructor_id == instructor_id` and `group.pay_cycle == "monthly"`:
  - `rate = group.instructor_hourly_rate or instructor.hourly_rate`
  - `expected = rate × hours_per_lesson × lessons_per_month` (skip group if either is None)
- Return per-group breakdown + instructor total.

**`monthly_due(instructor_id, year, month) -> dict`**
- `expected_gross` from above
- `paid_so_far` = sum of `record_payment` amounts for that month/instructor (status=paid)
- `remaining = expected_gross - paid_so_far`
- Return `{expected, paid, remaining, per_group: [...]}`

### C. (Optional helper) `set_group_monthly_settings(group_id, hours_per_lesson, lessons_per_month)`

Wires the two new fields via `GroupService.update`.

---

## Phase 3 — UI (`ui/groups_page.py`)

1. Add a delete action button to the groups table:
   ```python
   C.action_buttons(table, [
       ("students", "group", "الطلاب وإزالة عضو", "primary"),
       ("promote", "trending_up", "ترقية المستوى", "positive"),
       ("edit", "edit", "تعديل", "primary"),
       ("delete", "delete", "حذف المجموعة", "negative"),   # NEW
   ])
   ```
2. Add `delete_group` handler wrapped in `C.confirm_dialog(danger=True)`, calls `svc.groups.delete_group()`.
3. Filter out inactive groups from `load()` (or show them with an inactive badge).
4. In `_group_dialog`, when `pay_cycle == "monthly"`, show two number inputs:
   - "ساعات الحصة" (hours per lesson) → `hours_per_lesson`
   - "عدد الحصص في الشهر" (lessons per month) → `lessons_per_month`
   Wire to `svc.groups.update(...)` or the new settings helper.

---

## Phase 4 — PDF (`export/pdf_instructor.py`)

Add a monthly summary block when the statement is for a monthly-cycle instructor:
- Expected gross (rate × hours × lessons per group, summed)
- Paid to date
- Remaining balance

Keep existing session line items unchanged.

---

## Phase 5 — Tests (`tests/`)

- `test_delete_group_success`: group with no enrollments/sessions → `status = "inactive"`
- `test_delete_group_blocked_active_enrollment`: raises `ServiceError` in Arabic
- `test_delete_group_blocked_held_session`: raises `ServiceError` in Arabic
- `test_monthly_expected_gross`: `rate × hours × lessons` per group computed correctly
- `test_monthly_due_partial_payment`: remaining = expected − paid; second partial payment reduces further
- `test_monthly_without_hours_or_lessons`: graceful (no expected amount, no crash)
- Regression: all 114 existing tests still pass (every_4_lessons milestones, partial payments, reversal)

---

## Order of work (dependencies)

1. **Schema** — add `status`, `hours_per_lesson`, `lessons_per_month` to `Group`
2. **Service** — `GroupService.delete_group`, `InstructorService.monthly_expected_gross`, `InstructorService.monthly_due`
3. **UI** — delete button + handler in `groups_page.py`; filter inactive groups; monthly settings inputs in dialog
4. **PDF** — monthly summary block in `pdf_instructor.py`
5. **Tests** — cover new service methods + regression

---

## Acceptance criteria (build agent confirms before done)

- [ ] Deleting a group with no enrollments and no held sessions sets `status = "inactive"`
- [ ] Deleting a group with active/paused enrollments raises a clear Arabic error
- [ ] Deleting a group with held sessions raises a clear Arabic error
- [ ] Deleted group no longer appears as active in the groups table
- [ ] Monthly expected gross = `hourly_rate × hours_per_lesson × lessons_per_month` per group
- [ ] Partial payment reduces remaining balance correctly; multiple partial payments accumulate
- [ ] Per-group pay cycle: instructor can be "monthly" for Group A and "every_4_lessons" for Group B (no regression)
- [ ] PDF statement shows expected / paid / remaining block for monthly-cycle instructors
- [ ] All 114 existing tests still pass

---

## Notes for the build agent

- The app follows a **no-hard-delete** policy: soft-delete via `status = "inactive"` (same as `Instructor.delete`).
- All user-facing messages must be in **Arabic**.
- Destructive actions require `C.confirm_dialog(danger=True)`.
- Run `python -m py_compile` on every modified file before considering the task complete.
- Do not modify the already-working `every_4_lessons` milestone flow or `record_payment` partial-payment logic unless fixing a regression.
