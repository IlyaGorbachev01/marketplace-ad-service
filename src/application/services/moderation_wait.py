import asyncio

from src.application.ports.uow import UnitOfWork
from src.domain.entities import Ad, AdStatus


async def wait_for_moderation(
    uow: UnitOfWork,
    ad_id: int,
    *,
    wait_seconds: float,
    poll_seconds: float = 0.25,
) -> Ad | None:
    """Ждёт, пока асинхронная модерация изменит статус объявления.

    Используется в HTTP-запросах создания и редактирования, чтобы клиент
    получал итоговый статус без отдельного polling-контракта. Если проверка
    не завершилась за отведённое время, возвращается текущее `pending`.
    """
    if wait_seconds <= 0:
        return None
    loop = asyncio.get_running_loop()
    deadline = loop.time() + wait_seconds
    while True:
        async with uow:
            ad = await uow.ads.get_by_id(ad_id)
        if ad is None or ad.status != AdStatus.PENDING:
            return ad
        remaining = deadline - loop.time()
        if remaining <= 0:
            return ad
        await asyncio.sleep(min(max(poll_seconds, 0.01), remaining))
