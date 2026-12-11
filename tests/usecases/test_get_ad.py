import pytest

from src.application.exceptions import AdNotFoundError
from src.application.ports.usecases import ModerationApplication
from src.application.usecases.apply_moderation import ApplyModeration
from src.application.usecases.create_ad import CreateAd
from src.application.usecases.delete_ad import DeleteAd
from src.application.usecases.get_ad import GetAd
from src.domain.entities import AdStatus, ModerationDecision
from tests.conftest import (
    FakeAdRepository,
    FakeUnitOfWork,
    FakeUserProfileService,
)


async def _create(
    uow: FakeUnitOfWork, fake_user_profile: FakeUserProfileService
) -> int:
    ad = await CreateAd(uow, fake_user_profile).execute(
        user_id=1,
        title="T",
        description="d",
        price=100,
        category="c",
        city="x",
    )
    return ad.id


async def _activate(uow: FakeUnitOfWork, ad_id: int) -> None:
    ad = await uow.ads.get_by_id(ad_id)
    assert ad is not None
    await ApplyModeration(uow).execute(
        ModerationApplication(
            ad_id=ad_id,
            decision=ModerationDecision.ACTIVE,
            reason=None,
            expected_content_version=ad.content_version,
            expected_content_hash=ad.content_hash,
            check_id="check-1",
        )
    )


@pytest.mark.asyncio
async def test_get_active_ad_increments_views_for_visitor(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad_id = await _create(fake_uow, fake_user_profile)
    await _activate(fake_uow, ad_id)

    get = GetAd(fake_uow, fake_user_profile)
    view = await get.execute(ad_id, viewer_id=2)

    assert view.ad.id == ad_id
    assert view.ad.title == "T"
    assert view.ad.views == 1
    assert view.user_name == "Alice"


@pytest.mark.asyncio
async def test_get_active_ad_does_not_increment_owner_views(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad_id = await _create(fake_uow, fake_user_profile)
    await _activate(fake_uow, ad_id)

    view = await GetAd(fake_uow, fake_user_profile).execute(ad_id, viewer_id=1)

    assert view.ad.views == 0


@pytest.mark.asyncio
async def test_pending_ad_is_visible_only_to_owner(
    fake_user_profile: FakeUserProfileService,
) -> None:
    uow = FakeUnitOfWork(FakeAdRepository(create_status=AdStatus.PENDING))
    ad_id = await _create(uow, fake_user_profile)
    get = GetAd(uow, fake_user_profile)

    with pytest.raises(AdNotFoundError):
        await get.execute(ad_id)

    with pytest.raises(AdNotFoundError):
        await get.execute(ad_id, viewer_id=2)

    view = await get.execute(ad_id, viewer_id=1)
    assert view.ad.views == 0


@pytest.mark.asyncio
async def test_archived_ad_is_hidden_from_owner(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad_id = await _create(fake_uow, fake_user_profile)
    await DeleteAd(fake_uow, fake_user_profile).execute(ad_id=ad_id, user_id=1)

    with pytest.raises(AdNotFoundError):
        await GetAd(fake_uow, fake_user_profile).execute(ad_id, viewer_id=1)


@pytest.mark.asyncio
async def test_get_ad_not_found(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    get = GetAd(fake_uow, fake_user_profile)

    with pytest.raises(AdNotFoundError):
        await get.execute(999)
