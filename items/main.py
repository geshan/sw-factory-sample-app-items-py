from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

from items.service import ItemNotFoundError, ItemService

ItemStatus = Literal["todo", "in_progress", "done"]

app = FastAPI(title="Sample Items API", version="0.1.0")
service = ItemService()

DEFAULT_ITEMS: tuple[tuple[str, str, ItemStatus], ...] = (
    ("Set up project repository", "Initialize uv environment and FastAPI app", "done"),
    ("Build items CRUD API", "Expose list, create, update, and delete endpoints", "done"),
    ("Add automated tests", "Cover service validation and API endpoints with pytest", "in_progress"),
    ("Update API documentation", "Document startup items and curl examples in README", "todo"),
    ("Prepare demo deployment", "Verify container image runs on port 8080", "todo"),
)


def seed_default_items() -> None:
    service.clear()
    for title, description, item_status in DEFAULT_ITEMS:
        service.create_item(title=title, description=description, status=item_status)


seed_default_items()


class ItemCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    status: ItemStatus = "todo"


class ItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: ItemStatus | None = None


class ItemResponse(BaseModel):
    id: int
    title: str
    description: str
    status: ItemStatus
    created_at: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/items", response_model=list[ItemResponse])
def list_items(item_status: ItemStatus | None = Query(default=None, alias="status")) -> list[dict[str, object]]:
    return [item.to_dict() for item in service.list_items(status=item_status)]


@app.post("/items", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
def create_item(payload: ItemCreate) -> dict[str, object]:
    try:
        item = service.create_item(
            title=payload.title,
            description=payload.description,
            status=payload.status,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return item.to_dict()


@app.patch("/items/{item_id}", response_model=ItemResponse)
def update_item(item_id: int, payload: ItemUpdate) -> dict[str, object]:
    try:
        item = service.update_item(
            item_id,
            title=payload.title,
            description=payload.description,
            status=payload.status,
        )
    except ItemNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return item.to_dict()


@app.delete(
    "/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an item",
    description="Delete an item by its ID. Returns 204 No Content on success or 404 if the item does not exist.",
    responses={status.HTTP_404_NOT_FOUND: {"description": "Item not found"}},
)
def delete_item(item_id: int) -> None:
    try:
        service.delete_item(item_id)
    except ItemNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
