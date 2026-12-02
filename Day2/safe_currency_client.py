import asyncio
import json
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx

# Local fallback rates used if the external currency service is completely down.
DEFAULT_CONVERSION_RATES: dict[tuple[str, str], float] = {
    ("USD", "INR"): 84.00,
    ("USD", "EUR"): 0.92,
    ("EUR", "USD"): 1.09,
    ("GBP", "USD"): 1.27,
}


async def fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    max_retries: int = 3,
    base_delay: float = 1.0,
    timeout: float = 1.0,
) -> dict[str, object]:
    """Fetch JSON from `url` with exponential backoff on transient failures."""
    for attempt in range(max_retries + 1):
        try:
            response = await client.get(url, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            # Client errors (except 429 rate-limit) won't succeed on retry.
            if 400 <= status < 500 and status != 429:
                raise
            last_error: Exception = exc
        except (httpx.TimeoutException, httpx.RequestError) as exc:
            last_error = exc

        if attempt == max_retries:
            raise last_error

        delay = base_delay * (2**attempt)  # 1s -> 2s -> 4s
        err_detail = str(last_error).splitlines()[0] if str(last_error) else ""
        reason = f"{type(last_error).__name__}: {err_detail}" if err_detail else type(last_error).__name__
        print(
            f"  [Retry {attempt + 1}/{max_retries}] Request failed "
            f"({reason}). Waiting {delay:.1f}s..."
        )
        await asyncio.sleep(delay)

    raise RuntimeError("Unreachable retry loop exit")


async def get_conversion_rate(
    client: httpx.AsyncClient,
    base: str,
    target: str,
    api_url: str,
    *,
    max_retries: int = 3,
    base_delay: float = 1.0,
    timeout: float = 1.0,
) -> tuple[float, str]:
    """Return `(rate, source)` from external API, falling back to local defaults."""
    pair = (base.upper(), target.upper())
    try:
        data = await fetch_with_retry(
            client,
            api_url,
            max_retries=max_retries,
            base_delay=base_delay,
            timeout=timeout,
        )
        rate = float(data["rate"])
        return rate, "live"
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
        if pair not in DEFAULT_CONVERSION_RATES:
            raise RuntimeError(
                f"Currency API unavailable ({exc}) and no fallback rate for {pair}"
            ) from exc

        fallback_rate = DEFAULT_CONVERSION_RATES[pair]
        print(
            f"  [Fallback] Currency service down ({type(exc).__name__}). "
            f"Using local default rate for {pair[0]}->{pair[1]}: {fallback_rate}"
        )
        return fallback_rate, "fallback"


async def convert_amount(
    client: httpx.AsyncClient,
    amount: float,
    base: str,
    target: str,
    api_url: str,
    *,
    timeout: float = 1.0,
) -> dict[str, object]:
    """Convert `amount` from `base` to `target` without crashing on API outages."""
    rate, source = await get_conversion_rate(
        client, base, target, api_url, timeout=timeout
    )
    return {
        "amount": amount,
        "from": base.upper(),
        "to": target.upper(),
        "rate": rate,
        "converted": round(amount * rate, 2),
        "source": source,
    }


# ---------------------------------------------------------------------------
# Local mock server to demonstrate transient failures, timeouts, and outages
# ---------------------------------------------------------------------------
@contextmanager
def mock_currency_server():
    """Local test server: `/flaky` fails twice then succeeds; `/healthy` succeeds."""
    state = {"flaky_calls": 0}

    class CurrencyHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/healthy":
                self._send_json(200, {"base": "USD", "target": "INR", "rate": 84.45})
                return

            if self.path == "/flaky":
                state["flaky_calls"] += 1
                call_num = state["flaky_calls"]
                if call_num == 1:
                    # Simulate a temporary 503 outage on first attempt
                    self._send_json(503, {"error": "Service temporarily unavailable"})
                    return
                if call_num == 2:
                    # Simulate a slow response that triggers client timeout
                    time.sleep(1.2)
                    self._send_json(200, {"base": "USD", "target": "INR", "rate": 84.45})
                    return
                # Attempt 3 succeeds
                self._send_json(200, {"base": "USD", "target": "INR", "rate": 84.45})
                return

            self._send_json(404, {"error": "Not found"})

        def _send_json(self, status: int, body: dict[str, object]) -> None:
            payload = json.dumps(body).encode("utf-8")
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
                # Expected when the client closes the connection early due to timeout.
                return

        def log_message(self, format: str, *args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), CurrencyHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()


async def main() -> None:
    # For real external APIs, use default trust_env=True.
    # For the local 127.0.0.1 test server, trust_env=False avoids local proxy env vars.
    async with httpx.AsyncClient(trust_env=False) as client:
        with mock_currency_server() as base_url:
            print("=== 1. Healthy API ===")
            res1 = await convert_amount(
                client, 100.0, "USD", "INR", f"{base_url}/healthy", timeout=0.6
            )
            print("  Result:", res1, "\n")

            print("=== 2. Flaky API (503 -> Timeout -> 200 OK) ===")
            res2 = await convert_amount(
                client, 100.0, "USD", "INR", f"{base_url}/flaky", timeout=0.6
            )
            print("  Result:", res2, "\n")

        # Server is now closed -> simulates external currency service completely down
        print("=== 3. Service Completely Down (3 retries -> Local Fallback) ===")
        res3 = await convert_amount(
            client, 100.0, "USD", "INR", f"{base_url}/healthy", timeout=0.6
        )
        print("  Result:", res3)


if __name__ == "__main__":
    asyncio.run(main())
