from datetime import date

from fetcher.gsc_client import ROW_LIMIT, SearchConsoleClient


class _FakeResponse:
    def __init__(self, rows: list[dict]):
        self._rows = rows

    def raise_for_status(self):
        pass

    def json(self):
        return {"rows": self._rows}


class _FakeSession:
    """Simuleert de GSC API: geeft ROW_LIMIT rijen terug totdat er minder
    dan ROW_LIMIT overblijven, om paginering met startRow te testen."""

    def __init__(self, total_rows: int):
        self._total_rows = total_rows
        self.requested_start_rows: list[int] = []

    def post(self, url, json, timeout):
        start_row = json["startRow"]
        self.requested_start_rows.append(start_row)
        remaining = max(self._total_rows - start_row, 0)
        page_size = min(ROW_LIMIT, remaining)
        rows = [
            {"keys": ["2026-08-20", f"https://startel.nl/kennisbank/{i}"], "clicks": 1}
            for i in range(start_row, start_row + page_size)
        ]
        return _FakeResponse(rows)


def test_query_range_paginates_until_short_page():
    session = _FakeSession(total_rows=ROW_LIMIT + 100)
    client = SearchConsoleClient(session, "https://startel.nl/")

    rows = list(client.query_range(date(2026, 1, 1), date(2026, 1, 1)))

    assert len(rows) == ROW_LIMIT + 100
    assert session.requested_start_rows == [0, ROW_LIMIT]


def test_query_range_stops_on_empty_page():
    session = _FakeSession(total_rows=0)
    client = SearchConsoleClient(session, "https://startel.nl/")

    rows = list(client.query_range(date(2026, 1, 1), date(2026, 1, 1)))

    assert rows == []
    assert session.requested_start_rows == [0]
