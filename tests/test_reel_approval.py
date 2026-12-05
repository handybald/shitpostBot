"""Repository tests for atomic pending-only reel approval."""

from datetime import datetime

import pytest

from src.database.models import GeneratedReel
from src.database.repositories import GeneratedReelRepository


def test_approve_if_pending_succeeds_once_for_pending_reel(make_reel, db_session, make_session):
    reel = make_reel()
    reel.status = "pending"
    reel.approved_at = None
    db_session.commit()

    session_a = make_session()
    session_b = make_session()
    repo_a = GeneratedReelRepository(session_a)
    repo_b = GeneratedReelRepository(session_b)

    assert repo_a.approve_if_pending(reel.id) is True

    with make_session() as check_session:
        stored = check_session.get(GeneratedReel, reel.id)
        assert stored.status == "approved"
        assert stored.approved_at is not None
        first_approved_at = stored.approved_at

    assert repo_b.approve_if_pending(reel.id) is False

    with make_session() as check_session:
        stored = check_session.get(GeneratedReel, reel.id)
        assert stored.status == "approved"
        assert stored.approved_at == first_approved_at


@pytest.mark.parametrize("status", ["rejected", "published", "approved"])
def test_approve_if_pending_returns_false_for_non_pending_statuses(
    make_reel, db_session, make_session, status
):
    reel = make_reel()
    reel.status = status
    original_approved_at = datetime(2026, 1, 1, 12, 0, 0) if status == "approved" else None
    reel.approved_at = original_approved_at
    db_session.commit()

    with make_session() as session:
        repo = GeneratedReelRepository(session)
        assert repo.approve_if_pending(reel.id) is False

    with make_session() as check_session:
        stored = check_session.get(GeneratedReel, reel.id)
        assert stored.status == status
        assert stored.approved_at == original_approved_at


def test_approve_if_pending_returns_false_for_missing_reel(db_session):
    repo = GeneratedReelRepository(db_session)
    assert repo.approve_if_pending(999999) is False
