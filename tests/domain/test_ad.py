from datetime import UTC, datetime

import pytest

from src.domain.content import compute_content_hash
from src.domain.entities import (
    Ad,
    AdStatus,
    ModerationApplyResult,
    ModerationDecision,
)
from src.domain.exceptions import (
    AdAlreadyArchivedError,
    AdArchivedError,
    AdNotActiveError,
    InvalidAdError,
    StaleModerationResultError,
)

CONTENT = {
    "title": "T",
    "description": "d",
    "price": 100,
    "category": "c",
    "city": "x",
}


def _make_ad(**overrides) -> Ad:
    now = datetime.now(UTC)
    content = {**CONTENT}
    for key in CONTENT:
        if key in overrides:
            content[key] = overrides.pop(key)
    defaults = dict(
        id=1,
        user_id=1,
        **content,
        status=AdStatus.ACTIVE,
        views=0,
        content_version=1,
        content_hash=compute_content_hash(**content),
        reason=None,
        moderated_at=None,
        created_at=now,
        updated_at=now,
    )
    defaults.update(overrides)
    return Ad(**defaults)


def _apply(ad: Ad, decision: ModerationDecision, *, reason: str | None = None):
    return ad.apply_moderation(
        decision,
        reason=reason,
        expected_content_version=ad.content_version,
        expected_content_hash=ad.content_hash,
    )


def test_construct_rejects_empty_title() -> None:
    with pytest.raises(InvalidAdError):
        _make_ad(title="   ")


def test_construct_rejects_negative_price() -> None:
    with pytest.raises(InvalidAdError):
        _make_ad(price=-1)


def test_construct_rejects_invalid_version_and_hash() -> None:
    with pytest.raises(InvalidAdError):
        _make_ad(content_version=0)
    with pytest.raises(InvalidAdError):
        _make_ad(content_hash="not-a-hash")


def test_construct_rejects_blocked_without_reason() -> None:
    with pytest.raises(InvalidAdError):
        _make_ad(status=AdStatus.BLOCKED)


def test_construct_rejects_reason_for_non_blocked() -> None:
    with pytest.raises(InvalidAdError):
        _make_ad(status=AdStatus.ACTIVE, reason="unexpected")


def test_edit_updates_fields_and_bumps_content_version() -> None:
    ad = _make_ad()
    before = ad.updated_at

    changed = ad.edit(
        title="New",
        description="d2",
        price=200,
        category="c2",
        city="x2",
    )

    assert changed is True
    assert ad.title == "New"
    assert ad.price == 200
    assert ad.content_version == 2
    assert ad.content_hash == compute_content_hash(
        title="New",
        description="d2",
        price=200,
        category="c2",
        city="x2",
    )
    assert ad.status == AdStatus.PENDING
    assert ad.reason is None
    assert ad.moderated_at is None
    assert ad.updated_at >= before


def test_edit_without_changes_keeps_version_and_status() -> None:
    ad = _make_ad(status=AdStatus.BLOCKED, reason="мошенничество")
    before = ad.updated_at

    changed = ad.edit(**CONTENT)

    assert changed is False
    assert ad.status == AdStatus.BLOCKED
    assert ad.reason == "мошенничество"
    assert ad.content_version == 1
    assert ad.updated_at == before


def test_edit_blocked_ad_returns_it_to_pending() -> None:
    ad = _make_ad(status=AdStatus.BLOCKED, reason="мошенничество")
    ad.edit(**{**CONTENT, "price": 101})

    assert ad.status == AdStatus.PENDING
    assert ad.reason is None
    assert ad.content_version == 2


def test_edit_rejects_invalid_values() -> None:
    ad = _make_ad()
    with pytest.raises(InvalidAdError):
        ad.edit(
            title="t",
            description="d",
            price=-10,
            category="c",
            city="x",
        )


def test_edit_on_archived_raises() -> None:
    ad = _make_ad(status=AdStatus.ARCHIVED)
    with pytest.raises(AdAlreadyArchivedError):
        ad.edit(**{**CONTENT, "price": 1})


def test_apply_active_to_pending() -> None:
    ad = _make_ad(status=AdStatus.PENDING)

    result = _apply(ad, ModerationDecision.ACTIVE)

    assert result == ModerationApplyResult.APPLIED
    assert ad.status == AdStatus.ACTIVE
    assert ad.reason is None
    assert ad.moderated_at is not None


