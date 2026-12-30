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


def test_service_search_items_by_title() -> None:
    store = ItemService()
    store.create_item("Recommended reading", status="todo")
    store.create_item("Read documentation", status="done")
    store.create_item("Fix [v1.0]* regex? bug", status="in_progress")

    assert [i.title for i in store.list_items(search="reco")] == ["Recommended reading"]
    assert [i.title for i in store.list_items(search="READ")] == [
        "Recommended reading",
        "Read documentation",
    ]
    assert [i.title for i in store.list_items(search="read", status="done")] == ["Read documentation"]
    assert [i.title for i in store.list_items(search="[v1.0]*")] == ["Fix [v1.0]* regex? bug"]
    assert len(store.list_items(search="")) == 3
    assert len(store.list_items(search="   ")) == 3
    assert store.list_items(search="nonexistent") == []


def test_search_items_by_title_partial_match() -> None:
    client = TestClient(app)
    client.post("/items", json={"title": "Recommended reading", "status": "todo"})
    client.post("/items", json={"title": "Write tests", "status": "in_progress"})

    resp_reco = client.get("/items", params={"q": "reco"})
    assert resp_reco.status_code == 200
    assert [item["title"] for item in resp_reco.json()] == ["Recommended reading"]

    resp_read = client.get("/items", params={"q": "read"})
    assert resp_read.status_code == 200
    assert [item["title"] for item in resp_read.json()] == ["Recommended reading"]


def test_search_items_by_title_case_insensitive() -> None:
    client = TestClient(app)
    client.post("/items", json={"title": "Recommended reading", "status": "todo"})
    client.post("/items", json={"title": "Deploy app", "status": "done"})

    for query in ("RECO", "reco", "ReCo"):
        resp = client.get("/items", params={"q": query})
        assert resp.status_code == 200
        assert [item["title"] for item in resp.json()] == ["Recommended reading"]


def test_search_items_no_match() -> None:
    client = TestClient(app)
    client.post("/items", json={"title": "Recommended reading", "status": "todo"})

    resp = client.get("/items", params={"q": "nonexistentsearchterm"})
    assert resp.status_code == 200
    assert resp.json() == []


def test_search_items_empty_query() -> None:
    client = TestClient(app)
    client.post("/items", json={"title": "Recommended reading", "status": "todo"})
    client.post("/items", json={"title": "Write docs", "status": "done"})

    resp_no_param = client.get("/items")
    assert resp_no_param.status_code == 200
    assert len(resp_no_param.json()) == 2

    resp_empty = client.get("/items", params={"q": ""})
    assert resp_empty.status_code == 200
    assert len(resp_empty.json()) == 2

    resp_spaces = client.get("/items", params={"q": "   "})
    assert resp_spaces.status_code == 200
    assert len(resp_spaces.json()) == 2


def test_search_items_with_search_param_status_and_special_chars() -> None:
    client = TestClient(app)
    client.post("/items", json={"title": "Recommended reading", "status": "todo"})
    client.post("/items", json={"title": "Recommended video", "status": "done"})
    client.post("/items", json={"title": "Fix (C++) [v1.0]*?", "status": "todo"})

    resp_search_param = client.get("/items", params={"search": "RECO"})
    assert resp_search_param.status_code == 200
    assert [item["title"] for item in resp_search_param.json()] == [
        "Recommended reading",
        "Recommended video",
    ]

    resp_combined = client.get("/items", params={"q": "reco", "status": "done"})
    assert resp_combined.status_code == 200
    assert [item["title"] for item in resp_combined.json()] == ["Recommended video"]

    resp_special = client.get("/items", params={"q": "(C++) [v1.0]*?"})
    assert resp_special.status_code == 200
    assert [item["title"] for item in resp_special.json()] == ["Fix (C++) [v1.0]*?"]

