import pytest

from src.application.exceptions import AdNotFoundError
from src.application.ports.usecases import ModerationApplication
from src.application.usecases.apply_moderation import ApplyModeration
from src.application.usecases.create_ad import CreateAd
from src.application.usecases.delete_ad import DeleteAd
from src.application.usecases.increment_ad_views import IncrementAdViews
from src.domain.entities import AdStatus, ModerationDecision
from tests.conftest import (
    FakeAdRepository,
    FakeUnitOfWork,
    FakeUserProfileService,
)


async def _create_active_ad(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> int:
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
            decision=ModerationDecision.ACTIVE,
            reason=None,
            expected_content_version=ad.content_version,
            expected_content_hash=ad.content_hash,
            check_id="check-1",
        )
    )
    return ad.id


@pytest.mark.asyncio
async def test_increment_ad_views(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad_id = await _create_active_ad(fake_uow, fake_user_profile)
    usecase = IncrementAdViews(fake_uow)

    ad = await usecase.execute(ad_id)

    assert ad.views == 1
    assert fake_uow.committed

    ad = await usecase.execute(ad_id)
    assert ad.views == 2


@pytest.mark.asyncio
async def test_increment_ad_views_not_found(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    fake_uow.committed = False
    usecase = IncrementAdViews(fake_uow)

    with pytest.raises(AdNotFoundError):
        await usecase.execute(999)

    assert not fake_uow.committed


@pytest.mark.asyncio
async def test_increment_ad_views_pending(
    fake_user_profile: FakeUserProfileService,
) -> None:
    uow = FakeUnitOfWork(FakeAdRepository(create_status=AdStatus.PENDING))
    ad = await CreateAd(uow, fake_user_profile).execute(
        user_id=1,
        title="T",
        description="d",
        price=100,
        category="c",
        city="x",
    )
    uow.committed = False

    with pytest.raises(AdNotFoundError):
        await IncrementAdViews(uow).execute(ad.id)

    assert not uow.committed


@pytest.mark.asyncio
async def test_increment_ad_views_archived(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    ad_id = await _create_active_ad(fake_uow, fake_user_profile)
    await DeleteAd(fake_uow, fake_user_profile).execute(ad_id=ad_id, user_id=1)
    fake_uow.committed = False

    usecase = IncrementAdViews(fake_uow)
    with pytest.raises(AdNotFoundError):
        await usecase.execute(ad_id)

    assert not fake_uow.committed
    archived = await fake_uow.ads.get_by_id(ad_id)
    assert archived is not None
    assert archived.views == 0
