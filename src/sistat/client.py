"""SiStat-specific client built on the generic PxWeb v1 layer."""

from __future__ import annotations

from collections.abc import Mapping
from importlib.metadata import version
from types import TracebackType
from typing import Any, Literal

import httpx
from pxweb import PxWebClient, Selection, TableInfo, TableMetadata, fold

API_ROOT = "https://pxweb.stat.si/SiStatData/api/v1"
DATABASE = "Data"
USER_AGENT = f"sistat-python/{version('sistat')}"


def table_id(table: str) -> str:
    """Returns the table id in canonical form, e.g. ``"0156101S.px"`` for ``"0156101S"`` or ``"0156101s.px"``.

    :param table: a table id, with or without the ``.px`` suffix, in any case.
    :returns: the id upper-cased, with the ``.px`` suffix.
    """
    t = table.strip()
    if t.lower().endswith(".px"):
        t = t[:-3]
    return t.upper() + ".px"


class Client:
    """Client for the SiStat database of the Statistical Office of Slovenia (SURS).

    >>> c = Client(lang="en")
    >>> c.search("air temperature")
    >>> records = c.get_records("0156101S", {"METEOROLOGICAL STATION": "Ljubljana, Bežigrad"})
    """

    def __init__(
        self,
        lang: Literal["en", "sl"] = "en",
        *,
        api_root: str = API_ROOT,
        timeout: float = 60.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        """Creates a client for the SiStat database.

        :param lang: language code to query in, ``"en"`` or ``"sl"``.
        :param api_root: root URL of the PxWeb API.
        :param timeout: request timeout in seconds.
        :param transport: HTTP transport to use instead of the default, e.g. a mock in tests.
        """
        self.px = PxWebClient(api_root, DATABASE, lang, timeout=timeout, transport=transport, user_agent=USER_AGENT)
        self._tables: list[TableInfo] | None = None

    @property
    def lang(self) -> str:
        """Returns the language code the client queries in, ``"en"`` or ``"sl"``."""
        return self.px.lang

    def close(self) -> None:
        """Closes the underlying HTTP connection; the client can't be used afterwards."""
        self.px.close()

    def __enter__(self) -> Client:
        """Returns this client, for use in a ``with`` block."""
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None) -> None:
        """Closes the client when the ``with`` block ends."""
        self.close()

    # -- discovery ----------------------------------------------------------

    def tables(self, *, refresh: bool = False) -> list[TableInfo]:
        """Returns every table in SiStat (one request, cached on the client).

        :param refresh: fetch the list again instead of using the cached one.
        :returns: the tables, excluding folders.
        """
        if self._tables is None or refresh:
            self._tables = [t for t in self.px.tables() if t.type == "t"]
        return self._tables

    def search(self, text: str) -> list[TableInfo]:
        """Returns the tables whose id or title contains every word of ``text`` (case- and accent-insensitive).

        :param text: space-separated words to look for.
        :returns: the matching tables; empty if none match.
        """
        words = fold(text).split()
        return [t for t in self.tables() if all(w in fold(f"{t.id} {t.text}") for w in words)]

    def metadata(self, table: str) -> TableMetadata:
        """Returns the variables and values of a table.

        :param table: a table id, with or without the ``.px`` suffix, in any case.
        :returns: the table's metadata.
        """
        return self.px.metadata(table_id(table))

    # -- data ---------------------------------------------------------------

    def get_records(
        self, table: str, selections: Mapping[str, Selection] | None = None, *, codes: bool = False
    ) -> list[dict[str, Any]]:  # Any: cell values are numbers, strings or None as the API returns them
        """Returns data as a list of dicts, one per cell (long format).

        ``selections`` maps a variable (code or English/Slovenian label, case-insensitive) to:

        - a value code or label, or a list of them: ``["Ljubljana, Bežigrad", "11"]``
        - a glob pattern over codes or labels: ``"2020*"``; ``"*"`` means all
        - ``"top:N"``: the first N values in the table's order

        Variables you don't mention are fully selected. Large queries are split
        automatically to respect the server's cell limit.

        For a DataFrame, pass the result to ``pandas.DataFrame(...)`` or ``polars.DataFrame(...)``.

        :param table: a table id, with or without the ``.px`` suffix, in any case.
        :param selections: which values to fetch per variable; ``None`` fetches everything.
        :param codes: use value codes instead of labels in the records.
        :returns: one dict per cell, keyed by variable, plus ``"value"``.
        """
        return self.px.get_records(table_id(table), selections, codes=codes)
