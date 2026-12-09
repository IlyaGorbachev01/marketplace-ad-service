import logging

from src.application.events import ad_event_payload
from src.application.ports.uow import UnitOfWork
from src.application.ports.usecases import ArchiveUserAdsPort

logger = logging.getLogger(__name__)


class ArchiveUserAds(ArchiveUserAdsPort):
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    async def execute(self, user_id: int) -> int:
        async with self._uow:
            ads = await self._uow.ads.list_non_archived_by_user_for_update(user_id)
            for ad in ads:
                ad.archive()
                await self._uow.ads.save(ad)
                await self._uow.outbox.add("ad.deleted", ad_event_payload(ad))
            if ads:
                await self._uow.commit()
        logger.warning("archived %s ads for user_id=%s", len(ads), user_id)
        return len(ads)
