import pxweb
import pytest
from pxweb.testing import FakePxWeb

import sistat
from sistat import Client, table_id

STATION = "METEOROLOGICAL STATION"


def test_table_id_normalisation() -> None:
    assert table_id("0156101S") == "0156101S.px"
    assert table_id("0156101s.PX") == "0156101S.px"


@pytest.mark.usefixtures("fake_transport")
def test_constructing_a_client_makes_no_request(fake: FakePxWeb) -> None:
    with Client():
        pass
    assert fake.requests == []


def test_client_identifies_itself_as_sistat(client: Client, fake: FakePxWeb) -> None:
    client.search("air")
    assert all(request.headers["User-Agent"].startswith("sistat-python/") for request in fake.requests)


def test_errors_are_the_pxweb_errors() -> None:
    assert (sistat.PxWebError, sistat.APIError, sistat.QueryError) == (pxweb.PxWebError, pxweb.APIError, pxweb.QueryError)


def test_search_is_case_and_accent_insensitive(client: Client) -> None:
    assert [table_info.id for table_info in client.search("AIR temperatures")] == ["0156101S.px"]
    assert [table_info.id for table_info in client.search("áir temperatures")] == ["0156101S.px"]
    assert len(client.search("unemployed persons")) == 3
    assert client.search("nothing like this") == []


def test_tables_are_fetched_once(client: Client, fake: FakePxWeb) -> None:
    client.search("air")
    client.search("unemployed")
    assert sum(request.url.path.endswith("/Data") for request in fake.requests) == 1


def test_tables_refresh_fetches_again(client: Client, fake: FakePxWeb) -> None:
    client.tables()
    client.tables(refresh=True)
    assert sum(request.url.path.endswith("/Data") for request in fake.requests) == 2


def test_tables_refresh_is_keyword_only(client: Client) -> None:
    with pytest.raises(TypeError):
        client.tables(True)  # type: ignore[call-arg]


def test_metadata_accepts_unnormalised_ids(client: Client, fake: FakePxWeb) -> None:
    metadata = client.metadata("0156101s")
    assert client.metadata("0156101S.PX") is metadata
    assert [variable.text for variable in metadata.variables] == [STATION, "PERIOD, YEAR", "MEASURE"]
    assert metadata.variables[0].code == "METEOROLOŠKA POSTAJA"
    assert metadata.variables[2].elimination
    assert sum(request.url.path.endswith("/0156101S.px") for request in fake.requests) == 1


def test_get_records_returns_long_records(client: Client) -> None:
    records = client.get_records("0156101s", {STATION: ["Ljubljana, Bežigrad", "11"], "PERIOD, YEAR": "top:2"})
    assert list(records[0]) == [STATION, "PERIOD, YEAR", "MEASURE", "value"]
    assert len(records) == 2 * 2 * 13
    [record] = [
        candidate
        for candidate in records
        if candidate[STATION] == "Maribor, Tabor" and candidate["PERIOD, YEAR"] == "1981-1990" and candidate["MEASURE"] == "January"
    ]
    assert record["value"] == -0.9


def test_get_records_with_codes_adds_a_code_key_per_variable(client: Client) -> None:
    [record] = client.get_records(
        "0156101S", {STATION: "Ljubljana, Bežigrad", "PERIOD, YEAR": "1981-1990", "MEASURE": "January"}, codes=True
    )
    assert set(record) == {
        STATION,
        f"{STATION}_code",
        "PERIOD, YEAR",
        "PERIOD, YEAR_code",
        "MEASURE",
        "MEASURE_code",
        "value",
    }
    assert record[STATION] == "Ljubljana, Bežigrad"
    assert record[f"{STATION}_code"] == "10"
    assert record["MEASURE"] == "January"
    assert record["MEASURE_code"] == "1"


@pytest.mark.live
def test_live_roundtrip() -> None:
    with Client() as client:
        assert len(client.tables()) > 1000
        [record] = client.get_records("0156101S", {STATION: "Ljubljana, Bežigrad", "PERIOD, YEAR": "2014", "MEASURE": "January"})
        assert record["value"] is not None
