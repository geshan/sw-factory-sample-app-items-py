from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from items.main import app, service
from items.service import ItemNotFoundError, ItemService


@pytest.fixture(autouse=True)
def reset_store() -> None:
    service.clear()


def test_service_crud_and_validation() -> None:
    store = ItemService()
    created = store.create_item("Write spec", description="Draft M1", status="todo")
    assert created.id == 1
    assert created.title == "Write spec"
    assert created.status == "todo"

    store.create_item("Build API", status="in_progress")
    assert len(store.list_items()) == 2
    assert [i.id for i in store.list_items(status="in_progress")] == [2]

    updated = store.update_item(1, status="done", title="Final spec")
    assert updated.status == "done"
    assert updated.title == "Final spec"

    with pytest.raises(ValueError):
        store.create_item("   ")
    with pytest.raises(ValueError):
        store.create_item("Bad status", status="blocked")
    with pytest.raises(ValueError):
        store.update_item(1, title="  ")
    with pytest.raises(ItemNotFoundError):
        store.update_item(999, status="done")


def test_api_health_and_items_lifecycle() -> None:
    client = TestClient(app)

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    assert client.get("/items").json() == []

    create_resp = client.post(
        "/items",
        json={"title": "Add pagination", "description": "Workshop issue", "status": "todo"},
    )
    assert create_resp.status_code == 201
    item = create_resp.json()
    assert item["id"] == 1
    assert item["title"] == "Add pagination"
    assert item["status"] == "todo"

    client.post("/items", json={"title": "Ship release", "status": "done"})
    filtered = client.get("/items", params={"status": "done"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["title"] == "Ship release"

    patch_resp = client.patch("/items/1", json={"status": "in_progress", "title": "Add cursor pagination"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "in_progress"
    assert patch_resp.json()["title"] == "Add cursor pagination"


def test_api_error_responses() -> None:
    client = TestClient(app)

    missing = client.patch("/items/404", json={"status": "done"})
    assert missing.status_code == 404

    blank_title = client.post("/items", json={"title": "   "})
    assert blank_title.status_code == 422

    bad_status = client.post("/items", json={"title": "Valid", "status": "invalid"})
    assert bad_status.status_code == 422


def test_service_list_items_title_search() -> None:
    store = ItemService()
    store.create_item("Recommended reading", status="todo")
    store.create_item("Draft [v2] notes (WIP)", status="in_progress")
    store.create_item("Café menu", status="done")

    assert [i.title for i in store.list_items(title="reco")] == ["Recommended reading"]
    assert [i.title for i in store.list_items(title="READ")] == ["Recommended reading"]
    assert [i.title for i in store.list_items(title="ReCo")] == ["Recommended reading"]
    assert [i.title for i in store.list_items(title="  reco  ")] == ["Recommended reading"]

    # Empty / whitespace-only returns all items
    assert len(store.list_items(title=None)) == 3
    assert len(store.list_items(title="")) == 3
    assert len(store.list_items(title="   ")) == 3

    # Special and non-ASCII characters
    assert [i.title for i in store.list_items(title="[v2]")] == ["Draft [v2] notes (WIP)"]
    assert [i.title for i in store.list_items(title="(wip)")] == ["Draft [v2] notes (WIP)"]
    assert [i.title for i in store.list_items(title="café")] == ["Café menu"]

    # Combined status + title filter
    assert [i.title for i in store.list_items(status="todo", title="reco")] == ["Recommended reading"]
    assert store.list_items(status="done", title="reco") == []

    # No matches
    assert store.list_items(title="nonexistent_match_string") == []


def test_api_search_items_by_title() -> None:
    client = TestClient(app)

    client.post("/items", json={"title": "Recommended reading", "status": "todo"})
    client.post("/items", json={"title": "Daily standup", "status": "done"})
    client.post("/items", json={"title": "Café & [special] *items*", "status": "todo"})

    # 1. Partial match (lowercase)
    resp_lower = client.get("/items", params={"title": "reco"})
    assert resp_lower.status_code == 200
    assert [item["title"] for item in resp_lower.json()] == ["Recommended reading"]

    # 2. Partial match (uppercase / mixed case)
    resp_upper = client.get("/items", params={"title": "READ"})
    assert resp_upper.status_code == 200
    assert [item["title"] for item in resp_upper.json()] == ["Recommended reading"]

    resp_mixed = client.get("/items", params={"title": "ReCo"})
    assert resp_mixed.status_code == 200
    assert [item["title"] for item in resp_mixed.json()] == ["Recommended reading"]

    # Alternative query parameter `q`
    resp_q = client.get("/items", params={"q": "reco"})
    assert resp_q.status_code == 200
    assert [item["title"] for item in resp_q.json()] == ["Recommended reading"]

    # 3. Empty / no results
    resp_none = client.get("/items", params={"title": "nonexistent_match_string"})
    assert resp_none.status_code == 200
    assert resp_none.json() == []

    # 4. No query parameter returns full unfiltered list
    resp_all = client.get("/items")
    assert resp_all.status_code == 200
    assert len(resp_all.json()) == 3

    # Empty / whitespace query parameter returns full unfiltered list
    assert len(client.get("/items", params={"title": ""}).json()) == 3
    assert len(client.get("/items", params={"title": "   "}).json()) == 3

    # Special & non-ASCII characters
    resp_special = client.get("/items", params={"title": "[special]"})
    assert resp_special.status_code == 200
    assert [item["title"] for item in resp_special.json()] == ["Café & [special] *items*"]

    resp_unicode = client.get("/items", params={"title": "CAFÉ"})
    assert resp_unicode.status_code == 200
    assert [item["title"] for item in resp_unicode.json()] == ["Café & [special] *items*"]

    # Combined status + title filter
    resp_combined = client.get("/items", params={"status": "todo", "title": "reco"})
    assert resp_combined.status_code == 200
    assert [item["title"] for item in resp_combined.json()] == ["Recommended reading"]

    resp_combined_empty = client.get("/items", params={"status": "done", "title": "reco"})
    assert resp_combined_empty.status_code == 200
    assert resp_combined_empty.json() == []

