import asyncio
import json
import sys
from pathlib import Path

import httpx
from pydantic import BaseModel, Field
from safe_currency_client import DEFAULT_CONVERSION_RATES, fetch_with_retry

# Free, no-API-key public currency endpoints returning {"rates": {"INR": ...}}
FRANKFURTER_API_URL = "https://api.frankfurter.app/latest?from=USD&to=INR"
OPEN_ER_API_URL = "https://open.er-api.com/v6/latest/USD"

SAMPLE_PRODUCTS_PATH = (
    Path(__file__).resolve().parent.parent / "Day1" / "venv" / "sample_products.json"
)


class QuickCartItem(BaseModel):
    id: int
    title: str
    price: float = Field(gt=0)
    stock: int = Field(ge=0)
    category: str = Field(min_length=1)


class DynamicPriceItem(BaseModel):
    id: int
    title: str
    category: str
    price_usd: float
    price_inr: float
    exchange_rate: float
    rate_source: str


def load_quickcart_items(limit: int = 5) -> list[QuickCartItem]:
    """Load sample QuickCart items from Day1 JSON, or fall back to built-in items."""
    if SAMPLE_PRODUCTS_PATH.exists():
        raw_items = json.loads(SAMPLE_PRODUCTS_PATH.read_text(encoding="utf-8"))
        return [QuickCartItem(**item) for item in raw_items[:limit]]

    return [
        QuickCartItem(id=1, title="Wireless Mouse", price=29.99, stock=15, category="Electronics"),
        QuickCartItem(id=2, title="Mechanical Keyboard", price=89.50, stock=8, category="Electronics"),
        QuickCartItem(id=3, title="USB-C Hub", price=34.00, stock=20, category="Accessories"),
        QuickCartItem(id=4, title="Laptop Stand", price=45.00, stock=12, category="Accessories"),
        QuickCartItem(id=5, title="Noise-Canceling Headphones", price=149.00, stock=5, category="Electronics"),
    ]


async def fetch_usd_to_inr_rate(
    client: httpx.AsyncClient,
    api_url: str = FRANKFURTER_API_URL,
    *,
    max_retries: int = 3,
    base_delay: float = 1.0,
    timeout: float = 3.0,
) -> tuple[float, str]:
    """Call a free public currency API for live USD->INR rate, with safe fallback."""
    try:
        data = await fetch_with_retry(
            client,
            api_url,
            max_retries=max_retries,
            base_delay=base_delay,
            timeout=timeout,
        )
        rates = data["rates"]
        if not isinstance(rates, dict) or "INR" not in rates:
            raise ValueError(f"Unexpected API response shape: {data}")
        return float(rates["INR"]), f"live ({api_url})"
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        fallback_rate = DEFAULT_CONVERSION_RATES[("USD", "INR")]
        print(
            f"[Fallback] Could not reach currency API ({type(exc).__name__}). "
            f"Using default USD->INR rate: {fallback_rate:.2f}"
        )
        return fallback_rate, "fallback (local default)"


def calculate_dynamic_pricing(
    items: list[QuickCartItem],
    usd_to_inr_rate: float,
    rate_source: str,
) -> list[DynamicPriceItem]:
    """Compute USD ($) and dynamically converted INR (₹) pricing for QuickCart items."""
    priced_items: list[DynamicPriceItem] = []
    for item in items:
        price_usd = round(item.price, 2)
        price_inr = round(price_usd * usd_to_inr_rate, 2)
        priced_items.append(
            DynamicPriceItem(
                id=item.id,
                title=item.title,
                category=item.category,
                price_usd=price_usd,
                price_inr=price_inr,
                exchange_rate=usd_to_inr_rate,
                rate_source=rate_source,
            )
        )
    return priced_items


async def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    items = load_quickcart_items(limit=5)

    async with httpx.AsyncClient() as client:
        rate, source = await fetch_usd_to_inr_rate(client, FRANKFURTER_API_URL)

    priced_items = calculate_dynamic_pricing(items, rate, source)

    print(f"\nQuickCart Dynamic Pricing | Rate: 1 USD = ₹{rate:.2f} | Source: {source}")
    print("-" * 72)
    print(f"{'ID':<4} {'Item':<22} {'Category':<14} {'USD ($)':>12} {'INR (₹)':>14}")
    print("-" * 72)
    for item in priced_items:
        usd_str = f"${item.price_usd:,.2f}"
        inr_str = f"₹{item.price_inr:,.2f}"
        print(
            f"{item.id:<4} {item.title:<22} {item.category:<14} "
            f"{usd_str:>12} {inr_str:>14}"
        )


if __name__ == "__main__":
    asyncio.run(main())
