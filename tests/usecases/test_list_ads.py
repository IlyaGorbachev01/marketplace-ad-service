import pytest

from src.application.ports.usecases import ModerationApplication
from src.application.usecases.apply_moderation import ApplyModeration
from src.application.usecases.create_ad import CreateAd
from src.application.usecases.list_ads import ListAds
from src.domain.entities import AdStatus, ModerationDecision
from tests.conftest import (
    FakeAdRepository,
    FakeUnitOfWork,
    FakeUserProfileService,
)

PUBLIC = (AdStatus.ACTIVE,)
MY = (AdStatus.PENDING, AdStatus.ACTIVE, AdStatus.BLOCKED)


async def _seed(uow: FakeUnitOfWork, fake_user_profile: FakeUserProfileService) -> None:
    create = CreateAd(uow, fake_user_profile)
    for user_id, title, price, city in (
        (1, "A", 100, "Москва"),
        (1, "B", 300, "Питер"),
        (2, "C", 200, "Москва"),
    ):
        ad = await create.execute(
            user_id=user_id,
            title=title,
            description="d",
            price=price,
            category="Электроника",
            city=city,
        )
        await ApplyModeration(uow).execute(
            ModerationApplication(
                ad_id=ad.id,
                decision=ModerationDecision.ACTIVE,
                reason=None,
                expected_content_version=ad.content_version,
                expected_content_hash=ad.content_hash,
                check_id=f"check-{ad.id}",
            )
        )


@pytest.mark.asyncio
async def test_list_ads_returns_all_active(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    await _seed(fake_uow, fake_user_profile)

    usecase = ListAds(fake_uow, fake_user_profile)
    views, total = await usecase.execute(
        user_id=None,
        limit=20,
        offset=0,
        statuses=PUBLIC,
    )

    assert total == 3
    assert len(views) == 3


@pytest.mark.asyncio
async def test_list_ads_hides_pending(
    fake_user_profile: FakeUserProfileService,
) -> None:
    uow = FakeUnitOfWork(FakeAdRepository(create_status=AdStatus.PENDING))
    await CreateAd(uow, fake_user_profile).execute(
        user_id=1,
        title="A",
        description="d",
        price=100,
        category="c",
        city="x",
    )

    views, total = await ListAds(uow, fake_user_profile).execute(
        user_id=None,
        limit=20,
        offset=0,
        statuses=PUBLIC,
    )

    assert total == 0
    assert views == []


@pytest.mark.asyncio
async def test_list_ads_pagination(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    await _seed(fake_uow, fake_user_profile)

    usecase = ListAds(fake_uow, fake_user_profile)
    views, total = await usecase.execute(
        user_id=None,
        limit=2,
        offset=0,
        statuses=PUBLIC,
    )

    assert total == 3
    assert len(views) == 2


@pytest.mark.asyncio
async def test_list_my_ads_filter_by_user(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    await _seed(fake_uow, fake_user_profile)

    usecase = ListAds(fake_uow, fake_user_profile)
    views, total = await usecase.execute(
        user_id=1,
        limit=20,
        offset=0,
        statuses=MY,
    )

    assert total == 2
    assert all(v.ad.user_id == 1 for v in views)
    assert all(v.user_name == "Alice" for v in views)