def test_apply_blocked_to_pending_requires_reason() -> None:
    ad = _make_ad(status=AdStatus.PENDING)

    with pytest.raises(InvalidAdError):
        _apply(ad, ModerationDecision.BLOCKED)

    result = _apply(ad, ModerationDecision.BLOCKED, reason="мошенничество")

    assert result == ModerationApplyResult.APPLIED
    assert ad.status == AdStatus.BLOCKED
    assert ad.reason == "мошенничество"


def test_apply_same_decision_is_idempotent() -> None:
    active = _make_ad(status=AdStatus.ACTIVE)
    assert (
        _apply(active, ModerationDecision.ACTIVE)
        == ModerationApplyResult.ALREADY_ACTIVE
    )

    blocked = _make_ad(status=AdStatus.BLOCKED, reason="мошенничество")
    assert (
        _apply(blocked, ModerationDecision.BLOCKED, reason="другая причина")
        == ModerationApplyResult.ALREADY_BLOCKED
    )
    assert blocked.reason == "мошенничество"


def test_apply_active_to_active_is_noop() -> None:
    ad = _make_ad(status=AdStatus.ACTIVE)
    moderated_at = ad.moderated_at

    result = _apply(ad, ModerationDecision.ACTIVE)

    assert result == ModerationApplyResult.ALREADY_ACTIVE
    assert ad.status == AdStatus.ACTIVE
    assert ad.moderated_at == moderated_at


def test_apply_blocked_to_active_blocks() -> None:
    ad = _make_ad(status=AdStatus.ACTIVE)

    result = _apply(ad, ModerationDecision.BLOCKED, reason="мошенничество")

    assert result == ModerationApplyResult.APPLIED
    assert ad.status == AdStatus.BLOCKED
    assert ad.reason == "мошенничество"


def test_apply_active_to_blocked_requires_edit() -> None:
    ad = _make_ad(status=AdStatus.BLOCKED, reason="мошенничество")

    result = _apply(ad, ModerationDecision.ACTIVE)

    assert result == ModerationApplyResult.BLOCKED_REQUIRES_EDIT
    assert ad.status == AdStatus.BLOCKED
    assert ad.reason == "мошенничество"


def test_apply_stale_result_is_rejected() -> None:
    ad = _make_ad(status=AdStatus.PENDING)

    with pytest.raises(StaleModerationResultError):
        ad.apply_moderation(
            ModerationDecision.ACTIVE,
            reason=None,
            expected_content_version=ad.content_version + 1,
            expected_content_hash=ad.content_hash,
        )

    with pytest.raises(StaleModerationResultError):
        ad.apply_moderation(
            ModerationDecision.ACTIVE,
            reason=None,
            expected_content_version=ad.content_version,
            expected_content_hash="0" * 64,
        )


def test_apply_to_archived_is_rejected_before_version_check() -> None:
    ad = _make_ad(status=AdStatus.ARCHIVED)

    with pytest.raises(AdArchivedError):
        ad.apply_moderation(
            ModerationDecision.ACTIVE,
            reason=None,
            expected_content_version=999,
            expected_content_hash="0" * 64,
        )


def test_archive_clears_reason_and_preserves_moderated_at() -> None:
    ad = _make_ad(status=AdStatus.BLOCKED, reason="мошенничество")
    moderated_at = datetime(2026, 1, 1, tzinfo=UTC)
    ad.moderated_at = moderated_at

    ad.archive()

    assert ad.status == AdStatus.ARCHIVED
    assert ad.reason is None
    assert ad.moderated_at == moderated_at


def test_archive_already_archived_raises() -> None:
    ad = _make_ad(status=AdStatus.ARCHIVED)
    with pytest.raises(AdAlreadyArchivedError):
        ad.archive()


def test_increment_views_bumps_counter_only_for_active() -> None:
    ad = _make_ad()
    ad.increment_views()
    assert ad.views == 1

    pending = _make_ad(status=AdStatus.PENDING)
    with pytest.raises(AdNotActiveError):
        pending.increment_views()


def test_increment_views_on_archived_raises() -> None:
    ad = _make_ad(status=AdStatus.ARCHIVED)
    with pytest.raises(AdAlreadyArchivedError):
        ad.increment_views()
