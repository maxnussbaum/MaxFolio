"""Effective state for append-only journal reversal chains."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import JournalEntryRecord

REVERSAL_LOOKUP_BATCH_SIZE = 400


class JournalReversalChainError(ValueError):
    """Raised when reversal history forks or contains a cycle."""


def effective_reversal_map(
    session: Session,
    *,
    environment: str,
    entry_ids: list[str],
) -> dict[str, str]:
    """Map entries reversed by an odd-length chain to their final reversal entry."""
    child_by_parent: dict[str, str] = {}
    queried_parent_ids: set[str] = set()
    frontier = sorted(set(entry_ids))
    while frontier:
        parent_ids = [
            entry_id for entry_id in frontier if entry_id not in queried_parent_ids
        ]
        if not parent_ids:
            break
        queried_parent_ids.update(parent_ids)
        next_frontier: set[str] = set()
        for offset in range(0, len(parent_ids), REVERSAL_LOOKUP_BATCH_SIZE):
            parent_id_batch = parent_ids[offset : offset + REVERSAL_LOOKUP_BATCH_SIZE]
            reversals = session.scalars(
                select(JournalEntryRecord).where(
                    JournalEntryRecord.environment == environment,
                    JournalEntryRecord.reverses_entry_id.in_(parent_id_batch),
                )
            ).all()
            for reversal in reversals:
                parent_id = reversal.reverses_entry_id
                if parent_id is None:
                    raise JournalReversalChainError(
                        "journal reversal is missing its source entry"
                    )
                if parent_id in child_by_parent:
                    raise JournalReversalChainError(
                        "journal entry has multiple direct reversals"
                    )
                child_by_parent[parent_id] = reversal.entry_id
                if reversal.entry_id not in queried_parent_ids:
                    next_frontier.add(reversal.entry_id)
        frontier = sorted(next_frontier)

    effective: dict[str, str] = {}
    for entry_id in set(entry_ids):
        current_id = entry_id
        visited: set[str] = set()
        reversal_count = 0
        while current_id in child_by_parent:
            if current_id in visited:
                raise JournalReversalChainError(
                    "journal reversal chain contains a cycle"
                )
            visited.add(current_id)
            current_id = child_by_parent[current_id]
            reversal_count += 1
        if reversal_count % 2 == 1:
            effective[entry_id] = current_id
    return effective
