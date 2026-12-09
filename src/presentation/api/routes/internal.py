from fastapi import APIRouter, HTTPException, status

from src.application.exceptions import AdNotFoundError
from src.application.ports.usecases import ModerationApplication
from src.domain.entities import ModerationDecision
from src.domain.exceptions import (
    AdArchivedError,
    InvalidAdError,
    StaleModerationResultError,
)
from src.presentation.api.dependencies import (
    ApplyModerationDep,
    ArchiveUserAdsDep,
    GetAdInternalDep,
)
from src.presentation.api.schemas import (
    ArchiveAdsResponse,
    InternalAdResponse,
    ModerationRequest,
    ModerationResponse,
)

router = APIRouter(prefix="/internal", tags=["internal"])


@router.get("/ads/{ad_id}")
async def get_ad_internal(
    ad_id: int,
    usecase: GetAdInternalDep,
) -> InternalAdResponse:
    try:
        ad = await usecase.execute(ad_id)
    except AdNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ad not found",
        )
    return InternalAdResponse.from_entity(ad)


@router.post("/ads/{ad_id}/moderation")
async def apply_moderation(
    ad_id: int,
    body: ModerationRequest,
    usecase: ApplyModerationDep,
) -> ModerationResponse:
    try:
        outcome = await usecase.execute(
            ModerationApplication(
                ad_id=ad_id,
                decision=ModerationDecision(body.decision),
                reason=body.reason,
                expected_content_version=body.expected_content_version,
                expected_content_hash=body.expected_content_hash,
                check_id=body.check_id,
            )
        )
    except AdNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ad not found",
        )
    except StaleModerationResultError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="stale_moderation_result",
        )
    except AdArchivedError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="ad_archived",
        )
    except InvalidAdError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    return ModerationResponse.from_outcome(outcome)


@router.post("/users/{user_id}/archive-ads")
async def archive_user_ads(
    user_id: int,
    usecase: ArchiveUserAdsDep,
) -> ArchiveAdsResponse:
    archived = await usecase.execute(user_id)
    return ArchiveAdsResponse(archived=archived)
