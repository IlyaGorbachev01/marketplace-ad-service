from httpx import AsyncClient


async def _create_ad(
    client: AsyncClient,
    auth_headers: dict[str, str],
    *,
    title: str = "MacBook Pro",
    price: int = 120000,
    category: str = "Электроника",
    city: str = "Москва",
) -> dict:
    resp = await client.post(
        "/ads",
        headers=auth_headers,
        json={
            "title": title,
            "description": "Описание",
            "price": price,
            "category": category,
            "city": city,
        },
    )
    assert resp.status_code == 201
    return resp.json()


async def _activate_ad(
    client: AsyncClient,
    auth_headers: dict[str, str],
    ad_id: int,
    *,
    decision: str = "active",
    reason: str | None = None,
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
            "check_id": f"check-{ad_id}",
            "expected_content_version": data["content_version"],
            "expected_content_hash": data["content_hash"],
        },
    )
    assert resp.status_code == 200
    return resp.json()


async def test_create_ad_requires_auth(client: AsyncClient) -> None:
    resp = await client.post(
        "/ads",
        json={
            "title": "T",
            "description": "d",
            "price": 100,
            "category": "c",
            "city": "x",
        },
    )
    assert resp.status_code == 401


async def test_create_ad_stays_pending(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    assert created["status"] == "pending"
    assert created["content_version"] == 1
    assert created["reason"] is None


async def test_create_and_get_ad(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.get(f"/ads/{created['id']}", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "MacBook Pro"
    assert data["user_id"] == 1
    assert data["user_name"] == "Alice"
    assert data["views"] == 0
    assert data["status"] == "pending"


async def test_get_ad_not_found(client: AsyncClient) -> None:
    resp = await client.get("/ads/999")
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Ad not found"


async def test_get_ad_anonymous_sees_only_active(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    assert (await client.get(f"/ads/{created['id']}")).status_code == 404
    resp = await client.get(f"/ads/{created['id']}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "pending"


async def test_get_archived_ad_does_not_increment_views(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    created = await _create_ad(client, auth_headers)
    await client.delete(f"/ads/{created['id']}", headers=auth_headers)

    resp = await client.get(f"/ads/{created['id']}")
    assert resp.status_code == 404

    internal = await client.get(f"/internal/ads/{created['id']}")
    assert internal.status_code == 200
    assert internal.json()["views"] == 0


async def test_list_ads_returns_only_active(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)
    assert (await client.get("/ads")).json()["total"] == 0

    await _activate_ad(client, auth_headers, created["id"])

    resp = await client.get("/ads")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == created["id"]


async def test_list_my_ads_includes_pending(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.get("/ads/my", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == created["id"]
    assert data["items"][0]["status"] == "pending"


async def test_my_ads_requires_auth(client: AsyncClient) -> None:
    resp = await client.get("/ads/my")
    assert resp.status_code == 401


async def test_update_ad_by_author(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.put(
        f"/ads/{created['id']}",
        headers=auth_headers,
        json={"price": 99999},
    )
    assert resp.status_code == 200
    assert resp.json()["price"] == 99999
    assert resp.json()["status"] == "pending"
    assert resp.json()["content_version"] == 2


async def test_update_ad_forbidden_for_non_author(
    client: AsyncClient,
    auth_headers: dict[str, str],
    other_auth_headers: dict[str, str],
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.put(
        f"/ads/{created['id']}",
        headers=other_auth_headers,
        json={"price": 1},
    )
    assert resp.status_code == 403
    assert resp.json()["detail"] == "Forbidden"


async def test_update_ad_not_found(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    resp = await client.put(
        "/ads/999",
        headers=auth_headers,
        json={"price": 1},
    )
    assert resp.status_code == 404


async def test_delete_ad_by_author(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.delete(f"/ads/{created['id']}", headers=auth_headers)
    assert resp.status_code == 204

    resp = await client.get(f"/ads/{created['id']}")
    assert resp.status_code == 404


async def test_deleted_ad_hidden_from_my_ads(
    client: AsyncClient, auth_headers: dict[str, str]
) -> None:
    created = await _create_ad(client, auth_headers)
    await client.delete(f"/ads/{created['id']}", headers=auth_headers)

    resp = await client.get("/ads/my", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0


async def test_deleted_ad_hidden_from_list(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    created = await _create_ad(client, auth_headers)

    await client.delete(f"/ads/{created['id']}", headers=auth_headers)

    resp = await client.get("/ads")
    assert resp.status_code == 200
    assert resp.json()["total"] == 0


async def test_delete_ad_forbidden_for_non_author(
    client: AsyncClient,
    auth_headers: dict[str, str],
    other_auth_headers: dict[str, str],
) -> None:
    created = await _create_ad(client, auth_headers)

    resp = await client.delete(f"/ads/{created['id']}", headers=other_auth_headers)
    assert resp.status_code == 403


async def test_invalid_token_rejected(client: AsyncClient) -> None:
    resp = await client.post(
        "/ads",
        headers={"Authorization": "Bearer garbage"},
        json={
            "title": "T",
            "description": "d",
            "price": 100,
            "category": "c",
            "city": "x",
        },
    )
    assert resp.status_code == 401
