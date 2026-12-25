from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["WOVEN_FABRIC", "SEWING_THREAD", "BUTTON", "ZIPPER"]


class ItemCreate(BaseModel):
    item_code: str = Field(min_length=2, max_length=40)
    item_name: str = Field(min_length=2, max_length=120)
    category: Category
    unit: str = Field(min_length=1, max_length=20, description="Meter, yard, cone, piece, etc.")
    minimum_stock: float = Field(default=0, ge=0)
    colour: str | None = Field(default=None, max_length=60)
    description: str | None = None


class ItemUpdate(BaseModel):
    item_name: str | None = Field(default=None, min_length=2, max_length=120)
    category: Category | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    minimum_stock: float | None = Field(default=None, ge=0)
    colour: str | None = Field(default=None, max_length=60)
    description: str | None = None
    is_active: bool | None = None


class ItemOut(BaseModel):
    item_id: int
    item_code: str
    item_name: str
    category: Category
    unit: str
    minimum_stock: float
    colour: str | None = None
    description: str | None = None
    is_active: bool
    usable_stock: float
    damaged_stock: float
    is_low_stock: bool
