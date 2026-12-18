import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from pxweb import PxWebClient
from pxweb.testing import FakePxWeb

import sistat.client
from sistat import Client

FIXTURES = Path(__file__).parent / "fixtures"
TABLE = "0156101S.px"


def load(name: str) -> Any:  # Any: parsed JSON, shape unknown until a consumer validates it
    """Returns the parsed JSON of the named file in the fixtures directory."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def make_fake(**kwargs: Any) -> FakePxWeb:  # Any: options forwarded as-is to FakePxWeb
    """Returns recorded SiStat responses (stations 10,11 x first 2 periods x 13 measures) served as database ``Data``."""
    return FakePxWeb(
        "Data",
        tables=load("tables.json"),
        metadata={TABLE: load("meta_0156101S.json")},
        data={TABLE: load("data_0156101S.json")},
        **kwargs,
    )


@pytest.fixture
def fake() -> FakePxWeb:
    """Returns a fake PxWeb server holding the recorded SiStat responses."""
    return make_fake()


@pytest.fixture
def fake_transport(fake: FakePxWeb, monkeypatch: pytest.MonkeyPatch) -> None:
    """Makes every ``Client`` talk to the fake server, by patching the ``PxWebClient`` it builds."""

    def build_pxweb_client(*args: Any, **kwargs: Any) -> PxWebClient:  # Any: forwarded as-is to PxWebClient
        """Returns a real ``PxWebClient`` whose transport is the fake server."""
        return PxWebClient(*args, transport=httpx.MockTransport(fake), **kwargs)

    monkeypatch.setattr(sistat.client, "PxWebClient", build_pxweb_client)


@pytest.fixture
def client(fake_transport: None) -> Iterator[Client]:
    """Yields a client wired to the fake server, closed afterwards."""
    with Client() as client:
        yield client
