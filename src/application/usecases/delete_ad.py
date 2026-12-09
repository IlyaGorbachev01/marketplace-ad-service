from src.application.events import ad_event_payload
from src.application.exceptions import AdNotFoundError, ForbiddenError
from src.application.ports.uow import UnitOfWork
from src.application.ports.usecases import DeleteAdPort
from src.application.ports.user_profile import UserProfileService
from src.domain.entities import AdStatus


class DeleteAd(DeleteAdPort):
    def __init__(
        self,
        uow: UnitOfWork,
        user_profile: UserProfileService,
    ) -> None:
        self._uow = uow
        self._user_profile = user_profile

    async def execute(self, ad_id: int, user_id: int) -> None:
        user = await self._user_profile.user(user_id)
        if user is None or user.deleted:
            raise ForbiddenError("Account deleted")
        async with self._uow:
            ad = await self._uow.ads.get_by_id_for_update(ad_id)
            if ad is None or ad.status == AdStatus.ARCHIVED:
                raise AdNotFoundError
            if ad.user_id != user_id:
                raise ForbiddenError
            ad.archive()
            await self._uow.ads.save(ad)
            await self._uow.outbox.add("ad.deleted", ad_event_payload(ad))
            await self._uow.commit()
