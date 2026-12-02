import asyncio
import json
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import requests

# Simulated "kitchen prep time" per request (seconds).
# 5 sequential requests * 0.92s ≈ 4.6s-5.0s; 5 concurrent async requests < 1.0s.
KITCHEN_DELAY_SECONDS = 0.92


class KitchenHandler(BaseHTTPRequestHandler):
    """Simulates a slow external API / kitchen taking ~0.92s per order."""

    def do_GET(self) -> None:
        time.sleep(KITCHEN_DELAY_SECONDS)
        payload = json.dumps({"order": self.path, "status": "ready"}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: object) -> None:
        # Silence default HTTP server request logs so timing output stays clean.
        return


@contextmanager
def mock_kitchen_server():
    """Start a local threaded HTTP server in the background and yield 5 URLs."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), KitchenHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        urls = [f"http://127.0.0.1:{port}/dish-{i}" for i in range(1, 6)]
        yield urls
    finally:
        server.shutdown()
        server.server_close()


# ---------------------------------------------------------------------------
# 1. SYNCHRONOUS (Waiter stands in the kitchen waiting for each dish)
# ---------------------------------------------------------------------------
def fetch_all_sync(urls: list[str], *, local_only: bool = True) -> float:
    with requests.Session() as session:
        # Ignore system HTTP_PROXY for the local 127.0.0.1 mock server.
        session.trust_env = not local_only
        start = time.perf_counter()
        for i, url in enumerate(urls, start=1):
            response = session.get(url, timeout=10)
            response.raise_for_status()
            print(f"  [Sync ] Order {i} -> HTTP {response.status_code} ({response.json()['order']})")
        return time.perf_counter() - start


# ---------------------------------------------------------------------------
# 2. ASYNCHRONOUS (Waiter places all 5 orders, awaits them concurrently)
# ---------------------------------------------------------------------------
async def fetch_one_async(client: httpx.AsyncClient, url: str, order_num: int) -> None:
    response = await client.get(url, timeout=10)
    response.raise_for_status()
    print(f"  [Async] Order {order_num} -> HTTP {response.status_code} ({response.json()['order']})")


async def fetch_all_async(urls: list[str], *, local_only: bool = True) -> float:
    async with httpx.AsyncClient(trust_env=not local_only) as client:
        start = time.perf_counter()
        tasks = [fetch_one_async(client, url, i) for i, url in enumerate(urls, start=1)]
        await asyncio.gather(*tasks)
        return time.perf_counter() - start


def main() -> None:
    # To test against a real public endpoint instead (requires internet):
    # urls = [f"https://httpbin.org/delay/1?order={i}" for i in range(1, 6)]
    with mock_kitchen_server() as urls:
        print("=== 1. Synchronous (requests) ===")
        sync_time = fetch_all_sync(urls)
        print(f"Total Sync Time : {sync_time:.2f}s\n")

        print("=== 2. Asynchronous (httpx.AsyncClient) ===")
        async_time = asyncio.run(fetch_all_async(urls))
        print(f"Total Async Time: {async_time:.2f}s\n")

    speedup = sync_time / async_time
    print(f"Speedup: {speedup:.2f}x faster with async/await")


if __name__ == "__main__":
    main()
