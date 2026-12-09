"""Download GTFS static data from NTA and load it into Postgres.

Run from apps/api:
    uv run python -m app.scripts.import_gtfs              # download, import if changed
    uv run python -m app.scripts.import_gtfs --force      # import even if unchanged
    uv run python -m app.scripts.import_gtfs --local data # use an already-extracted folder
"""
import argparse
import asyncio
import csv
import hashlib
import tempfile
import time
import zipfile
from pathlib import Path

import asyncpg
import httpx

from app.core.config import settings

NEEDED_FILES = ["stops.txt", "routes.txt", "trips.txt", "stop_times.txt"]


def read_csv(path: Path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def opt(value: str | None) -> str | None:
    return value or None


def opt_int(value: str | None) -> int | None:
    return int(value) if value else None


TABLES = [
    (
        "gtfs_stops", "stops.txt",
        ["stop_id", "stop_code", "stop_name", "stop_lat", "stop_lon"],
        lambda r: (
            r["stop_id"], opt(r.get("stop_code")), r["stop_name"],
            float(r["stop_lat"]), float(r["stop_lon"]),
        ),
    ),
    (
        "gtfs_routes", "routes.txt",
        ["route_id", "agency_id", "route_short_name", "route_long_name"],
        lambda r: (
            r["route_id"], opt(r.get("agency_id")),
            r["route_short_name"], opt(r.get("route_long_name")),
        ),
    ),
    (
        "gtfs_trips", "trips.txt",
        ["trip_id", "route_id", "service_id", "direction_id", "trip_headsign"],
        lambda r: (
            r["trip_id"], r["route_id"], r["service_id"],
            opt_int(r.get("direction_id")), opt(r.get("trip_headsign")),
        ),
    ),
    (
        "gtfs_stop_times", "stop_times.txt",
        ["trip_id", "stop_sequence", "stop_id", "arrival_time", "departure_time"],
        lambda r: (
            r["trip_id"], int(r["stop_sequence"]), r["stop_id"],
            opt(r.get("arrival_time")), opt(r.get("departure_time")),
        ),
    ),
]

async def download(url: str, dest: Path, last_etag: str | None):
    """Stream the zip to disk. Returns (sha256, etag), or None if the server says 304."""
    headers = {"If-None-Match": last_etag} if last_etag else {}
    sha = hashlib.sha256()
    async with httpx.AsyncClient(follow_redirects=True, timeout=None) as client:
        async with client.stream("GET", url, headers=headers) as resp:
            if resp.status_code == 304:
                return None
            
            resp.raise_for_status()
            with open(dest, "wb") as f:
                async for chunk in resp.aiter_bytes(1 << 20):
                    f.write(chunk)
                    sha.update(chunk)
            return sha.hexdigest(), resp.headers.get("etag")

# TODO: Refactor hardcoded SQL queries for better maintainability.
async def load(conn: asyncpg.Connection, data_dir: Path) -> tuple[int, float]:
    await conn.execute("TRUNCATE gtfs_stop_times, gtfs_trips, gtfs_routes, gtfs_stops")

    copy_metrics: dict[str, tuple[int, float]] = {}
    for table, filename, columns, to_row in TABLES:
        start = time.perf_counter()

        status = await conn.copy_records_to_table(
            table,
            records=(to_row(r) for r in read_csv(data_dir / filename)),
            columns=columns,
        )
        elapsed = time.perf_counter() - start
        count = int(status.split()[1])  # PostgreSQL returns "COPY <row count>".

        if count == 0:  # raising inside the transaction rolls everything back
            raise RuntimeError(f"{table} is empty after import, aborting")

        copy_metrics[table] = count, elapsed
        print(f"{table}: {count:,} rows in {elapsed:.1f}s")

    return copy_metrics["gtfs_stop_times"]


async def main(force: bool, local: str | None) -> None:
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(dsn)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            if local:
                data_dir, sha, etag, source = Path(local), "local", None, f"local:{local}"
            else:
                source = settings.gtfs_url
                last = await conn.fetchrow(
                    "SELECT sha256, etag, source_url FROM gtfs_imports ORDER BY id DESC LIMIT 1"
                )
                # only reuse the old ETag/hash if it came from the same URL
                same_source = last is not None and last["source_url"] == source
                last_etag = last["etag"] if same_source and not force else None

                print(f"Downloading {source} ...")

                zip_path = tmp_dir / "gtfs.zip"
                result = await download(source, zip_path, last_etag)
                if result is None:
                    print("Server says the file is unchanged. Nothing to do.")
                    return
                
                sha, etag = result

                if same_source and last["sha256"] == sha and not force:
                    print("GTFS data unchanged since last import. Nothing to do.")
                    return

                data_dir = tmp_dir / "gtfs"
                with zipfile.ZipFile(zip_path) as zf:
                    missing = [n for n in NEEDED_FILES if n not in zf.namelist()]
                    if missing:
                        raise RuntimeError(f"zip is missing files: {missing}")
                    for name in NEEDED_FILES:
                        zf.extract(name, data_dir)

            async with conn.transaction():
                stop_times_rows, stop_times_copy_seconds = await load(conn, data_dir)
                await conn.execute(
                    """
                    INSERT INTO gtfs_imports (
                        source_url, sha256, etag, stop_times_rows, stop_times_copy_seconds
                    ) VALUES ($1, $2, $3, $4, $5)
                    """,
                    source, sha, etag, stop_times_rows, stop_times_copy_seconds,
                )
            await conn.execute("ANALYZE")
            print("Import complete.")
    finally:
        await conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="import even if unchanged")
    parser.add_argument("--local", help="folder with already-extracted GTFS files")
    args = parser.parse_args()
    asyncio.run(main(args.force, args.local))
