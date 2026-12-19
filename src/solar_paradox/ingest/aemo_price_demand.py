"""
Download AEMO "Aggregated price and demand" monthly CSV files.

AEMO publishes one CSV per region per month with the regional spot price (RRP)
and total demand for every settlement interval. Files look like:

    https://aemo.com.au/aemo/data/nem/priceanddemand/PRICE_AND_DEMAND_202611_QLD1.csv

Columns:
    REGION         NEM region id (QLD1, NSW1, VIC1, SA1, TAS1)
    SETTLEMENTDATE End of the interval, in NEM market time (AEST, UTC+10, no daylight saving)
    TOTALDEMAND    Regional demand in MW
    RRP            Regional reference price in AUD/MWh (can be negative)
    PERIODTYPE     TRADE (final) or other flags

This module is the first step of the pipeline: it lands raw files on disk,
untouched, so later layers (bronze/silver/gold in Databricks) can rebuild
everything from the original source.

Usage (from the repo root):
    python -m solar_paradox.ingest.aemo_price_demand --start 2019-01 --end 2026-11 --regions QLD1
"""

from __future__ import annotations

import argparse
import logging
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import requests

BASE_URL = "https://aemo.com.au/aemo/data/nem/priceanddemand"
VALID_REGIONS = ("QLD1", "NSW1", "VIC1", "SA1", "TAS1")
EXPECTED_COLUMNS = ["REGION", "SETTLEMENTDATE", "TOTALDEMAND", "RRP", "PERIODTYPE"]

# AEMO sometimes rejects requests without a browser-like User-Agent.
HEADERS = {"User-Agent": "Mozilla/5.0 (solar-paradox-qld portfolio project)"}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class YearMonth:
    """A calendar month, e.g. YearMonth(2026, 11) -> '202611'."""

    year: int
    month: int

    @classmethod
    def parse(cls, text: str) -> YearMonth:
        """Build a YearMonth from 'YYYY-MM' (e.g. '2026-11')."""
        year_str, month_str = text.split("-")
        ym = cls(int(year_str), int(month_str))
        if not 1 <= ym.month <= 12:
            raise ValueError(f"Invalid month in {text!r}")
        return ym

    def next(self) -> YearMonth:
        """Return the following month, rolling over the year in December."""
        if self.month == 12:
            return YearMonth(self.year + 1, 1)
        return YearMonth(self.year, self.month + 1)

    def as_key(self) -> str:
        """Return the 'YYYYMM' string AEMO uses in file names."""
        return f"{self.year:04d}{self.month:02d}"

    def __le__(self, other: YearMonth) -> bool:
        return (self.year, self.month) <= (other.year, other.month)


def month_range(start: YearMonth, end: YearMonth) -> list[YearMonth]:
    """
    List every month from start to end, both included.

    Example: 2026-11 -> 2027-01 gives [2026-11, 2026-12, 2027-01].
    """
    if not start <= end:
        raise ValueError("start must be before or equal to end")
    months = []
    current = start
    while current <= end:
        months.append(current)
        current = current.next()
    return months


def build_file_name(ym: YearMonth, region: str) -> str:
    """Return AEMO's file name for one region and month."""
    if region not in VALID_REGIONS:
        raise ValueError(f"Unknown region {region!r}. Use one of {VALID_REGIONS}")
    return f"PRICE_AND_DEMAND_{ym.as_key()}_{region}.csv"


def build_url(ym: YearMonth, region: str) -> str:
    """Return the full download URL for one region and month."""
    return f"{BASE_URL}/{build_file_name(ym, region)}"


def validate_header(first_line: str) -> None:
    """
    Check the CSV header matches what the pipeline expects.

    Failing early here is cheaper than discovering a format change
    three layers later in a dashboard.
    """
    columns = [c.strip().strip('"') for c in first_line.strip().split(",")]
    if columns != EXPECTED_COLUMNS:
        raise ValueError(f"Unexpected columns {columns}, expected {EXPECTED_COLUMNS}")


def download_file(
    ym: YearMonth,
    region: str,
    out_dir: Path,
    overwrite: bool = False,
    retries: int = 3,
    session: requests.Session | None = None,
) -> Path | None:
    """
    Download one monthly file into out_dir/region=<REGION>/.

    - Skips files already on disk unless overwrite=True (makes reruns cheap).
    - Retries network errors with a growing wait (1s, 2s, 4s...).
    - Validates the header before saving, so a broken file never lands.

    Returns the saved path, or None if AEMO has no file for that month.
    """
    target_dir = out_dir / f"region={region}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / build_file_name(ym, region)

    if target.exists() and not overwrite:
        logger.info("Skip (already downloaded): %s", target.name)
        return target

    http = session or requests.Session()
    url = build_url(ym, region)

    for attempt in range(1, retries + 1):
        try:
            response = http.get(url, headers=HEADERS, timeout=60)
            if response.status_code == 404:
                logger.warning("Not published yet: %s", url)
                return None
            response.raise_for_status()
            text = response.text
            validate_header(text.splitlines()[0])
            target.write_text(text, encoding="utf-8")
            logger.info("Saved %s (%d rows)", target.name, text.count("\n") - 1)
            return target
        except (requests.RequestException, ValueError, IndexError) as error:
            if attempt == retries:
                raise
            wait = 2 ** (attempt - 1)
            logger.warning("Attempt %d failed for %s (%s). Retrying in %ss", attempt, url, error, wait)
            time.sleep(wait)
    return None


def download_range(
    start: YearMonth,
    end: YearMonth,
    regions: list[str],
    out_dir: Path,
    overwrite: bool = False,
) -> list[Path]:
    """Download every month in [start, end] for every region. Returns saved paths."""
    saved = []
    with requests.Session() as session:
        for region in regions:
            for ym in month_range(start, end):
                path = download_file(ym, region, out_dir, overwrite=overwrite, session=session)
                if path:
                    saved.append(path)
                time.sleep(0.3)  # be polite to AEMO's servers
    return saved


def _default_end() -> str:
    """Last fully finished month, as 'YYYY-MM'."""
    today = date.today()
    year, month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    return f"{year:04d}-{month:02d}"


def main() -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(description="Download AEMO price & demand CSVs")
    parser.add_argument("--start", default="2019-01", help="First month, YYYY-MM")
    parser.add_argument("--end", default=_default_end(), help="Last month, YYYY-MM")
    parser.add_argument("--regions", nargs="+", default=["QLD1"], choices=VALID_REGIONS)
    parser.add_argument("--out-dir", default="data/raw/aemo/price_and_demand")
    parser.add_argument("--overwrite", action="store_true", help="Re-download existing files")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    saved = download_range(
        YearMonth.parse(args.start),
        YearMonth.parse(args.end),
        args.regions,
        Path(args.out_dir),
        overwrite=args.overwrite,
    )
    logger.info("Done: %d files in %s", len(saved), args.out_dir)


if __name__ == "__main__":
    main()
