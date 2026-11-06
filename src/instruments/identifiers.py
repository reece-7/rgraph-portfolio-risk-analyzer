
"""OpenFIGI v3 identifier reconciliation for rGraph.

Does not infer a trading venue from a Yahoo ticker suffix.
Does not silently select a result when multiple FIGIs are returned.
"""

import argparse
from dataclasses import asdict, dataclass
import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .market_identity import (
    YAHOO_SUFFIX_MARKETS,
    is_valid_isin,
)


OPENFIGI_MAPPING_URL = (
    "https://api.openfigi.com/v3/mapping"
)

ISIN_SHAPE = re.compile(
    r"[A-Z]{2}[A-Z0-9]{9}[0-9]\Z"
)

MIC_SHAPE = re.compile(
    r"[A-Z0-9]{4}\Z"
)


@dataclass(frozen=True)
class FigiCandidate:
    figi: str
    ticker: str | None
    name: str | None
    exch_code: str | None
    market_sector: str | None
    security_type: str | None
    security_type2: str | None
    composite_figi: str | None
    share_class_figi: str | None


@dataclass(frozen=True)
class FigiResolution:
    identifier: str
    identifier_type: str
    mic_code: str | None
    status: str
    candidates: tuple[FigiCandidate, ...]
    message: str


class OpenFIGIProvider:
    """OpenFIGI API provider; API key optional."""

    def __init__(
        self,
        api_key=None,
        timeout=15,
    ):
        self.api_key = (
            os.environ.get("OPENFIGI_API_KEY")
            if api_key is None
            else api_key
        )

        self.timeout = timeout

    def fetch(self, job: dict) -> dict:

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": (
                "rGraph-Instrument-Intelligence/1.0"
            ),
        }

        if self.api_key:
            headers["X-OPENFIGI-APIKEY"] = (
                self.api_key
            )

        request = Request(
            OPENFIGI_MAPPING_URL,
            data=json.dumps([job]).encode(
                "utf-8"
            ),
            headers=headers,
            method="POST",
        )

        try:
            with urlopen(
                request,
                timeout=self.timeout,
            ) as response:

                payload = json.load(response)

        except HTTPError as exc:

            if exc.code == 429:

                retry = exc.headers.get(
                    "Retry-After",
                    "unknown",
                )

                raise RuntimeError(
                    "OpenFIGI rate limit reached; "
                    f"retry after {retry} seconds."
                ) from exc

            raise RuntimeError(
                f"OpenFIGI HTTP error {exc.code}."
            ) from exc

        except (
            URLError,
            TimeoutError,
        ) as exc:

            raise RuntimeError(
                "OpenFIGI service is unreachable."
            ) from exc

        except (
            json.JSONDecodeError,
            UnicodeDecodeError,
        ) as exc:

            raise RuntimeError(
                "OpenFIGI returned invalid JSON."
            ) from exc

        if (
            not isinstance(payload, list)
            or len(payload) != 1
        ):
            raise RuntimeError(
                "Unexpected OpenFIGI mapping "
                "response format."
            )

        if not isinstance(
            payload[0],
            dict,
        ):
            raise RuntimeError(
                "Unexpected OpenFIGI "
                "mapping job result."
            )

        return payload[0]


