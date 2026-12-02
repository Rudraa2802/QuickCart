from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    price: float = Field(gt=0, description="Price must be greater than 0")
    stock: int = Field(ge=0, description="Initial stock cannot be negative")
    category: str = Field(default="General", min_length=1, max_length=100)


class StockUpdate(BaseModel):
    stock: int = Field(ge=0, description="Updated inventory quantity cannot be negative")


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    price: float
    stock: int
    category: str


class OrderCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, description="Order quantity must be at least 1")


class OrderResponse(BaseModel):
    id: int
    product_id: int
    quantity: int
    unit_price: float
    total_price: float
    remaining_stock: int
    created_at: datetime
