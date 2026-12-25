"""Wires the core objects together once at startup."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import config
from core.audit import AuditService
from core.auth import AuthService, Session, _browser_session_key, _client_sessions, current_session
from core.excel_repo import ExcelRepository


@dataclass
class AppContext:
    repo: ExcelRepository
    audit: AuditService
    _session: Session          # default/fallback session (native mode & unit tests)
    auth: AuthService
    nav: dict = field(default_factory=dict)   # one-shot hand-over between pages (e.g. chosen student)
    svc: Any = None                      # services.registry.Services (set in build_context)

    @property
    def session(self) -> Session:
        """Per-browser-session when NiceGUI user storage is active,
        otherwise the default/fallback session (keeps unit tests working)."""
        key = _browser_session_key()
        if key is not None and key in _client_sessions:
            return _client_sessions[key]
        return self._session


def build_context() -> AppContext:
    default_session = Session()
    # current_user / audit user resolve to the current client's session so that
    # browser/server mode never attributes an action to the wrong user (fix A3).
    repo = ExcelRepository(config.DB_PATH, config.BACKUP_DIR,
                           current_user=lambda: current_session().username)
    repo.ensure_workbook()
    audit = AuditService(repo, lambda: current_session().username)
    from services.registry import Services      # local import: services -> core, never the reverse
    auth = AuthService(repo, audit, current_session)   # per-client session getter
    return AppContext(repo, audit, default_session, auth,
                      svc=Services(repo, lambda: current_session().username))
