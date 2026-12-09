from src.application.events import ad_event_payload
from src.application.exceptions import ForbiddenError
from src.application.ports.uow import UnitOfWork
from src.application.ports.usecases import CreateAdPort
from src.application.ports.user_profile import UserProfileService
from src.domain.entities import Ad


class CreateAd(CreateAdPort):
    def __init__(
        self,
        uow: UnitOfWork,
        user_profile: UserProfileService,
    ) -> None:
        self._uow = uow
        self._user_profile = user_profile

    async def execute(
        self,
        user_id: int,
        title: str,
        description: str,
        price: int,
        category: str,
        city: str,
    ) -> Ad:
        user = await self._user_profile.user(user_id)
        if user is None or user.deleted:
            # Удалённый аккаунт не может размещать объявления.
            raise ForbiddenError("Account deleted")
        async with self._uow:
            ad = await self._uow.ads.create(
                user_id=user_id,
                title=title,
                description=description,
                price=price,
                category=category,
                city=city,
            )
            await self._uow.outbox.add("ad.created", ad_event_payload(ad))
            await self._uow.commit()
        return ad
