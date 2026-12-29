"""SiStat-specific client built on the generic PxWeb v1 layer."""

from __future__ import annotations

from collections.abc import Mapping
from importlib.metadata import version
from types import TracebackType
from typing import Any, Literal

from pxweb import PxWebClient, Selection, TableInfo, TableMetadata, fold

API_ROOT = "https://pxweb.stat.si/SiStatData/api/v1"
DATABASE = "Data"
USER_AGENT = f"sistat-python/{version('sistat')}"


def table_id(table: str) -> str:
    """Returns the table id in canonical form, e.g. ``"0156101S.px"`` for ``"0156101S"`` or ``"0156101s.px"``.

    :param table: a table id, with or without the ``.px`` suffix, in any case.
    :returns: the id upper-cased, with the ``.px`` suffix.
    """
    stripped_id = table.strip()
    if stripped_id.lower().endswith(".px"):
        stripped_id = stripped_id[:-3]
    return stripped_id.upper() + ".px"


class Client:
    """Client for the SiStat database of the Statistical Office of Slovenia (SURS).

    >>> client = Client(lang="en")
    >>> client.search("air temperature")
    >>> records = client.get_records("0156101S", {"METEOROLOGICAL STATION": "Ljubljana, Bežigrad"})
    """

    def __init__(
        self,
        lang: Literal["en", "sl"] = "en",
        *,
        api_root: str = API_ROOT,
        timeout: float = 60.0,
    ) -> None:
        """Creates a client for the SiStat database.

        :param lang: language code to query in, ``"en"`` or ``"sl"``.
        :param api_root: root URL of the PxWeb API.
        :param timeout: request timeout in seconds.
        """
        self._pxweb_client = PxWebClient(api_root, DATABASE, lang, timeout=timeout, user_agent=USER_AGENT)
        self._tables: list[TableInfo] | None = None

    @property
    def lang(self) -> str:
        """Returns the language code the client queries in, ``"en"`` or ``"sl"``."""
        return self._pxweb_client.lang

    def close(self) -> None:
        """Closes the underlying HTTP connection; the client can't be used afterwards."""
        self._pxweb_client.close()

    def __enter__(self) -> Client:
        """Returns this client, for use in a ``with`` block."""
        return self

    def __exit__(
        self, exception_type: type[BaseException] | None, exception: BaseException | None, traceback: TracebackType | None
    ) -> None:
        """Closes the client when the ``with`` block ends."""
        self.close()

    # -- discovery ----------------------------------------------------------

    def tables(self, *, refresh: bool = False) -> list[TableInfo]:
        """Returns every table in SiStat (one request, cached on the client).

        :param refresh: fetch the list again instead of using the cached one.
        :returns: the tables, excluding folders.
        """
        if self._tables is None or refresh:
            self._tables = [table_info for table_info in self._pxweb_client.tables() if table_info.type == "t"]
        return self._tables

    def search(self, text: str) -> list[TableInfo]:
        """Returns the tables whose id or title contains every word of ``text`` (case- and accent-insensitive).

        :param text: space-separated words to look for.
        :returns: the matching tables; empty if none match.
        """
        words = fold(text).split()
        return [table_info for table_info in self.tables() if all(word in fold(f"{table_info.id} {table_info.text}") for word in words)]

    def metadata(self, table: str) -> TableMetadata:
        """Returns the variables and values of a table.

        :param table: a table id, with or without the ``.px`` suffix, in any case.
        :returns: the table's metadata.
        """
        return self._pxweb_client.metadata(table_id(table))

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
        :param codes: also add a ``<variable>_code`` key per variable with the raw value code;
            the label keys stay as they are.
        :returns: one dict per cell, keyed by variable label, plus ``"value"``; with ``codes=True``
            also a ``<variable>_code`` key per variable.
        """
        return self._pxweb_client.get_records(table_id(table), selections, codes=codes)
