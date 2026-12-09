import pytest

from src.application.ports.usecases import ModerationApplication
from src.application.services.outbox_relay import _message_key
from src.application.usecases.apply_moderation import ApplyModeration
from src.application.usecases.archive_user_ads import ArchiveUserAds
from src.application.usecases.create_ad import CreateAd
from src.domain.entities import AdStatus, ModerationApplyResult, ModerationDecision
from tests.conftest import FakeUnitOfWork, FakeUserProfileService


@pytest.mark.asyncio
async def test_apply_moderation_blocks_pending_ad(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad = await CreateAd(fake_uow, fake_user_profile).execute(
        user_id=1,
        title="T",
        description="d",
        price=100,
        category="c",
        city="x",
    )

    outcome = await ApplyModeration(fake_uow).execute(
        ModerationApplication(
            ad_id=ad.id,
            decision=ModerationDecision.BLOCKED,
            reason="мошенничество",
            expected_content_version=ad.content_version,
            expected_content_hash=ad.content_hash,
            check_id="check-1",
        )
    )

    assert outcome.applied is True
    assert outcome.result == ModerationApplyResult.APPLIED
    assert outcome.status == AdStatus.BLOCKED
    stored = await fake_uow.ads.get_by_id(ad.id)
    assert stored is not None
    assert stored.status == AdStatus.BLOCKED
    moderated_events = [
        m for m in fake_uow.outbox.messages if m.event_type == "ad.moderated"
    ]
    assert len(moderated_events) == 1
    assert moderated_events[0].payload["ad_id"] == ad.id
    assert moderated_events[0].payload["status"] == "blocked"


@pytest.mark.asyncio
async def test_apply_moderation_stale_version_conflicts(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad = await CreateAd(fake_uow, fake_user_profile).execute(
        user_id=1,
        title="T",
        description="d",
        price=100,
        category="c",
        city="x",
    )

    from src.domain.exceptions import StaleModerationResultError

    with pytest.raises(StaleModerationResultError):
        await ApplyModeration(fake_uow).execute(
            ModerationApplication(
                ad_id=ad.id,
                decision=ModerationDecision.ACTIVE,
                reason=None,
                expected_content_version=ad.content_version + 1,
                expected_content_hash=ad.content_hash,
                check_id="check-2",
            )
        )


@pytest.mark.asyncio
async def test_apply_moderation_idempotent_for_blocked(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad = await CreateAd(fake_uow, fake_user_profile).execute(
        user_id=1,
        title="T",
        description="d",
        price=100,
        category="c",
        city="x",
    )
    await ApplyModeration(fake_uow).execute(
        ModerationApplication(
            ad_id=ad.id,
            decision=ModerationDecision.BLOCKED,
            reason="мошенничество",
            expected_content_version=ad.content_version,
            expected_content_hash=ad.content_hash,
            check_id="check-3",
        )
    )
    fake_uow.committed = False
    moderated_before = len(
        [m for m in fake_uow.outbox.messages if m.event_type == "ad.moderated"]
    )

    outcome = await ApplyModeration(fake_uow).execute(
        ModerationApplication(
            ad_id=ad.id,
            decision=ModerationDecision.BLOCKED,
            reason="мошенничество",
            expected_content_version=ad.content_version,
            expected_content_hash=ad.content_hash,
            check_id="check-4",
        )
    )

    assert outcome.applied is False
    assert outcome.result == ModerationApplyResult.ALREADY_BLOCKED
    assert not fake_uow.committed
    moderated_after = [
        m for m in fake_uow.outbox.messages if m.event_type == "ad.moderated"
    ]
    assert len(moderated_after) == moderated_before


def test_message_key_derives_ad_id() -> None:
    assert _message_key({"ad_id": 42}) == "42"
    assert _message_key({"event": "x"}) is None


@pytest.mark.asyncio
async def test_archive_user_ads(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad = await CreateAd(fake_uow, fake_user_profile).execute(
        user_id=1,
        title="T",
        description="d",
        price=100,
        category="c",
        city="x",
    )
    ad2 = await CreateAd(fake_uow, fake_user_profile).execute(
        user_id=1,
        title="T2",
        description="d",
        price=100,
        category="c",
        city="x",
    )

    archived = await ArchiveUserAds(fake_uow).execute(1)

    assert archived == 2
    archived_ad = await fake_uow.ads.get_by_id(ad.id)
    archived_ad2 = await fake_uow.ads.get_by_id(ad2.id)
    assert archived_ad is not None and archived_ad.status == AdStatus.ARCHIVED
    assert archived_ad2 is not None and archived_ad2.status == AdStatus.ARCHIVED
    deleted_events = [
        m for m in fake_uow.outbox.messages if m.event_type == "ad.deleted"
    ]
    assert len(deleted_events) == 2
    assert fake_uow.committed
