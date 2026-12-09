import logging

from src.application.events import ad_event_payload
from src.application.exceptions import AdNotFoundError
from src.application.ports.uow import UnitOfWork
from src.application.ports.usecases import (
    ApplyModerationPort,
    ModerationApplication,
    ModerationOutcome,
)
from src.domain.entities import ModerationApplyResult

logger = logging.getLogger(__name__)


class ApplyModeration(ApplyModerationPort):
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    async def execute(
        self,
        application: ModerationApplication,
    ) -> ModerationOutcome:
        async with self._uow:
            ad = await self._uow.ads.get_by_id_for_update(application.ad_id)
            if ad is None:
                raise AdNotFoundError
            result = ad.apply_moderation(
                application.decision,
                reason=application.reason,
                expected_content_version=application.expected_content_version,
                expected_content_hash=application.expected_content_hash,
            )
            applied = result == ModerationApplyResult.APPLIED
            if applied:
                await self._uow.ads.save(ad)
                await self._uow.outbox.add("ad.moderated", ad_event_payload(ad))
                await self._uow.commit()
        logger.info(
            "moderation applied ad_id=%s check_id=%s result=%s status=%s",
            ad.id,
            application.check_id,
            result.value,
            ad.status.value,
        )
        return ModerationOutcome(
            applied=applied,
            status=ad.status,
            reason=ad.reason,
            result=result,
        )
