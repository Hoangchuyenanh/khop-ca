"""Measure real HTTP imports with 100 equal-amount orders and isolated client sessions."""

import argparse
import json
import math
import statistics
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.cookiejar import CookieJar
from threading import Barrier


def workload(credits):
    boundary = "KhopCaBenchmarkBoundary"
    orders = "order_id,created_at,amount_vnd,note\n" + "".join(
        f"KB{i:03},2026-11-28T11:20:00,120000,{note}\n"
        for i, note in enumerate(
            ["Hai suất chay giao cổng trường"]
            + [f"Cơm sườn nướng lấy ở quầy món số {i}" for i in range(99)]
        )
    )
    transactions = "transaction_id,booked_at,direction,amount_vnd,memo\n"
    transactions += "BENCH,2026-11-28T11:39:00,credit,120000,2 phan khong thit giao cong\n"
    transactions += "".join(
        f"TX{i},2026-11-28T11:40:00,credit,120000,lấy cơm thịt ở quầy phần số {i}\n"
        for i in range(1, credits)
    )
    parts = []
    for field, csv_data in (("orders", orders), ("transactions", transactions)):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{field}.csv"'
                     f"\r\nContent-Type: text/csv\r\n\r\n{csv_data}\r\n")
    return boundary, ("".join(parts) + f"--{boundary}--\r\n").encode("utf-8")


def measure_client(url, runs, credits, barrier):
    client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    boundary, body = workload(credits)
    times = []
    version = "new"
    try:
        for trial in range(runs + 2):
            request = urllib.request.Request(f"{url}/imports", data=body, headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}", "X-Khopca-Version": version,
            })
            barrier.wait(timeout=60)
            started = time.perf_counter()
            with client.open(request, timeout=60) as response:
                state = json.load(response)
            elapsed = time.perf_counter() - started
            version = state["version"]
            match = state["matches"][0]
            if (not state["model_available"] or len(state["orders"]) != 100 or len(state["matches"]) != credits
                    or not any(candidate["semantic_score"] is not None for candidate in match["candidates"])):
                raise RuntimeError("Import did not perform the requested semantic workload.")
            if trial >= 2:
                times.append(elapsed)
    except Exception:
        barrier.abort()
        raise
    finally:
        if version != "new":
            delete = urllib.request.Request(f"{url}/sessions", headers={"X-Khopca-Version": version}, method="DELETE")
            with client.open(delete, timeout=10):
                pass
    return times


def measure(base_url: str, runs: int, credits: int = 1, clients: int = 1) -> dict:
    url = base_url.rstrip("/")
    with urllib.request.urlopen(f"{url}/readyz", timeout=20) as response:
        if not json.load(response)["ready"]:
            raise RuntimeError("E5 is not ready.")
    barrier = Barrier(clients)
    with ThreadPoolExecutor(max_workers=clients) as pool:
        workers = [pool.submit(measure_client, url, runs, credits, barrier) for _ in range(clients)]
        times = [duration for worker in workers for duration in worker.result()]
    return {
        "requests": len(times), "runs_per_client": runs, "clients": clients, "warmups_per_client": 2,
        "orders": 100, "credits_per_import": credits,
        "median_ms": round(statistics.median(times) * 1000, 1),
        "p95_ms": round(sorted(times)[math.ceil(0.95 * len(times)) - 1] * 1000, 1),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--credits", type=int, choices=range(1, 101), metavar="1..100", default=1)
    parser.add_argument("--clients", type=int, choices=range(1, 4), metavar="1..3", default=1)
    args = parser.parse_args()
    if args.runs < 1:
        parser.error("--runs must be positive")
    print(json.dumps(measure(args.base_url, args.runs, args.credits, args.clients), indent=2))
