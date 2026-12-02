from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from src.database import Base, engine, get_db
from src.models import Order, Product
from src.schemas import (
    OrderCreate,
    OrderResponse,
    ProductCreate,
    ProductResponse,
    StockUpdate,
)

DbSession = Annotated[Session, Depends(get_db)]


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Create database tables on application startup."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="QuickCart API",
    description="Backend API for QuickCart using FastAPI Dependency Injection.",
    version="0.2.0",
    lifespan=lifespan,
)

# Allow browser frontends running on local dev ports (e.g. :3000) to call :8000.
ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_product_or_404(db: Session, product_id: int) -> Product:
    """Fetch a product by primary key or raise HTTP 404."""
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found",
        )
    return product


@app.get("/", status_code=status.HTTP_200_OK, tags=["General"])
async def root() -> dict[str, str]:
    """Welcome endpoint."""
    return {"message": "Welcome to QuickCart API", "docs": "/docs"}


@app.get("/health", status_code=status.HTTP_200_OK, tags=["Health"])
async def health_check() -> dict[str, str]:
    """Basic health-check endpoint returning HTTP 200 when the API is up."""
    return {"status": "healthy", "service": "QuickCart API"}


@app.get(
    "/products",
    response_model=list[ProductResponse],
    status_code=status.HTTP_200_OK,
    tags=["Products"],
)
def list_products(
    db: DbSession,
    min_price: Annotated[
        float | None, Query(ge=0, description="Filter products with price >= min_price")
    ] = None,
    category: Annotated[
        str | None, Query(min_length=1, description="Filter products by category")
    ] = None,
) -> list[Product]:
    """Return products from SQLite, optionally filtered by min_price and category."""
    stmt = select(Product)
    if min_price is not None:
        stmt = stmt.where(Product.price >= min_price)
    if category is not None:
        cleaned_category = category.strip()
        if cleaned_category:
            stmt = stmt.where(func.lower(Product.category) == cleaned_category.lower())
    stmt = stmt.order_by(Product.id.asc())
    return list(db.scalars(stmt).all())


@app.post(
    "/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Products"],
)
def create_product(payload: ProductCreate, db: DbSession) -> Product:
    """Create a new product after Pydantic schema validation."""
    product = Product(
        title=payload.title.strip(),
        price=payload.price,
        stock=payload.stock,
        category=payload.category.strip(),
    )
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@app.get(
    "/products/{product_id}",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    tags=["Products"],
)
def get_product(product_id: int, db: DbSession) -> Product:
    """Fetch a single product by ID, returning HTTP 404 if it does not exist."""
    return _get_product_or_404(db, product_id)


@app.patch(
    "/products/{product_id}/stock",
    response_model=ProductResponse,
    status_code=status.HTTP_200_OK,
    tags=["Products"],
)
def update_product_stock(
    product_id: int, payload: StockUpdate, db: DbSession
) -> Product:
    """Update available inventory quantity for an existing product."""
    product = _get_product_or_404(db, product_id)
    product.stock = payload.stock
    db.commit()
    db.refresh(product)
    return product


@app.delete(
    "/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Products"],
)
def delete_product(product_id: int, db: DbSession) -> None:
    """Delete a product by ID, returning HTTP 404 if it does not exist."""
    product = _get_product_or_404(db, product_id)
    db.delete(product)
    db.commit()


@app.post(
    "/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Orders"],
)
def create_order(payload: OrderCreate, db: DbSession) -> OrderResponse:
    """Validate stock, decrement inventory atomically, and persist a new order."""
    product = _get_product_or_404(db, payload.product_id)

    # Atomic conditional update ensures concurrent orders cannot drive stock negative.
    result = db.execute(
        update(Product)
        .where(Product.id == payload.product_id, Product.stock >= payload.quantity)
        .values(stock=Product.stock - payload.quantity)
    )
    if result.rowcount == 0:
        db.refresh(product)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Insufficient stock for product {product.id}: "
                f"requested {payload.quantity}, available {product.stock}"
            ),
        )

    total_price = round(product.price * payload.quantity, 2)
    order = Order(
        product_id=product.id,
        quantity=payload.quantity,
        total_price=total_price,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    db.refresh(product)

    return OrderResponse(
        id=order.id,
        product_id=order.product_id,
        quantity=order.quantity,
        unit_price=product.price,
        total_price=order.total_price,
        remaining_stock=product.stock,
        created_at=order.created_at,
    )
