"""Lightweight local JSON persistence for AI Drafts and human Approvals.

Keeps raw CSVs completely untouched while allowing drafts and approvals to
survive server restarts and page refreshes.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from backend.config import settings
from backend.models.ai import AiDraftRecord, GasLevelsPayload, PrepBriefPayload


class DraftStore:
    """Thread-safe-enough local JSON store for single-laptop prototype usage."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = Path(path) if path is not None else settings.draft_store_path

    def _read_all(self) -> list[dict]:
        if not self._path.exists():
            return []
        try:
            content = self._path.read_text(encoding="utf-8")
            data = json.loads(content)
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _write_all(self, records: list[dict]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            json.dumps(records, indent=2, default=str),
            encoding="utf-8",
        )

    def save_draft(self, draft: AiDraftRecord) -> AiDraftRecord:
        records = self._read_all()
        payload = draft.model_dump(mode="json")
        # Replace if same draft_id exists, otherwise prepend newest first
        records = [r for r in records if r.get("draft_id") != draft.draft_id]
        records.insert(0, payload)
        self._write_all(records)
        return draft

    def list_drafts(self, coachee_id: Optional[str] = None) -> list[AiDraftRecord]:
        records = self._read_all()
        parsed = [AiDraftRecord.model_validate(r) for r in records]
        if coachee_id:
            parsed = [d for d in parsed if d.coachee_id == coachee_id]
        return parsed

    def get_draft(self, draft_id: str) -> Optional[AiDraftRecord]:
        for record in self._read_all():
            if record.get("draft_id") == draft_id:
                return AiDraftRecord.model_validate(record)
        return None

    def approve_draft(
        self,
        draft_id: str,
        approved_by: str,
        gas_levels: Optional[GasLevelsPayload] = None,
        prep_brief: Optional[PrepBriefPayload] = None,
    ) -> Optional[AiDraftRecord]:
        existing = self.get_draft(draft_id)
        if existing is None:
            return None

        edited = False
        updated_gas = existing.gas_levels
        updated_brief = existing.prep_brief
        if gas_levels is not None and gas_levels != existing.gas_levels:
            updated_gas = gas_levels
            edited = True
        if prep_brief is not None and prep_brief != existing.prep_brief:
            updated_brief = prep_brief
            edited = True

        approved = existing.model_copy(
            update={
                "status": "Approved",
                "approved_by": approved_by.strip(),
                "approved_at": datetime.now(timezone.utc),
                "gas_levels": updated_gas,
                "prep_brief": updated_brief,
                "edited_by_human": existing.edited_by_human or edited,
            }
        )
        return self.save_draft(approved)
