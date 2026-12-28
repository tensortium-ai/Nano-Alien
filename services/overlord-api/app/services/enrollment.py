"""Shared enrollment result types and rejection signal.

Device enrollment must use the proof-of-possession workflow in
`device_challenges.py`. The former invitation-only node-creation primitive
was removed because it allowed internal callers to bypass device proof.
"""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


class EnrollmentRejected(Exception):
    """Raised when an invitation or proof cannot be consumed; non-specific."""


@dataclass(frozen=True)
class PendingEnrollment:
    node_id: UUID
    submitted_at: datetime
