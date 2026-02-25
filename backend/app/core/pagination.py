from fastapi import Query
from typing import TypeVar, List, Any
from dataclasses import dataclass

DEFAULT_PAGE_SIZE = 50

@dataclass
class PaginationParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def paginate(query, params: PaginationParams):
    total = query.count()
    items = query.offset(params.offset).limit(params.page_size).all()
    return {
        "total": total,
        "page": params.page,
        "page_size": params.page_size,
        "pages": (total + params.page_size - 1) // params.page_size,
        "items": items,
    }


def get_pagination(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(DEFAULT_PAGE_SIZE, ge=1, le=200, description="Items per page"),
) -> PaginationParams:
    return PaginationParams(page=page, page_size=page_size)
