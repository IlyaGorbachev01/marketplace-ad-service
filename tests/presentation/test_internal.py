from httpx import AsyncClient


async def _create_ad(client: AsyncClient, auth_headers: dict[str, str]) -> dict:
    resp = await client.post(
        "/ads",
        headers=auth_headers,
        json={
            "title": "T",
            "description": "d",
            "price": 100,
            "category": "c",
            "city": "x",
        },
    )
    assert resp.status_code == 201
    return resp.json()


async def _moderate(
    client: AsyncClient,
    ad_id: int,
    *,
    decision: str = "active",
    reason: str | None = None,
    check_id: str = "check-1",
) -> dict:
    internal = await client.get(f"/internal/ads/{ad_id}")
    assert internal.status_code == 200
    data = internal.json()
    resp = await client.post(
        f"/internal/ads/{ad_id}/moderation",
        json={
            "decision": decision,
            "categories": ["fraud"] if decision == "blocked" else [],
            "reason": reason,
            "check_id": check_id,
            "expected_content_version": data["content_version"],
            "expected_content_hash": data["content_hash"],
        },
    )
    return resp


async def test_internal_get_returns_pending(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.get(f"/internal/ads/{created['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == created["id"]
    assert data["status"] == "pending"
    assert data["content_version"] == 1
    assert len(data["content_hash"]) == 64
    assert data["reason"] is None
    assert data["moderated_at"] is None


async def test_internal_get_not_found(client: AsyncClient) -> None:
    resp = await client.get("/internal/ads/999")
    assert resp.status_code == 404


async def test_internal_get_requires_no_auth(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.get(f"/internal/ads/{created['id']}")
    assert resp.status_code == 200


async def test_moderation_blocked_requires_reason(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await _moderate(client, created["id"], decision="blocked")
    assert resp.status_code == 422


async def test_moderation_blocks_pending_ad(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await _moderate(
        client,
        created["id"],
        decision="blocked",
        reason="мошенничество",
        check_id="check-9",
    )
    assert resp.status_code == 200
    assert resp.json()["applied"] is True
    assert resp.json()["status"] == "blocked"


async def test_moderation_is_idempotent_for_blocked(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)
    await _moderate(
        client,
        created["id"],
        decision="blocked",
        reason="мошенничество",
        check_id="check-10",
    )

    resp = await _moderate(
        client,
        created["id"],
        decision="blocked",
        reason="мошенничество",
        check_id="check-11",
    )
    assert resp.status_code == 200
    assert resp.json()["applied"] is False


async def test_moderation_from_active_to_blocked_applies(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)
    await _moderate(client, created["id"])

    resp = await _moderate(
        client,
        created["id"],
        decision="blocked",
        reason="мошенничество",
        check_id="check-12",
    )
    assert resp.status_code == 200
    assert resp.json()["applied"] is True
    assert resp.json()["status"] == "blocked"


async def test_archive_user_ads(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)
    created2 = await _create_ad(client, auth_headers)

    resp = await client.post("/internal/users/1/archive-ads")
    assert resp.status_code == 200
    assert resp.json() == {"archived": 2}

    resp = await client.get(f"/internal/ads/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"
    resp = await client.get(f"/internal/ads/{created2['id']}")
    assert resp.status_code == 200
    assert resp.json()["status"] == "archived"

    resp = await client.get("/ads/my", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 0

    resp = await client.get("/ads")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


async def test_archive_user_ads_without_ads(client: AsyncClient) -> None:
    resp = await client.post("/internal/users/999/archive-ads")
    assert resp.status_code == 200
    assert resp.json() == {"archived": 0}
