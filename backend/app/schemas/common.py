import uuid
from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ReadBase(ORMModel):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None = None


class Paged(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class PageParams(BaseModel):
    page: int = 1
    page_size: int = 20


def paged(items: list[T], total: int, page: int, page_size: int) -> Paged[T]:
    return Paged(items=items, total=total, page=page, page_size=page_size,
                 pages=(total + page_size - 1) // page_size if page_size else 0)