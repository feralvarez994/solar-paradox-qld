"""Unit tests for the AEMO download helpers. No network needed."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from solar_paradox.ingest.aemo_price_demand import (
    YearMonth,
    build_url,
    download_file,
    month_range,
    validate_header,
)
from solar_paradox.ingest.upload_to_volume import to_volume_path

FIXTURE = Path(__file__).parent / "fixtures" / "PRICE_AND_DEMAND_202611_QLD1.csv"


def test_parse_and_key():
    assert YearMonth.parse("2026-11").as_key() == "202611"


def test_parse_rejects_bad_month():
    with pytest.raises(ValueError):
        YearMonth.parse("2026-13")


def test_month_range_rolls_over_year():
    months = month_range(YearMonth(2026, 11), YearMonth(2027, 1))
    assert [m.as_key() for m in months] == ["202611", "202612", "202701"]


def test_month_range_rejects_reversed():
    with pytest.raises(ValueError):
        month_range(YearMonth(2027, 1), YearMonth(2026, 11))


def test_build_url():
    assert build_url(YearMonth(2026, 11), "QLD1") == (
        "https://aemo.com.au/aemo/data/nem/priceanddemand/PRICE_AND_DEMAND_202611_QLD1.csv"
    )


def test_build_url_rejects_unknown_region():
    with pytest.raises(ValueError):
        build_url(YearMonth(2026, 11), "WA1")


def test_validate_header_accepts_fixture():
    validate_header(FIXTURE.read_text().splitlines()[0])


def test_validate_header_rejects_changed_format():
    with pytest.raises(ValueError):
        validate_header("REGION,SETTLEMENTDATE,RRP")


def _fake_session(status: int, text: str = "") -> MagicMock:
    response = MagicMock(status_code=status, text=text)
    response.raise_for_status = MagicMock()
    session = MagicMock()
    session.get.return_value = response
    return session


def test_download_file_saves_into_region_folder(tmp_path):
    session = _fake_session(200, FIXTURE.read_text())
    path = download_file(YearMonth(2026, 11), "QLD1", tmp_path, session=session)
    assert path == tmp_path / "region=QLD1" / "PRICE_AND_DEMAND_202611_QLD1.csv"
    assert path.read_text() == FIXTURE.read_text()


def test_download_file_returns_none_when_not_published(tmp_path):
    session = _fake_session(404)
    assert download_file(YearMonth(2030, 1), "QLD1", tmp_path, session=session) is None


def test_download_file_skips_existing(tmp_path):
    session = _fake_session(200, FIXTURE.read_text())
    download_file(YearMonth(2026, 11), "QLD1", tmp_path, session=session)
    download_file(YearMonth(2026, 11), "QLD1", tmp_path, session=session)
    assert session.get.call_count == 1


def test_to_volume_path_keeps_partition_folders(tmp_path):
    file = tmp_path / "region=QLD1" / "X.csv"
    assert to_volume_path(file, tmp_path, "/Volumes/workspace/solar_paradox/raw/aemo/") == (
        "/Volumes/workspace/solar_paradox/raw/aemo/region=QLD1/X.csv"
    )
