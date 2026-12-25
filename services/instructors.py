"""Instructors paid by the hour (build-plan step 6)."""
from __future__ import annotations

from datetime import date, time
from typing import Any, Optional

import config
from core.schemas import Sheet
from services.common import ServiceError, normalize_ar, today
from services.ledger import Ledger

_EPS = 0.005
_ALWAYS = date(2000, 1, 1)


class InstructorService:
    def __init__(self, svc):
        self.svc = svc
        self.repo = svc.repo

    # -------------------------------------------------------------------- master
    def add(self, name: str, phone: str = "", hourly_rate: float = 0, pay_cycle: str = "monthly") -> int:
        name = " ".join((name or "").split())
        if len(name) < 2:
            raise ServiceError("اكتب اسم المدرب.")
        if hourly_rate is None or hourly_rate <= 0:
            raise ServiceError("سعر الساعة يجب أن يكون أكبر من صفر.")
        if pay_cycle not in ("monthly", "every_4_lessons"):
            pay_cycle = "monthly"
        with self.repo.transaction():
            iid = self.repo.next_id(Sheet.INSTRUCTORS)
            self.repo.append(Sheet.INSTRUCTORS, dict(instructor_id=iid, name=name, phone=phone,
                                                     hourly_rate=hourly_rate, pay_cycle=pay_cycle,
                                                     status="active"))
            self.repo.append(Sheet.RATE_HISTORY, dict(instructor_id=iid, effective_from=_ALWAYS,
                                                      hourly_rate=hourly_rate))
        return iid

    def change_rate(self, instructor_id: int, new_rate: float, effective_from: Optional[date] = None) -> None:
        """New rate applies to sessions created from `effective_from` on; frozen sessions keep theirs."""
        if new_rate is None or new_rate <= 0:
            raise ServiceError("سعر الساعة يجب أن يكون أكبر من صفر.")
        effective_from = effective_from or today()
        with self.repo.transaction():
            if self.repo.get(Sheet.RATE_HISTORY, instructor_id=instructor_id, effective_from=effective_from):
                self.repo.update(Sheet.RATE_HISTORY, {"instructor_id": instructor_id,
                                                      "effective_from": effective_from}, {"hourly_rate": new_rate})
            else:
                self.repo.append(Sheet.RATE_HISTORY, dict(instructor_id=instructor_id,
                                                          effective_from=effective_from, hourly_rate=new_rate))
            self.repo.update(Sheet.INSTRUCTORS, {"instructor_id": instructor_id}, {"hourly_rate": new_rate})

    def update_payment_system(self, instructor_id: int, *,
                              name: Optional[str] = None,
                              phone: Optional[str] = None,
                              status: Optional[str] = None,
                              hourly_rate: Optional[float] = None,
                              pay_cycle: Optional[str] = None,
                              effective_from: Optional[date] = None,
                              apply_to_all_groups: bool = False,
                              group_settings: Optional[dict[int, dict[str, Any]]] = None) -> None:
        """Update instructor profile and payment system (base rate, pay cycle, and per-group payment systems)."""
        ins = self.repo.get(Sheet.INSTRUCTORS, instructor_id=instructor_id)
        if not ins:
            raise ServiceError("المدرب غير موجود.")

        ins_changes: dict[str, Any] = {}
        if name is not None:
            clean_name = " ".join(name.split())
            if len(clean_name) < 2:
                raise ServiceError("اكتب اسم المدرب.")
            ins_changes["name"] = clean_name

        if phone is not None:
            ins_changes["phone"] = phone

        if status is not None:
            if status not in ("active", "inactive"):
                raise ServiceError("حالة المدرب غير صالحة.")
            ins_changes["status"] = status

        if pay_cycle is not None:
            if pay_cycle not in ("monthly", "every_4_lessons"):
                raise ServiceError("نظام الصرف يجب أن يكون «شهري» أو «كل 4 حصص».")
            ins_changes["pay_cycle"] = pay_cycle

        if hourly_rate is not None:
            if hourly_rate <= 0:
                raise ServiceError("سعر الساعة يجب أن يكون أكبر من صفر.")
            ins_changes["hourly_rate"] = hourly_rate

        with self.repo.transaction():
            if hourly_rate is not None:
                eff = effective_from or today()
                if self.repo.get(Sheet.RATE_HISTORY, instructor_id=instructor_id, effective_from=eff):
                    self.repo.update(Sheet.RATE_HISTORY, {"instructor_id": instructor_id, "effective_from": eff},
                                     {"hourly_rate": hourly_rate})
                else:
                    self.repo.append(Sheet.RATE_HISTORY, dict(instructor_id=instructor_id, effective_from=eff,
                                                              hourly_rate=hourly_rate))

            if ins_changes:
                self.repo.update(Sheet.INSTRUCTORS, {"instructor_id": instructor_id}, ins_changes)

            if apply_to_all_groups:
                for g in self.repo.read(Sheet.GROUPS):
                    if g.instructor_id == instructor_id:
                        g_ch: dict[str, Any] = {}
                        if hourly_rate is not None:
                            g_ch["instructor_hourly_rate"] = hourly_rate
                        if pay_cycle is not None:
                            g_ch["pay_cycle"] = pay_cycle
                        if g_ch:
                            self.repo.update(Sheet.GROUPS, {"group_id": g.group_id}, g_ch)

            if group_settings:
                for gid, g_data in group_settings.items():
                    g = self.repo.get(Sheet.GROUPS, group_id=gid)
                    if g and g.instructor_id == instructor_id:
                        g_ch: dict[str, Any] = {}
                        if "rate" in g_data:
                            r = g_data["rate"]
                            g_ch["instructor_hourly_rate"] = float(r) if (r is not None and str(r).strip() != "") else None
                        if "pay_cycle" in g_data:
                            cyc = g_data["pay_cycle"]
                            if cyc in ("monthly", "every_4_lessons"):
                                g_ch["pay_cycle"] = cyc
                        if "hours_per_lesson" in g_data:
                            hpl = g_data["hours_per_lesson"]
                            if hpl is not None and str(hpl).strip() != "":
                                hpl_v = float(hpl)
                                if hpl_v < 0:
                                    raise ServiceError("ساعات الحصة لا يمكن أن تكون سالبة.")
                                g_ch["hours_per_lesson"] = hpl_v
                            else:
                                g_ch["hours_per_lesson"] = None
                        if "lessons_per_month" in g_data:
                            lpm = g_data["lessons_per_month"]
                            if lpm is not None and str(lpm).strip() != "":
                                lpm_v = int(lpm)
                                if lpm_v < 0:
                                    raise ServiceError("عدد الحصص في الشهر لا يمكن أن يكون سالبًا.")
                                g_ch["lessons_per_month"] = lpm_v
                            else:
                                g_ch["lessons_per_month"] = None
                        if g_ch:
                            self.repo.update(Sheet.GROUPS, {"group_id": gid}, g_ch)

    def update(self, instructor_id: int, changes: dict[str, Any]) -> None:
        self.repo.update(Sheet.INSTRUCTORS, {"instructor_id": instructor_id}, changes)

    def rate_for(self, instructor_id: int, on_date: date, group_id: Optional[int] = None) -> float:
        if group_id is not None:
            g = self.repo.get(Sheet.GROUPS, group_id=group_id)
            if g and g.instructor_id == instructor_id and getattr(g, "instructor_hourly_rate", None) is not None:
                return float(g.instructor_hourly_rate)
        hist = [h for h in self.repo.read(Sheet.RATE_HISTORY)
                if h.instructor_id == instructor_id and h.effective_from <= on_date]
        if hist:
            return max(hist, key=lambda h: h.effective_from).hourly_rate
        ins = self.repo.get(Sheet.INSTRUCTORS, instructor_id=instructor_id)
        return ins.hourly_rate if ins else 0.0

    # ------------------------------------------------------------------- salaries
    def _held(self, led: Ledger, instructor_id: int, d_from: date, d_to: date,
              group_id: Optional[int] = None) -> list:
        upto = min(d_to, led.today)                              # "until the moment of the search"
        return sorted((s for s in led.sessions.values()
                       if s.instructor_id == instructor_id and s.status == "held"
                       and (not group_id or s.group_id == group_id)
                       and d_from <= s.date <= upto and s.hours),
                      key=lambda s: (s.date, s.start_time or time(0)))

    @staticmethod
    def _gross(sessions) -> float:
        return round(sum((s.amount if s.amount is not None else (s.hours or 0) * (s.rate_applied or 0))
                         for s in sessions), 2)

    def _paid(self, led: Ledger, instructor_id: int, d_from: date, d_to: date,
              group_id: Optional[int] = None) -> float:
        return round(sum(p.net or 0 for p in led.instructor_payments
                         if p.instructor_id == instructor_id and p.status == "paid"
                         and (group_id is None or getattr(p, "group_id", None) == group_id)
                         and p.period_from <= d_to and p.period_to >= d_from), 2)

    def _adjustments(self, led: Ledger, instructor_id: int, d_from: date, d_to: date) -> tuple[float, float, str]:
        rows = [p for p in led.instructor_payments
                if p.instructor_id == instructor_id and p.status in ("pending", "paid")
                and p.period_from <= d_to and p.period_to >= d_from]
        bonuses = round(sum(getattr(p, "bonuses", 0) or 0 for p in rows), 2)
        deductions = round(sum(getattr(p, "deductions", 0) or 0 for p in rows), 2)
        notes = " ، ".join(dict.fromkeys(
            (getattr(p, "notes", None) or "").strip()
            for p in rows if (getattr(p, "notes", None) or "").strip()
        ))
        return bonuses, deductions, notes

    def set_adjustments(self, instructor_id: int, d_from: date, d_to: date,
                        bonuses: float = 0.0, deductions: float = 0.0, notes: str = "") -> int:
        if d_to < d_from:
            raise ServiceError("نهاية الفترة قبل بدايتها.")
        if not self.repo.get(Sheet.INSTRUCTORS, instructor_id=instructor_id):
            raise ServiceError("المدرب غير موجود.")
        if (bonuses or 0) < 0 or (deductions or 0) < 0:
            raise ServiceError("المكافآت والخصومات لا يمكن أن تكون سالبة.")
        led = Ledger(self.repo)
        ss = self._held(led, instructor_id, d_from, d_to)
        gross = self._gross(ss)
        hours = round(sum(s.hours or 0 for s in ss), 2)
        paid_rows = [p for p in led.instructor_payments
                     if p.instructor_id == instructor_id and p.status == "paid"
                     and p.period_from <= d_to and p.period_to >= d_from]
        paid_b = sum(getattr(p, "bonuses", 0) or 0 for p in paid_rows)
        paid_d = sum(getattr(p, "deductions", 0) or 0 for p in paid_rows)
        paid_amt = round(sum(p.net or 0 for p in paid_rows), 2)
        rem_b = round(max(0.0, float(bonuses or 0) - paid_b), 2)
        rem_d = round(max(0.0, float(deductions or 0) - paid_d), 2)
        pend_rows = [p for p in led.instructor_payments
                     if p.instructor_id == instructor_id and p.status == "pending"
                     and p.period_from <= d_to and p.period_to >= d_from]
        with self.repo.transaction():
            if pend_rows:
                target = pend_rows[0]
                for extra in pend_rows[1:]:
                    self.repo.update(Sheet.INSTRUCTOR_PAYMENTS, {"id": extra.id}, {"status": "reversed"})
                self.repo.update(Sheet.INSTRUCTOR_PAYMENTS, {"id": target.id}, dict(
                    period_from=d_from, period_to=d_to, total_hours=hours, gross=gross,
                    bonuses=rem_b, deductions=rem_d, previous_paid=paid_amt,
                    net=round(gross + float(bonuses or 0) - float(deductions or 0) - paid_amt, 2),
                    notes=(notes or "").strip() or None,
                ))
                return target.id
            pid = self.repo.next_id(Sheet.INSTRUCTOR_PAYMENTS)
            self.repo.append(Sheet.INSTRUCTOR_PAYMENTS, dict(
                id=pid, instructor_id=instructor_id, period_from=d_from, period_to=d_to,
                total_hours=hours, gross=gross, bonuses=rem_b, deductions=rem_d,
                previous_paid=paid_amt,
                net=round(gross + float(bonuses or 0) - float(deductions or 0) - paid_amt, 2),
                method="cash", notes=(notes or "").strip() or None, status="pending",
            ))
            return pid

    def summary(self, d_from: date, d_to: date, query: str = "",
                status: str = "", group_id: Optional[int] = None) -> list[dict[str, Any]]:
        led = Ledger(self.repo)
        q = normalize_ar(query)
        groups_by_ins: dict[int, list[str]] = {}
        for g in led.groups.values():
            if g.instructor_id:
                r_str = f"{g.instructor_hourly_rate:g}" if getattr(g, "instructor_hourly_rate", None) else ""
                c_str = "كل 4 حصص" if getattr(g, "pay_cycle", "monthly") == "every_4_lessons" else "شهري"
                rate_detail = f"{r_str}/س - {c_str}" if r_str else c_str
                lbl = f"{g.cost_center} ({rate_detail})"
                groups_by_ins.setdefault(g.instructor_id, []).append(lbl)
        ms = self.pending_4_lesson_milestones()
        ms_by_ins: dict[int, list[dict[str, Any]]] = {}
        for m in ms:
            ms_by_ins.setdefault(m["instructor_id"], []).append(m)
        out = []
        for ins in led.instructors.values():
            if status and ins.status != status:
                continue
            if group_id:
                grp = led.groups.get(group_id)
                if not grp or (grp.instructor_id != ins.instructor_id
                               and not any(s.group_id == group_id and s.instructor_id == ins.instructor_id
                                           for s in led.sessions.values())):
                    continue
            if q and q not in normalize_ar(f"{ins.name} {ins.instructor_id} {ins.phone or ''}"):
                continue
            ss = self._held(led, ins.instructor_id, d_from, d_to, group_id=group_id)
            gross = self._gross(ss)
            paid = self._paid(led, ins.instructor_id, d_from, d_to, group_id=group_id)
            bonuses, deductions, adj_notes = (
                (0.0, 0.0, "") if group_id else self._adjustments(led, ins.instructor_id, d_from, d_to)
            )
            r_ms = ms_by_ins.get(ins.instructor_id, [])
            cycle = getattr(ins, "pay_cycle", "monthly") or "monthly"
            cycle_label = "كل 4 حصص" if cycle == "every_4_lessons" else "شهري"
            out.append(dict(
                instructor_id=ins.instructor_id, name=ins.name, phone=ins.phone or "—",
                status=ins.status, rate=ins.hourly_rate,
                pay_cycle=cycle, pay_cycle_label=cycle_label,
                groups_info=" ، ".join(groups_by_ins.get(ins.instructor_id, [])) or "—",
                sessions=len(ss),
                hours=round(sum(s.hours or 0 for s in ss), 2),
                gross=gross, bonuses=bonuses, deductions=deductions, notes=adj_notes,
                paid=paid, net_due=round(gross + bonuses - deductions - paid, 2),
                milestones_4_lessons=r_ms,
                has_milestone_4_lessons=bool(r_ms),
                milestone_4_lessons_count=len(r_ms),
                milestone_4_lessons_amount=round(sum(m["amount"] for m in r_ms), 2),
            ))
        out.sort(key=lambda r: (r["status"] != "active", normalize_ar(r["name"])))
        return out

    def sessions_for(self, instructor_id: int, d_from: Optional[date] = None, d_to: Optional[date] = None,
                     *, group_id: Optional[int] = None, group_ids: Optional[list[int]] = None,
                     months: Optional[list[str]] = None, session_ids: Optional[list[int]] = None) -> list[dict[str, Any]]:
        led = Ledger(self.repo)
        groups = led.groups
        lo = d_from or _ALWAYS
        hi = d_to or led.today
        gset = set(group_ids) if group_ids else ({group_id} if group_id else set())
        mset = {m.strip() for m in (months or []) if m and m.strip()}
        sset = set(session_ids) if session_ids is not None else None
        out = []
        for s in self._held(led, instructor_id, lo, hi):
            if gset and s.group_id not in gset:
                continue
            if mset and f"{s.date:%Y-%m}" not in mset:
                continue
            if sset is not None and s.session_id not in sset:
                continue
            g = groups.get(s.group_id)
            out.append(dict(
                session_id=s.session_id,
                group_id=s.group_id,
                date=s.date, start=s.start_time, end=s.end_time,
                group=f"{g.cost_center}{' - ' + g.level if g and g.level else ''}" if g else "—",
                course_level=s.course_level or "", hours=s.hours or 0,
                rate=s.rate_applied or 0,
                amount=s.amount if s.amount is not None else round((s.hours or 0) * (s.rate_applied or 0), 2),
            ))
        return out

    def payments(self, instructor_id: int, d_from: date, d_to: date) -> list:
        return sorted((p for p in self.repo.read(Sheet.INSTRUCTOR_PAYMENTS)
                       if p.instructor_id == instructor_id and p.status in ("paid", "reversed")
                       and p.period_from <= d_to and p.period_to >= d_from),
                      key=lambda p: p.id)

    def record_payment(self, instructor_id: int, d_from: date, d_to: date, amount: float,
                       method: str = "cash", approved_by: str = "",
                       bonuses: Optional[float] = None, deductions: Optional[float] = None,
                       notes: str = "", group_id: Optional[int] = None,
                       session_ids: Optional[list[int]] = None) -> int:
        if d_to < d_from:
            raise ServiceError("نهاية الفترة قبل بدايتها.")
        row = next((r for r in self.summary(d_from, d_to, group_id=group_id if not session_ids else None)
                    if r["instructor_id"] == instructor_id), None)
        if row is None:
            raise ServiceError("المدرب غير موجود.")
        if amount is None or amount <= 0:
            raise ServiceError("المبلغ يجب أن يكون أكبر من صفر.")

        selected_sessions = []
        if session_ids:
            all_sess = {s.session_id: s for s in self.repo.read(Sheet.SESSIONS) if s.instructor_id == instructor_id}
            selected_sessions = [all_sess[sid] for sid in session_ids if sid in all_sess]
            pay_hours = round(sum(s.hours or 0 for s in selected_sessions), 2)
            pay_gross = round(sum((s.amount if s.amount is not None else (s.hours or 0) * (s.rate_applied or 0)) for s in selected_sessions), 2)
        else:
            pay_hours = row["hours"]
            pay_gross = row["gross"]

        pend_rows = [p for p in self.repo.read(Sheet.INSTRUCTOR_PAYMENTS)
                     if p.instructor_id == instructor_id and p.status == "pending"
                     and p.period_from <= d_to and p.period_to >= d_from]
        paid_rows = [p for p in self.repo.read(Sheet.INSTRUCTOR_PAYMENTS)
                     if p.instructor_id == instructor_id and p.status == "paid"
                     and p.period_from <= d_to and p.period_to >= d_from]
        paid_b = sum(getattr(p, "bonuses", 0) or 0 for p in paid_rows)
        paid_d = sum(getattr(p, "deductions", 0) or 0 for p in paid_rows)

        if session_ids:
            total_b = round(float(bonuses) if bonuses is not None else 0.0, 2)
            total_d = round(float(deductions) if deductions is not None else 0.0, 2)
        else:
            total_b = round(float(bonuses) if bonuses is not None else row.get("bonuses", 0.0), 2)
            total_d = round(float(deductions) if deductions is not None else row.get("deductions", 0.0), 2)
        if total_b < 0 or total_d < 0:
            raise ServiceError("المكافآت والخصومات لا يمكن أن تكون سالبة.")

        effective_due = round(pay_gross + total_b - total_d - (0.0 if session_ids else row["paid"]), 2)
        if amount > effective_due + _EPS:
            raise ServiceError(f"المبلغ أكبر من الصافي المستحق ({effective_due:,.2f}).")

        this_b = 0.0 if session_ids and bonuses is None else round(max(0.0, total_b - (0.0 if session_ids else paid_b)), 2)
        this_d = 0.0 if session_ids and deductions is None else round(max(0.0, total_d - (0.0 if session_ids else paid_d)), 2)
        this_notes = (notes or "").strip() or " ، ".join(
            (getattr(p, "notes", None) or "").strip()
            for p in pend_rows if (getattr(p, "notes", None) or "").strip()
        )

        with self.repo.transaction():
            if pend_rows and not session_ids:
                target = pend_rows[0]
                for extra in pend_rows[1:]:
                    self.repo.update(Sheet.INSTRUCTOR_PAYMENTS, {"id": extra.id}, {"status": "reversed"})
                self.repo.update(Sheet.INSTRUCTOR_PAYMENTS, {"id": target.id}, dict(
                    period_from=d_from, period_to=d_to,
                    group_id=group_id,
                    total_hours=pay_hours, gross=pay_gross,
                    bonuses=this_b, deductions=this_d,
                    previous_paid=row["paid"], net=amount,
                    method=method, paid_on=today(), approved_by=approved_by or self.svc.user(),
                    notes=this_notes or None, status="paid"))
                pid = target.id
            else:
                pid = self.repo.next_id(Sheet.INSTRUCTOR_PAYMENTS)
                self.repo.append(Sheet.INSTRUCTOR_PAYMENTS, dict(
                    id=pid, instructor_id=instructor_id,
                    group_id=group_id,
                    period_from=d_from, period_to=d_to,
                    total_hours=pay_hours, gross=pay_gross,
                    bonuses=this_b, deductions=this_d,
                    previous_paid=0.0 if session_ids else row["paid"], net=amount,
                    method=method, paid_on=today(), approved_by=approved_by or self.svc.user(),
                    notes=this_notes or None, status="paid"))

            if session_ids:
                for sid in session_ids:
                    self.repo.update(Sheet.SESSIONS, {"session_id": sid}, {"payment_id": pid})
        return pid

    def reverse_payment(self, payment_id: int) -> None:
        p = self.repo.get(Sheet.INSTRUCTOR_PAYMENTS, id=payment_id)
        if not p or p.status != "paid":
            raise ServiceError("الدفعة غير موجودة أو ملغاة بالفعل.")
        with self.repo.transaction():
            self.repo.update(Sheet.INSTRUCTOR_PAYMENTS, {"id": payment_id}, {"status": "reversed"})
            for s in self.repo.read(Sheet.SESSIONS):
                if getattr(s, "payment_id", None) == payment_id:
                    self.repo.update(Sheet.SESSIONS, {"session_id": s.session_id}, {"payment_id": None})
            if (getattr(p, "bonuses", 0) or 0) > 0 or (getattr(p, "deductions", 0) or 0) > 0:
                pid = self.repo.next_id(Sheet.INSTRUCTOR_PAYMENTS)
                self.repo.append(Sheet.INSTRUCTOR_PAYMENTS, dict(
                    id=pid, instructor_id=p.instructor_id,
                    group_id=getattr(p, "group_id", None),
                    period_from=p.period_from, period_to=p.period_to,
                    total_hours=p.total_hours, gross=p.gross,
                    bonuses=p.bonuses, deductions=p.deductions,
                    previous_paid=0, net=round(p.gross + p.bonuses - p.deductions, 2),
                    method=p.method, notes=getattr(p, "notes", None), status="pending",
                ))

    def set_group_pay_cycle(self, group_id: int, pay_cycle: str) -> None:
        if pay_cycle not in ("monthly", "every_4_lessons"):
            raise ServiceError("نظام الصرف يجب أن يكون «شهري» أو «كل 4 حصص».")
        g = self.repo.get(Sheet.GROUPS, group_id=group_id)
        if not g:
            raise ServiceError("المجموعة غير موجودة.")
        self.repo.update(Sheet.GROUPS, {"group_id": group_id}, {"pay_cycle": pay_cycle})

    def set_group_monthly_settings(self, group_id: int, hours_per_lesson: Optional[float],
                                   lessons_per_month: Optional[int]) -> None:
        """Configure planned hours/lesson and lessons/month on a group."""
        self.svc.groups.update(group_id, {
            "hours_per_lesson": hours_per_lesson,
            "lessons_per_month": lessons_per_month,
        })

    def monthly_expected_gross(self, instructor_id: int, year: int, month: int) -> dict[str, Any]:
        """Expected monthly gross = sum(hourly_rate * hours_per_lesson * lessons_per_month)
        across the instructor's active monthly-cycle groups."""
        ins = self.repo.get(Sheet.INSTRUCTORS, instructor_id=instructor_id)
        if not ins:
            raise ServiceError("المدرب غير موجود.")
        led = Ledger(self.repo)
        per_group = []
        total = 0.0
        for g in sorted(led.groups.values(), key=lambda gr: gr.group_id):
            if getattr(g, "status", "active") == "inactive":
                continue
            if g.instructor_id != instructor_id:
                continue
            if (getattr(g, "pay_cycle", "monthly") or "monthly") != "monthly":
                continue
            hpl = getattr(g, "hours_per_lesson", None)
            lpm = getattr(g, "lessons_per_month", None)
            if hpl is None or lpm is None:
                continue
            rate = float(g.instructor_hourly_rate if g.instructor_hourly_rate is not None else (ins.hourly_rate or 0))
            expected = round(rate * float(hpl) * int(lpm), 2)
            total = round(total + expected, 2)
            per_group.append(dict(
                group_id=g.group_id,
                label=self.svc.groups.label(g),
                rate=rate,
                hours_per_lesson=float(hpl),
                lessons_per_month=int(lpm),
                expected=expected,
            ))
        return dict(instructor_id=instructor_id, year=year, month=month, expected=total, per_group=per_group)

    def monthly_due(self, instructor_id: int, year: int, month: int) -> dict[str, Any]:
        """Monthly expected gross minus paid amounts for that month."""
        from services.common import month_bounds
        exp = self.monthly_expected_gross(instructor_id, year, month)
        d_from, d_to = month_bounds(f"{year:04d}-{month:02d}")
        paid = round(sum(float(p.net or 0) for p in self.payments(instructor_id, d_from, d_to) if p.status == "paid"), 2)
        remaining = round(max(0.0, exp["expected"] - paid), 2)
        return dict(
            expected=exp["expected"],
            paid=paid,
            remaining=remaining,
            per_group=exp["per_group"],
        )

    def groups_for_instructor(self, instructor_id: int) -> list[dict[str, Any]]:
        led = Ledger(self.repo)
        ins_groups = [
            g for g in led.groups.values()
            if g.instructor_id == instructor_id and getattr(g, "status", "active") != "inactive"
        ]
        out = []
        for g in sorted(ins_groups, key=lambda gr: gr.group_id):
            cycle = getattr(g, "pay_cycle", "monthly") or "monthly"
            has_custom = getattr(g, "instructor_hourly_rate", None) is not None
            r = g.instructor_hourly_rate if has_custom else (
                led.instructors[instructor_id].hourly_rate if instructor_id in led.instructors else 0
            )
            held = [s for s in led.sessions.values() if s.group_id == g.group_id and s.instructor_id == instructor_id and s.status == "held"]
            out.append(dict(
                group_id=g.group_id,
                label=self.svc.groups.label(g),
                cost_center=g.cost_center,
                level=g.level or "",
                schedule=g.schedule or "",
                rate=r,
                custom_rate=g.instructor_hourly_rate if has_custom else None,
                has_custom_rate=has_custom,
                pay_cycle=cycle,
                pay_cycle_label="كل 4 حصص" if cycle == "every_4_lessons" else "شهري",
                hours_per_lesson=getattr(g, "hours_per_lesson", None),
                lessons_per_month=getattr(g, "lessons_per_month", None),
                held_sessions_count=len(held),
            ))
        return out

    def delete(self, instructor_id: int) -> None:
        """Delete an instructor. Guarded: refuses if the instructor has active groups or held sessions."""
        led = Ledger(self.repo)
        ins = led.instructors.get(instructor_id)
        if not ins:
            raise ServiceError("المدرب غير موجود.")
        # Guard: active groups assigned to this instructor (group has active/paused enrollments)
        active_group_ids = {
            e.group_id for e in led.enrollments
            if e.status in ("active", "paused")
        }
        active_groups = [g for g in led.groups.values()
                         if g.instructor_id == instructor_id and g.group_id in active_group_ids]
        if active_groups:
            names = ", ".join(g.cost_center for g in active_groups)
            raise ServiceError(f"لا يمكن حذف المدرب؛ 그는 مسؤول عن مجموعات نشطة: {names}. أزل المجموعات أولاً.")
        # Guard: any sessions held by this instructor
        held_sessions = [s for s in led.sessions.values()
                         if s.instructor_id == instructor_id and s.status == "held"]
        if held_sessions:
            raise ServiceError("لا يمكن حذف المدرب؛ هناك سجلات حصص منفذة مسندة إليه.")
        # Soft-delete: set status to inactive (consistent with no-hard-delete policy)
        self.repo.update(Sheet.INSTRUCTORS, {"instructor_id": instructor_id}, {"status": "inactive"})

    def pending_4_lesson_milestones(self, instructor_id: Optional[int] = None) -> list[dict[str, Any]]:
        led = Ledger(self.repo)
        paid_payments = [p for p in led.instructor_payments if p.status == "paid"]
        milestones = []
        for g in led.groups.values():
            if getattr(g, "pay_cycle", "monthly") != "every_4_lessons":
                continue
            iid = g.instructor_id
            if not iid:
                continue
            if instructor_id and iid != instructor_id:
                continue
            ins = led.instructors.get(iid)
            if not ins:
                continue
            held_sessions = sorted(
                (s for s in led.sessions.values()
                 if s.group_id == g.group_id and s.instructor_id == iid and s.status == "held"),
                key=lambda s: (s.date, s.start_time or time(0), s.session_id)
            )
            unpaid = []
            for s in held_sessions:
                pid = getattr(s, "payment_id", None)
                if pid:
                    if any(p.id == pid and p.status == "paid" for p in paid_payments):
                        continue
                is_covered = any(
                    p.instructor_id == iid and p.status == "paid"
                    and getattr(p, "group_id", None) == g.group_id
                    and p.period_from <= s.date <= p.period_to
                    for p in paid_payments
                )
                if not is_covered:
                    unpaid.append(s)

            if len(unpaid) >= 4:
                num_batches = len(unpaid) // 4
                for b_i in range(num_batches):
                    batch = unpaid[b_i * 4 : (b_i + 1) * 4]
                    amt = round(sum(
                        (s.amount if s.amount is not None else (s.hours or 0) * (s.rate_applied or 0))
                        for s in batch
                    ), 2)
                    hrs = round(sum(s.hours or 0 for s in batch), 2)
                    milestones.append(dict(
                        group_id=g.group_id,
                        group_label=self.svc.groups.label(g),
                        cost_center=g.cost_center,
                        level=g.level or "",
                        instructor_id=iid,
                        instructor_name=ins.name,
                        instructor_phone=ins.phone or "",
                        unpaid_count=len(unpaid),
                        batch_count=4,
                        amount=amt,
                        total_hours=hrs,
                        period_from=batch[0].date,
                        period_to=batch[-1].date,
                        session_ids=[s.session_id for s in batch],
                        sessions_summary=[
                            dict(
                                session_id=s.session_id,
                                date=s.date,
                                start_time=s.start_time,
                                end_time=s.end_time,
                                hours=s.hours or 0,
                                rate=s.rate_applied or 0,
                                amount=s.amount if s.amount is not None else round((s.hours or 0) * (s.rate_applied or 0), 2),
                            )
                            for s in batch
                        ],
                        message=f"حان موعد صرف راتب المدرب «{ins.name}» لمجموعة «{g.cost_center}»: أتم 4 حصص بمبلغ {amt:,.2f} ج.م",
                    ))
        return milestones

    def statement(self, instructor_id: int, d_from: Optional[date] = None, d_to: Optional[date] = None,
                  *, group_id: Optional[int] = None, group_ids: Optional[list[int]] = None,
                  months: Optional[list[str]] = None, session_ids: Optional[list[int]] = None,
                  custom_title: Optional[str] = None, custom_item_label: Optional[str] = None,
                  custom_item_amount: float = 0.0, notes: Optional[str] = None,
                  payment_id: Optional[int] = None) -> dict[str, Any]:
        ins = self.repo.get(Sheet.INSTRUCTORS, instructor_id=instructor_id)
        if not ins:
            raise ServiceError("المدرب غير موجود.")
        led = Ledger(self.repo)
        if payment_id is not None:
            pay_rec = self.repo.get(Sheet.INSTRUCTOR_PAYMENTS, id=payment_id)
            if not pay_rec or pay_rec.instructor_id != instructor_id:
                raise ServiceError("الدفعة غير موجودة.")
            d_from = pay_rec.period_from
            d_to = pay_rec.period_to
            if getattr(pay_rec, "group_id", None) and not group_id and not group_ids:
                group_id = pay_rec.group_id
            linked_sids = [s.session_id for s in self.repo.read(Sheet.SESSIONS) if getattr(s, "payment_id", None) == payment_id]
            if linked_sids and session_ids is None:
                session_ids = linked_sids

        if months and not d_from and not d_to:
            from services.common import month_bounds
            sorted_m = sorted(m for m in months if m)
            if sorted_m:
                d_from = month_bounds(sorted_m[0])[0]
                d_to = month_bounds(sorted_m[-1])[1]
        lo = d_from or today().replace(day=1)
        hi = d_to or today()

        lines = self.sessions_for(
            instructor_id, lo, hi,
            group_id=group_id, group_ids=group_ids,
            months=months, session_ids=session_ids,
        )
        gset = set(group_ids) if group_ids else ({group_id} if group_id else set())
        group_label = ""
        if gset:
            g_names = []
            for gid in sorted(gset):
                g = led.groups.get(gid)
                if g:
                    g_names.append(f"{g.cost_center}{' - ' + g.level if g.level else ''}")
            group_label = " ، ".join(g_names)

        months_label = ""
        if months:
            from services.common import month_label
            months_label = " ، ".join(month_label(m) for m in sorted(months))

        extra_amt = round(float(custom_item_amount or 0.0), 2)
        gross = round(sum(l["amount"] for l in lines) + extra_amt, 2)

        if payment_id is not None:
            pay_rec = self.repo.get(Sheet.INSTRUCTOR_PAYMENTS, id=payment_id)
            bonuses = round(float(getattr(pay_rec, "bonuses", 0) or 0), 2)
            deductions = round(float(getattr(pay_rec, "deductions", 0) or 0), 2)
            paid = round(float(pay_rec.net or 0), 2)
            methods = [pay_rec.method] if pay_rec.method else []
            net_due = round(max(0.0, gross + bonuses - deductions - (pay_rec.previous_paid or 0) - paid), 2)
            if not notes and getattr(pay_rec, "notes", None):
                notes = pay_rec.notes
        elif gset or session_ids is not None or months or custom_item_label:
            pays = [p for p in self.payments(instructor_id, lo, hi) if p.status == "paid"]
            bonuses, deductions = 0.0, 0.0
            paid = 0.0 if (gset or session_ids is not None or custom_item_label) else round(sum(p.net or 0 for p in pays), 2)
            methods = sorted({p.method for p in pays})
            net_due = round(gross + bonuses - deductions - paid, 2)
        else:
            pays = [p for p in self.payments(instructor_id, lo, hi) if p.status == "paid"]
            bonuses, deductions, adj_notes = self._adjustments(led, instructor_id, lo, hi)
            if not notes and adj_notes:
                notes = adj_notes
            paid = round(sum(p.net or 0 for p in pays), 2)
            methods = sorted({p.method for p in pays})
            net_due = round(gross + bonuses - deductions - paid, 2)

        monthly_summary = None
        if not gset and session_ids is None:
            m_info = self.monthly_due(instructor_id, lo.year, lo.month)
            if m_info["per_group"]:
                monthly_summary = m_info

        return dict(
            name=ins.name,
            phone=ins.phone,
            period_from=lo,
            period_to=min(hi, today()),
            lines=lines,
            total_hours=round(sum(l["hours"] for l in lines), 2),
            gross=gross,
            bonuses=bonuses,
            deductions=deductions,
            previous_paid=paid,
            net_due=net_due,
            methods=methods,
            group_label=group_label,
            months_label=months_label,
            custom_title=custom_title or "",
            custom_item_label=(custom_item_label or "").strip(),
            custom_item_amount=extra_amt,
            notes=(notes or "").strip(),
            payment_id=payment_id,
            monthly_summary=monthly_summary,
        )
