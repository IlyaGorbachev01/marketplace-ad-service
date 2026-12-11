import asyncio
from dataclasses import replace

import pytest

from src.application.usecases.create_ad import CreateAd
from src.domain.entities import AdStatus
from tests.conftest import (
    FakeAdRepository,
    FakeUnitOfWork,
    FakeUserProfileService,
)


@pytest.mark.asyncio
async def test_create_ad_persists_and_writes_outbox(
    fake_uow: FakeUnitOfWork,
    fake_user_profile: FakeUserProfileService,
) -> None:
    usecase = CreateAd(fake_uow, fake_user_profile)

    ad = await usecase.execute(
        user_id=1,
        title="MacBook Pro",
        description="16 inch",
        price=120000,
        category="Электроника",
        city="Москва",
    )

    assert ad.id == 1
    assert ad.user_id == 1
    assert ad.status == AdStatus.ACTIVE
    assert ad.content_version == 1
    assert ad.reason is None
    assert ad.moderated_at is None
    assert len(ad.content_hash) == 64
    assert fake_uow.committed

    assert len(fake_uow.outbox.messages) == 1
    message = fake_uow.outbox.messages[0]
    assert message.event_type == "ad.created"
    assert message.payload["ad_id"] == 1
    assert message.payload["user_id"] == 1
    assert message.payload["content_version"] == 1
    assert message.payload["content_hash"] == ad.content_hash
    assert message.payload["status"] == "active"
    assert message.payload["event_id"]


@pytest.mark.asyncio
async def test_create_ad_waits_for_moderation_result(
    fake_user_profile: FakeUserProfileService,
) -> None:
    fake_uow = FakeUnitOfWork(FakeAdRepository(create_status=AdStatus.PENDING))

    async def activate() -> None:
        await asyncio.sleep(0.05)
        current = await fake_uow.ads.get_by_id(1)
        assert current is not None
        await fake_uow.ads.save(replace(current, status=AdStatus.ACTIVE))

    task = asyncio.create_task(activate())
    usecase = CreateAd(
        fake_uow,
        fake_user_profile,
        wait_seconds=1.0,
        poll_seconds=0.01,
    )

    ad = await usecase.execute(
        user_id=1,
        title="MacBook Pro",
        description="16 inch",
        price=120000,
        category="Электроника",
        city="Москва",
    )
    await task

    assert ad.status == AdStatus.ACTIVE
