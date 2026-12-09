from typing import Any
from uuid import uuid4

from src.domain.entities import Ad


def ad_event_payload(ad: Ad) -> dict[str, Any]:
    """Полный payload события Ad; Kafka key задаётся отдельно (ad_id)."""
    return {
        "event_id": str(uuid4()),
        "ad_id": ad.id,
        "user_id": ad.user_id,
        "content_version": ad.content_version,
        "content_hash": ad.content_hash,
        "created_at": ad.created_at.isoformat(),
        "status": ad.status.value,
        "reason": ad.reason,
    }
