# Plan: Fix Instructor Salary Algorithm in `copy3`

**Target Project:** `D:\zewiel\Freelance\Fantasia\Fantasiasystem\Fantasiaapp\fantasia_crp_v02\copy3`  
**Primary File:** `services/instructors.py` (and `tests/test_fixes.py` / `tests/test_four_lessons_pay_cycle.py`)  
**Goal:** Keep the existing instructor salary algorithm (actual held sessions + `RATE_HISTORY` + per-group `pay_cycle` + `every_4_lessons` milestones + `monthly_expected_gross`/`monthly_due`) while fixing the 4 algorithm bugs carried over from `fantasia_crp - Copy`.

---

## Bugs to Fix

### 1. `summary(group_id=...)` subtracts all-group `paid` from single-group `gross`
- **Current behavior (`services/instructors.py`):**
  - `_paid(led, instructor_id, d_from, d_to)` sums all `paid` `InstructorPayment` records for the instructor in `[d_from, d_to]` regardless of `group_id`.
  - When `summary(..., group_id=gid)` is called, `gross` is filtered to `gid`, but `paid` includes payments made for *other* groups, making `net_due` inaccurate/negative.
- **Fix:**
  - Add optional `group_id: Optional[int] = None` to `_paid(led, instructor_id, d_from, d_to, group_id=None)`:
    - When `group_id` is provided, include only `paid` payments where `getattr(p, "group_id", None) == group_id`.
  - Pass `group_id=group_id` from `summary()` to `self._paid(...)`.

### 2. Per-group custom rate (`Group.instructor_hourly_rate`) overridden by later `RATE_HISTORY` changes
- **Current behavior (`rate_for`, `services/instructors.py`):**
  - Checks `if not hist:` (any `RATE_HISTORY` entry with `effective_from > _ALWAYS`), which causes any later base-rate change (`change_rate()` or `update_payment_system(hourly_rate=...)`) to silently override a group's explicit `instructor_hourly_rate`.
- **Fix:**
  - When `group_id` is given and `g.instructor_hourly_rate` is explicitly set (`is not None`), return `float(g.instructor_hourly_rate)` directly as the group's authoritative rate (unless `apply_to_all_groups=True` was used to update it).
  - Only fall back to `RATE_HISTORY` / `Instructor.hourly_rate` when the group has no custom `instructor_hourly_rate`.

### 3. `pending_4_lesson_milestones()` marks sessions covered by general/partial payments
- **Current behavior (`services/instructors.py`):**
  - Treats a session `s` as covered if *any* `paid` payment for `instructor_id` has `(p.group_id == g.group_id or p.group_id is None)` and `p.period_from <= s.date <= p.period_to`.
  - A partial payment or a general monthly payment (`group_id is None`) in the same date range falsely hides unpaid `every_4_lessons` milestones.
- **Fix:**
  - For `every_4_lessons` groups, consider a session covered **only** when:
    1. `s.payment_id` points to a `paid` payment, **OR**
    2. A `paid` payment specifically targets that group (`getattr(p, "group_id", None) == g.group_id`) AND `p.period_from <= s.date <= p.period_to` AND covers the batch (not a partial general payment).
  - Never let `group_id is None` payments mark `every_4_lessons` sessions as paid.

### 4. `record_payment(..., session_ids=...)` leaks period-wide `bonuses`/`deductions`
- **Current behavior (`services/instructors.py`):**
  - Even when paying a specific 4-lesson batch via `session_ids`, `total_b` and `total_d` read from `row.get("bonuses")` / `row.get("deductions")` (the instructor's period-wide adjustments) unless explicitly passed as `0`.
- **Fix:**
  - When `session_ids` is provided and `bonuses is None` / `deductions is None`, default `total_b = 0.0` and `total_d = 0.0` so batch payouts are isolated to the selected sessions unless the caller explicitly specifies bonuses/deductions.
  - Also, when `group_id` is passed (without `session_ids`), compute `row` using `self.summary(d_from, d_to, group_id=group_id)` so `pay_hours`, `pay_gross`, and `effective_due` are scoped to that group.

---

## Implementation Order

1. **`services/instructors.py`:**
   - Update `rate_for()` to respect `Group.instructor_hourly_rate` over `RATE_HISTORY`.
   - Update `_paid()` and `summary()` to filter `paid` by `group_id` when `group_id` is given.
   - Update `record_payment()` to scope `summary` by `group_id` when `group_id` is given, and isolate `bonuses`/`deductions` when `session_ids` is given.
   - Update `pending_4_lesson_milestones()` so `group_id is None` payments do not falsely cover `every_4_lessons` sessions.
2. **Tests (`tests/test_fixes.py`):**
   - `test_summary_group_filter_isolates_paid`: paying Group A does not reduce Group B's `net_due` in `summary(..., group_id=B)`.
   - `test_group_custom_rate_preserved_after_base_rate_change`: changing instructor base rate does not override Group A's explicit `instructor_hourly_rate`.
   - `test_4_lesson_milestone_not_hidden_by_general_payment`: a general (`group_id=None`) payment does not suppress `every_4_lessons` milestones.
   - `test_session_ids_payment_isolates_period_adjustments`: paying a 4-lesson batch via `session_ids` does not attach unrelated period bonuses/deductions.
3. **Verification:**
   - Run `python -m py_compile services/instructors.py tests/test_fixes.py`
   - Run `pytest -q tests/test_fixes.py tests/test_four_lessons_pay_cycle.py tests/test_services.py`
