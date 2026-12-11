import asyncio
from dataclasses import replace
from time import monotonic

from src.application.services.moderation_wait import wait_for_moderation
from src.domain.entities import AdStatus
from tests.conftest import FakeAdRepository, FakeUnitOfWork


async def _create_pending(repo: FakeAdRepository):
    ad = await repo.create(
        user_id=1,
        title="Pending",
        description="d",
        price=100,
        category="c",
        city="x",
    )
    pending = replace(ad, status=AdStatus.PENDING)
    await repo.save(pending)
    return pending


async def test_wait_returns_status_after_moderation(
    fake_uow: FakeUnitOfWork,
    fake_ad_repo: FakeAdRepository,
) -> None:
    ad = await _create_pending(fake_ad_repo)

    async def activate() -> None:
        await asyncio.sleep(0.05)
        current = await fake_ad_repo.get_by_id(ad.id)
        assert current is not None
        await fake_ad_repo.save(replace(current, status=AdStatus.ACTIVE))

    task = asyncio.create_task(activate())
    waited = await wait_for_moderation(
        fake_uow,
        ad.id,
        wait_seconds=1.0,
        poll_seconds=0.01,
    )
    await task

    assert waited is not None
    assert waited.status == AdStatus.ACTIVE


async def test_wait_returns_pending_after_timeout(
    fake_uow: FakeUnitOfWork,
    fake_ad_repo: FakeAdRepository,
) -> None:
    ad = await _create_pending(fake_ad_repo)

    started = monotonic()
    waited = await wait_for_moderation(
        fake_uow,
        ad.id,
        wait_seconds=0.05,
        poll_seconds=0.01,
    )

    assert waited is not None
    assert waited.status == AdStatus.PENDING
    assert monotonic() - started >= 0.04


async def test_wait_is_disabled_for_zero_timeout(
    fake_uow: FakeUnitOfWork,
    fake_ad_repo: FakeAdRepository,
) -> None:
    ad = await _create_pending(fake_ad_repo)

    waited = await wait_for_moderation(
        fake_uow,
        ad.id,
        wait_seconds=0,
    )

    assert waited is None
