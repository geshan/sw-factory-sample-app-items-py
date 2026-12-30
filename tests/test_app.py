from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from items.main import DEFAULT_ITEMS, app, seed_default_items
from items.service import ItemNotFoundError, ItemService


@pytest.fixture(autouse=True)
def reset_store() -> Iterator[None]:
    yield
    seed_default_items()


def test_app_starts_with_five_default_items() -> None:
    client = TestClient(app)

    resp = client.get("/items")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) == 5
    assert [item["id"] for item in items] == [1, 2, 3, 4, 5]
    assert [item["title"] for item in items] == [title for title, _, _ in DEFAULT_ITEMS]

    todo_items = client.get("/items", params={"status": "todo"}).json()
    assert len(todo_items) == 2
    assert all(item["status"] == "todo" for item in todo_items)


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

    deleted = store.delete_item(1)
    assert deleted.id == 1
    assert [i.id for i in store.list_items()] == [2]
    assert store.create_item("After delete").id == 3

    with pytest.raises(ItemNotFoundError):
        store.delete_item(1)
    with pytest.raises(ValueError):
        store.create_item("   ")
    with pytest.raises(ValueError):
        store.create_item("Bad status", status="blocked")
    with pytest.raises(ValueError):
        store.update_item(2, title="  ")
    with pytest.raises(ItemNotFoundError):
        store.update_item(999, status="done")


def test_api_health_and_items_lifecycle() -> None:
    client = TestClient(app)

    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    assert len(client.get("/items").json()) == 5

    create_resp = client.post(
        "/items",
        json={"title": "Add pagination", "description": "Workshop issue", "status": "todo"},
    )
    assert create_resp.status_code == 201
    item = create_resp.json()
    assert item["id"] == 6
    assert item["title"] == "Add pagination"
    assert item["status"] == "todo"

    client.post("/items", json={"title": "Ship release", "status": "done"})
    filtered = client.get("/items", params={"status": "done"})
    assert filtered.status_code == 200
    assert any(entry["title"] == "Ship release" for entry in filtered.json())
    assert all(entry["status"] == "done" for entry in filtered.json())

    patch_resp = client.patch("/items/6", json={"status": "in_progress", "title": "Add cursor pagination"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "in_progress"
    assert patch_resp.json()["title"] == "Add cursor pagination"

    delete_resp = client.delete("/items/6")
    assert delete_resp.status_code == 204
    assert delete_resp.content == b""
    assert all(entry["id"] != 6 for entry in client.get("/items").json())
    assert client.delete("/items/6").status_code == 404


def test_api_error_responses() -> None:
    client = TestClient(app)

    missing = client.patch("/items/404", json={"status": "done"})
    assert missing.status_code == 404

    missing_delete = client.delete("/items/404")
    assert missing_delete.status_code == 404
    assert missing_delete.json() == {"detail": "Item 404 not found"}

    bad_delete_id = client.delete("/items/not-an-int")
    assert bad_delete_id.status_code == 422

    blank_title = client.post("/items", json={"title": "   "})
    assert blank_title.status_code == 422

    bad_status = client.post("/items", json={"title": "Valid", "status": "invalid"})
    assert bad_status.status_code == 422


def test_delete_endpoint_documented_in_openapi() -> None:
    client = TestClient(app)

    schema = client.get("/openapi.json").json()
    delete_op = schema["paths"]["/items/{item_id}"]["delete"]
    assert delete_op["summary"] == "Delete an item"
    assert "204" in delete_op["responses"]
    assert "404" in delete_op["responses"]
