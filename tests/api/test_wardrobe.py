"""Companion XP, wardrobe unlocks (every 2 persisted dumps) and equip persistence.

Tests read absolute dump counts from GET /api/companion so they hold even if the
database already has dumps in it.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.helpers import KEBAB, SLOTS

TRANSCRIPT = "Email the landlord about the deposit."


def _companion(client):
    r = client.get("/api/companion")
    assert r.status_code == 200, r.text
    return r.json()


def _dump(client, now):
    r = client.post("/api/dumps", json={"transcript": TRANSCRIPT}, headers=now)
    assert r.status_code == 200, r.text
    return r.json()


def test_catalog_has_at_least_12_items_across_all_slots(client):
    catalog = _companion(client)["catalog"]
    assert len(catalog) >= 12
    assert {item["slot"] for item in catalog} == SLOTS
    ids = [item["id"] for item in catalog]
    assert len(set(ids)) == len(ids), "item ids must be unique"
    for item in catalog:
        assert KEBAB.match(item["id"]), item
        assert isinstance(item["name"], str) and item["name"]
        assert isinstance(item["unlock_at_dumps"], int) and item["unlock_at_dumps"] > 0
        assert item["unlock_at_dumps"] % 2 == 0, "items unlock on every 2nd dump"


def test_unlock_happens_exactly_every_two_dumps(client, now):
    for _ in range(5):
        before = _companion(client)
        body = _dump(client, now)
        after = _companion(client)
        assert after["dumps"] == before["dumps"] + 1
        unlocked_now = body["companion"]["unlocked_now"]
        if after["dumps"] % 2 == 0:
            assert len(unlocked_now) == 1, f"expected one unlock at dump {after['dumps']}"
            assert unlocked_now[0]["id"] in {i["id"] for i in after["unlocked"]}
        else:
            assert unlocked_now == [], f"no unlock expected at dump {after['dumps']}"
        assert len(after["unlocked"]) == after["dumps"] // 2
        assert after["level"] == 1 + after["dumps"] // 2
        assert after["next_unlock_in"] == 2 - (after["dumps"] % 2)


def test_unlocked_items_follow_fixed_catalog_order(client):
    state = _companion(client)
    catalog_ids = [i["id"] for i in state["catalog"]]
    unlocked_ids = [i["id"] for i in state["unlocked"]]
    assert unlocked_ids == catalog_ids[: len(unlocked_ids)]


def test_item_unlocked_iff_threshold_reached(client):
    state = _companion(client)
    unlocked_ids = {i["id"] for i in state["unlocked"]}
    for item in state["catalog"]:
        assert (item["id"] in unlocked_ids) == (item["unlock_at_dumps"] <= state["dumps"])


def test_equip_persists_across_app_instances(client, now, db_path):
    while _companion(client)["dumps"] < 2:
        _dump(client, now)
    item = _companion(client)["unlocked"][-1]
    r = client.post("/api/companion/equip", json={"slot": item["slot"], "item_id": item["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["equipped"][item["slot"]] == item["id"]

    # A brand-new app on the same database file must report the same equipped item.
    import api.main as main

    with TestClient(main.create_app()) as fresh:
        state = _companion(fresh)
        assert state["equipped"][item["slot"]] == item["id"]


def test_equip_locked_item_is_409(client):
    state = _companion(client)
    locked = [i for i in state["catalog"] if i["id"] not in {u["id"] for u in state["unlocked"]}]
    if not locked:
        pytest.skip("every catalog item is already unlocked in this database")
    item = locked[0]
    r = client.post("/api/companion/equip", json={"slot": item["slot"], "item_id": item["id"]})
    assert r.status_code == 409, r.text
    assert r.json()["error"]["code"] == "locked"
