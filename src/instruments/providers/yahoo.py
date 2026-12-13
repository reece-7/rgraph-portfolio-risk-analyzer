
"""Yahoo Finance metadata provider."""

from collections.abc import Mapping


class YahooMetadataProvider:

    name = "Yahoo Finance (via yfinance)"

    def fetch(self, symbol: str) -> dict:

        import yfinance as yf

        ticker = yf.Ticker(symbol)

        information = {}
        info_error = None

        try:
            response = ticker.get_info()

            if isinstance(response, Mapping):
                information.update(response)

        except Exception as exc:
            info_error = exc

        # Fallback to basic metadata when
        # the complete response is unavailable.

        if (
            not information.get("quoteType")
            or not information.get("currency")
        ):

            try:
                fast = ticker.get_fast_info()

                fields = (
                    ("quoteType", "quoteType"),
                    ("currency", "currency"),
                    ("exchange", "exchange"),
                )

                for fast_key, normal_key in fields:

                    if not information.get(normal_key):

                        value = fast.get(fast_key)

                        if value:
                            information[normal_key] = value

            except Exception:
                pass

        if (
            not information
            and info_error is not None
        ):
            raise RuntimeError(
                "Yahoo Finance metadata "
                "is currently unavailable"
            ) from info_error

        return information
