from src.application.events import ad_event_payload
from src.application.exceptions import AdNotFoundError, ForbiddenError
from src.application.ports.uow import UnitOfWork
from src.application.ports.usecases import UpdateAdPort
from src.application.ports.user_profile import UserProfileService
from src.application.services.moderation_wait import wait_for_moderation
from src.domain.entities import Ad, AdStatus


class UpdateAd(UpdateAdPort):
    def __init__(
        self,
        uow: UnitOfWork,
        user_profile: UserProfileService,
        *,
        wait_seconds: float = 0.0,
        poll_seconds: float = 0.25,
    ) -> None:
        self._uow = uow
        self._user_profile = user_profile
        self._wait_seconds = wait_seconds
        self._poll_seconds = poll_seconds

    async def execute(
        self,
        ad_id: int,
        user_id: int,
        title: str | None,
        description: str | None,
        price: int | None,
        category: str | None,
        city: str | None,
    ) -> Ad:
        user = await self._user_profile.user(user_id)
        if user is None or user.deleted:
            raise ForbiddenError("Account deleted")
        async with self._uow:
            ad = await self._uow.ads.get_by_id_for_update(ad_id)
            if ad is None or ad.status == AdStatus.ARCHIVED:
                raise AdNotFoundError
            if ad.user_id != user_id:
                raise ForbiddenError
            changed = ad.edit(
                title=title if title is not None else ad.title,
                description=description if description is not None else ad.description,
                price=price if price is not None else ad.price,
                category=category if category is not None else ad.category,
                city=city if city is not None else ad.city,
            )
            if changed:
                await self._uow.ads.save(ad)
                await self._uow.outbox.add("ad.updated", ad_event_payload(ad))
                await self._uow.commit()
        if changed:
            moderated = await wait_for_moderation(
                self._uow,
                ad.id,
                wait_seconds=self._wait_seconds,
                poll_seconds=self._poll_seconds,
            )
            return moderated or ad
        return ad
