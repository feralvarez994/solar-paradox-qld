"""
Upload the raw CSV files to a Databricks Unity Catalog Volume.

Why this step exists: Databricks Free Edition limits outbound internet access,
so instead of downloading from AEMO inside Databricks, we download locally
(or in GitHub Actions) and push the files into a Volume. The bronze notebook
then picks them up with Auto Loader.

Authentication uses the standard Databricks environment variables:
    DATABRICKS_HOST   e.g. https://<your-workspace>.cloud.databricks.com
    DATABRICKS_TOKEN  a personal access token (User settings > Developer)

Usage:
    python -m solar_paradox.ingest.upload_to_volume \
        --local-dir data/raw/aemo/price_and_demand \
        --volume-path /Volumes/workspace/solar_paradox/raw/aemo/price_and_demand
"""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from databricks.sdk import WorkspaceClient

logger = logging.getLogger(__name__)


def list_local_files(local_dir: Path) -> list[Path]:
    """Return every CSV under local_dir (subfolders included), sorted for stable logs."""
    return sorted(local_dir.rglob("*.csv"))


def to_volume_path(file: Path, local_dir: Path, volume_root: str) -> str:
    """
    Map a local file to its destination in the Volume, keeping subfolders.

    data/raw/.../region=QLD1/X.csv -> /Volumes/.../region=QLD1/X.csv
    Keeping 'region=QLD1' folders lets Spark read the region as a partition.
    """
    relative = file.relative_to(local_dir).as_posix()
    return f"{volume_root.rstrip('/')}/{relative}"


def upload(local_dir: Path, volume_root: str, overwrite: bool = False) -> int:
    """Upload all CSVs to the Volume. Returns the number of files uploaded."""
    client = WorkspaceClient()  # reads DATABRICKS_HOST / DATABRICKS_TOKEN
    count = 0
    for file in list_local_files(local_dir):
        destination = to_volume_path(file, local_dir, volume_root)
        with file.open("rb") as handle:
            client.files.upload(destination, handle, overwrite=overwrite)
        logger.info("Uploaded %s", destination)
        count += 1
    return count


def main() -> None:
    """Command line entry point."""
    parser = argparse.ArgumentParser(description="Upload raw files to a Databricks Volume")
    parser.add_argument("--local-dir", default="data/raw/aemo/price_and_demand")
    parser.add_argument(
        "--volume-path",
        default="/Volumes/workspace/solar_paradox/raw/aemo/price_and_demand",
    )
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    total = upload(Path(args.local_dir), args.volume_path, overwrite=args.overwrite)
    logger.info("Done: %d files uploaded", total)


if __name__ == "__main__":
    main()
