from __future__ import annotations

import pytest

from tests.conftest import login

pytestmark = pytest.mark.asyncio


async def test_requires_login(client):
    assert (await client.get("/api/auth/me")).status_code == 401
    assert (await client.get("/api/tv/channels")).status_code == 401
    assert (await client.get("/api/streams")).status_code == 401


async def test_default_admin_must_change_password(client):
    r = await login(client)
    assert r.status_code == 200
    assert r.json()["user"]["must_change_password"] is True
    assert "td_session" in r.cookies

    r = await client.put("/api/auth/password", json={"current_password": "admin", "new_password": "longer-pass"})
    assert r.status_code == 200
    me = (await client.get("/api/auth/me")).json()
    assert me["must_change_password"] is False


async def test_wrong_password(client):
    r = await login(client, password="nope")
    assert r.status_code == 401


async def test_login_throttle(client):
    for _ in range(10):
        await login(client, password="bad")
    r = await login(client)  # even the right password is refused while throttled
    assert r.status_code == 429


async def test_short_password_rejected(client):
    await login(client)
    r = await client.put("/api/auth/password", json={"current_password": "admin", "new_password": "123"})
    assert r.status_code == 422


async def test_favorites_roundtrip(client):
    await login(client)
    r = await client.put("/api/auth/preferences", json={"favorites": ["5.1", "2.1"]})
    assert r.json()["favorites"] == ["5.1", "2.1"]
    assert (await client.get("/api/auth/me")).json()["favorites"] == ["5.1", "2.1"]


async def test_logout(client):
    await login(client)
    await client.post("/api/auth/logout")
    client.cookies.clear()
    assert (await client.get("/api/auth/me")).status_code == 401


async def test_login_page_shows_default_credentials_until_changed(client):
    hint = (await client.get("/api/auth/setup")).json()
    assert hint["default_login"] == {"username": "admin", "password": "admin"}

    await login(client)
    await client.put("/api/auth/password", json={"current_password": "admin", "new_password": "my-new-pass"})
    client.cookies.clear()
    assert (await client.get("/api/auth/setup")).json()["default_login"] is None


async def test_overlong_password_rejected(client):
    await login(client)
    r = await client.put("/api/auth/password", json={"current_password": "admin", "new_password": "x" * 80})
    assert r.status_code == 422
