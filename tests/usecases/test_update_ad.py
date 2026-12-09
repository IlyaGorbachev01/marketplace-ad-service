import pytest

from src.application.exceptions import AdNotFoundError, ForbiddenError
from src.application.usecases.create_ad import CreateAd
from src.application.usecases.update_ad import UpdateAd
from src.domain.entities import AdStatus
from tests.conftest import FakeUnitOfWork, FakeUserProfileService


async def _create(
    uow: FakeUnitOfWork, fake_user_profile: FakeUserProfileService
) -> int:
    ad = await CreateAd(uow, fake_user_profile).execute(
        user_id=1,
        title="Old",
        description="d",
        price=100,
        category="c",
        city="x",
    )
    return ad.id


@pytest.mark.asyncio
async def test_update_ad_by_author_bumps_version(
    fake_uow: FakeUnitOfWork, fake_user_profile: FakeUserProfileService
) -> None:
    ad_id = await _create(fake_uow, fake_user_profile)

    update = UpdateAd(fake_uow, fake_user_profile)
    updated = await update.execute(
        ad_id=ad_id,
        user_id=1,
        title="New",
        description=None,
        price=200,
        category=None,
        city=None,
    )

    assert updated.title == "New"
    assert updated.price == 200
    assert updated.description == "d"
    assert updated.content_version == 2
    assert updated.status == AdStatus.PENDING

    update_events = [
        m for m in fake_uow.outbox.messages if m.event_type == "ad.updated"
    ]
    assert len(update_events) == 1
    assert update_events[0].payload["ad_id"] == ad_id
    assert update_events[0].payload["content_version"] == 2
    assert update_events[0].payload["content_hash"] == updated.content_hash


@pytest.mark.asyncio
async def test_update_without_content_changes_keeps_version(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad_id = await _create(fake_uow, fake_user_profile)
    before = await fake_uow.ads.get_by_id(ad_id)
    assert before is not None
    fake_uow.committed = False

    update = UpdateAd(fake_uow, fake_user_profile)
    updated = await update.execute(
        ad_id=ad_id,
        user_id=1,
        title=before.title,
        description=None,
        price=before.price,
        category=None,
        city=None,
    )

    assert updated.content_version == 1
    assert updated.content_hash == before.content_hash
    assert updated.updated_at == before.updated_at
    assert all(m.event_type != "ad.updated" for m in fake_uow.outbox.messages)
    assert not fake_uow.committed


@pytest.mark.asyncio
async def test_update_ad_not_found(
    fake_uow: FakeUnitOfWork, fake_user_profile: FakeUserProfileService
) -> None:
    update = UpdateAd(fake_uow, fake_user_profile)

    with pytest.raises(AdNotFoundError):
        await update.execute(
            ad_id=999,
            user_id=1,
            title="x",
            description=None,
            price=None,
            category=None,
            city=None,
        )


@pytest.mark.asyncio
async def test_update_ad_by_other_user_forbidden(
    fake_uow: FakeUnitOfWork, fake_user_profile: FakeUserProfileService
) -> None:
    ad_id = await _create(fake_uow, fake_user_profile)

    update = UpdateAd(fake_uow, fake_user_profile)

    with pytest.raises(ForbiddenError):
        await update.execute(
            ad_id=ad_id,
            user_id=2,
            title="hijack",
            description=None,
            price=None,
            category=None,
            city=None,
        )

    assert all(m.event_type != "ad.updated" for m in fake_uow.outbox.messages)
