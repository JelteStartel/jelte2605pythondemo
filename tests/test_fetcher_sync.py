from datetime import date

from fetcher.sync import backfill_window, daily_window, fetch_rows, transform_row


def test_daily_window_is_last_seven_days_ending_yesterday():
    today = date(2026, 8, 27)
    start, end = daily_window(today)
    assert end == date(2026, 8, 26)
    assert start == date(2026, 8, 20)
    assert (end - start).days == 6  # 7 dagen inclusief beide uiteinden


def test_backfill_window_is_sixteen_months_ending_yesterday():
    today = date(2026, 8, 27)
    start, end = backfill_window(today)
    assert end == date(2026, 8, 26)
    assert start == date(2025, 4, 26)


def test_transform_row_normalizes_url_and_maps_fields():
    raw = {
        "keys": ["2026-08-20", "https://Startel.nl/kennisbank/foo/?utm=1"],
        "clicks": 12,
        "impressions": 340,
        "ctr": 0.0353,
        "position": 4.2,
    }
    row = transform_row(raw)
    assert row.url == "https://startel.nl/kennisbank/foo"
    assert row.datum == "2026-08-20"
    assert row.clicks == 12
    assert row.impressies == 340
    assert row.ctr == 0.0353
    assert row.positie == 4.2


class _FakeGscClient:
    def __init__(self, pages: list[list[dict]]):
        self._pages = pages

    def query_range(self, start_date, end_date):
        for page in self._pages:
            yield from page


def test_fetch_rows_transforms_every_raw_row():
    fake_client = _FakeGscClient(
        [
            [
                {"keys": ["2026-08-20", "https://startel.nl/kennisbank/a"], "clicks": 1, "impressions": 10, "ctr": 0.1, "position": 3.0},
                {"keys": ["2026-08-20", "https://startel.nl/kennisbank/b"], "clicks": 2, "impressions": 20, "ctr": 0.1, "position": 3.0},
            ]
        ]
    )
    rows = list(fetch_rows(fake_client, date(2026, 8, 20), date(2026, 8, 20)))
    assert [r.url for r in rows] == [
        "https://startel.nl/kennisbank/a",
        "https://startel.nl/kennisbank/b",
    ]