def resolve_figi(
    identifier: str,
    identifier_type: str = "auto",
    mic_code: str | None = None,
    provider=None,
) -> FigiResolution:
    """
    Map ticker or ISIN to FIGI candidates.

    Multiple candidates remain ambiguous.
    Never automatically choose the first.
    """

    if (
        not isinstance(identifier, str)
        or not identifier.strip()
    ):
        raise ValueError(
            "Enter a non-empty ticker or ISIN."
        )

    value = identifier.strip().upper()

    if (
        len(value) > 80
        or any(
            char.isspace()
            for char in value
        )
    ):
        raise ValueError(
            "Use a single identifier, "
            "max 80 characters."
        )

    mode = identifier_type.upper()

    if mode not in {
        "AUTO",
        "TICKER",
        "ID_ISIN",
    }:
        raise ValueError(
            "identifier_type must be "
            "auto, TICKER or ID_ISIN."
        )

    if mode == "AUTO":
        mode = (
            "ID_ISIN"
            if ISIN_SHAPE.fullmatch(value)
            else "TICKER"
        )

    if (
        mode == "ID_ISIN"
        and not is_valid_isin(value)
    ):
        raise ValueError(
            "Invalid ISIN structure "
            "or check digit."
        )

    mic = (
        mic_code.strip().upper()
        if mic_code
        else None
    )

    if (
        mic
        and not MIC_SHAPE.fullmatch(mic)
    ):
        raise ValueError(
            "MIC must consist of four "
            "letters or digits."
        )

    # Yahoo symbols and OpenFIGI tickers
    # do not use identical namespaces.

    if (
        mode == "TICKER"
        and "." in value
    ):
        yahoo_suffix = (
            "."
            + value.rsplit(".", 1)[1]
        )

        if yahoo_suffix in (
            YAHOO_SUFFIX_MARKETS
        ):
            return FigiResolution(
                identifier=value,
                identifier_type=mode,
                mic_code=mic,
                status="needs_clarification",
                candidates=(),
                message=(
                    "Yahoo exchange suffix detected. "
                    "Supply a verified ISIN, or the "
                    "exchange-specific ticker together "
                    "with its official MIC. Removing "
                    "the suffix does not always yield "
                    "the OpenFIGI ticker."
                ),
            )

    # =========================
    # BUILD API REQUEST
    # =========================

    job = {
        "idType": mode,
        "idValue": value,
    }

    if mic:
        job["micCode"] = mic

    client = (
        provider
        if provider is not None
        else OpenFIGIProvider()
    )

    try:
        result = client.fetch(job)

    except Exception as exc:
        return FigiResolution(
            value,
            mode,
            mic,
            "provider_error",
            (),
            str(exc),
        )

    if not isinstance(result, dict):
        return FigiResolution(
            value,
            mode,
            mic,
            "provider_error",
            (),
            "OpenFIGI provider returned "
            "a non-object result.",
        )

    if result.get("error"):

        message = str(result["error"])

        status = (
            "not_found"
            if "no identifier found"
            in message.lower()
            else "provider_error"
        )

        return FigiResolution(
            value,
            mode,
            mic,
            status,
            (),
            message,
        )

    # =========================
    # PROCESS CANDIDATES
    # =========================

    rows = result.get("data", [])

    if not isinstance(rows, list):
        return FigiResolution(
            value,
            mode,
            mic,
            "provider_error",
            (),
            "OpenFIGI returned an invalid "
            "candidates list.",
        )

    candidates = []
    seen = set()

    for row in rows:

        if (
            not isinstance(row, dict)
            or not isinstance(
                row.get("figi"),
                str,
            )
        ):
            continue

        figi = row["figi"]

        if figi in seen:
            continue

        seen.add(figi)

        candidates.append(
            FigiCandidate(
                figi=figi,
                ticker=row.get("ticker"),
                name=row.get("name"),
                exch_code=row.get(
                    "exchCode"
                ),
                market_sector=row.get(
                    "marketSector"
                ),
                security_type=row.get(
                    "securityType"
                ),
                security_type2=row.get(
                    "securityType2"
                ),
                composite_figi=row.get(
                    "compositeFIGI"
                ),
                share_class_figi=row.get(
                    "shareClassFIGI"
                ),
            )
        )

    if not candidates:
        return FigiResolution(
            value,
            mode,
            mic,
            "not_found",
            (),
            str(
                result.get("warning")
                or "No FIGI candidates found."
            ),
        )

    if len(candidates) > 1:
        return FigiResolution(
            value,
            mode,
            mic,
            "ambiguous",
            tuple(candidates),
            (
                f"{len(candidates)} FIGI candidates "
                "found. No automatic choice "
                "was made."
            ),
        )

    return FigiResolution(
        value,
        mode,
        mic,
        "matched",
        tuple(candidates),
        (
            "One FIGI candidate found; "
            "check listing details before use."
        ),
    )


# =========================
# TERMINAL INTERFACE
# =========================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "OpenFIGI v3 identifier lookup"
        )
    )

    parser.add_argument(
        "identifier",
        help="ISIN or listing ticker",
    )

    parser.add_argument(
        "--type",
        default="auto",
        choices=[
            "auto",
            "TICKER",
            "ID_ISIN",
        ],
    )

    parser.add_argument(
        "--mic",
        default=None,
        help=(
            "Verified ISO 10383 MIC "
            "(optional)"
        ),
    )

    args = parser.parse_args()

    result = resolve_figi(
        args.identifier,
        args.type,
        args.mic,
    )

    display = asdict(result)

    # Show a manageable preview in the terminal,
    # while retaining all candidates in the result.

    display["candidate_count"] = len(
        result.candidates
    )

    display["candidates"] = (
        display["candidates"][:10]
    )

    display["displayed_candidates"] = len(
        display["candidates"]
    )

    print(
        json.dumps(
            display,
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
