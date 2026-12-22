from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import requests


class DeltaAPIError(Exception):
    """Raised when Delta Exchange API returns an error or unusable response."""


class DeltaExchangeClient:
    """
    Read-only Delta Exchange India REST client.

    This client only calls public/read endpoints.
    It does not contain any order placement code.
    """

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        base_url: str = "https://api.india.delta.exchange",
        timeout: int = 20,
    ) -> None:
        self.api_key = api_key
        self.api_secret = api_secret
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

        self.session = requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "User-Agent": "btc-eth-paper-scanner/1.0",
            }
        )

    def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any] | list[Any]:
        url = f"{self.base_url}{path}"

        try:
            response = self.session.get(
                url,
                params=params or {},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise DeltaAPIError(f"Network error: {exc}") from exc

        if response.status_code != 200:
            message = response.text[:500]
            raise DeltaAPIError(
                f"HTTP {response.status_code} from Delta API: {message}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise DeltaAPIError("Delta API ने valid JSON नहीं दिया।") from exc

        if isinstance(payload, dict) and payload.get("success") is False:
            raise DeltaAPIError(
                str(payload.get("error") or payload.get("message") or payload)
            )

        return payload

    @staticmethod
    def _extract_result(
        payload: dict[str, Any] | list[Any],
    ) -> Any:
        if isinstance(payload, dict) and "result" in payload:
            return payload["result"]
        return payload

    def get_products(
        self,
        contract_types: str | None = None,
        states: str = "live,upcoming",
        expiry: str | None = None,
        page_size: int = 200,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "states": states,
            "page_size": str(page_size),
        }

        if contract_types:
            params["contract_types"] = contract_types

        if expiry:
            params["expiry"] = expiry

        payload = self._get("/v2/products", params=params)
        result = self._extract_result(payload)

        if isinstance(result, list):
            return [item for item in result if isinstance(item, dict)]

        if isinstance(result, dict):
            for key in ("data", "products", "items"):
                if isinstance(result.get(key), list):
                    return [
                        item
                        for item in result[key]
                        if isinstance(item, dict)
                    ]

        return []

    def get_ticker(self, symbol: str) -> dict[str, Any]:
        payload = self._get(f"/v2/tickers/{symbol}")
        result = self._extract_result(payload)

        if isinstance(result, list):
            return result[0] if result else {}

        if isinstance(result, dict):
            return result

        return {}

    def get_tickers(
        self,
        contract_types: str | None = None,
        underlying_asset_symbols: str | None = None,
        expiry_date: str | None = None,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {}

        if contract_types:
            params["contract_types"] = contract_types

        if underlying_asset_symbols:
            params["underlying_asset_symbols"] = underlying_asset_symbols

        if expiry_date:
            params["expiry_date"] = expiry_date

        payload = self._get("/v2/tickers", params=params)
        result = self._extract_result(payload)

        if isinstance(result, list):
            return [item for item in result if isinstance(item, dict)]

        if isinstance(result, dict):
            for key in ("data", "tickers", "items"):
                if isinstance(result.get(key), list):
                    return [
                        item
                        for item in result[key]
                        if isinstance(item, dict)
                    ]

        return []

    def get_option_chain(
        self,
        underlying: str,
        expiry_date: str,
    ) -> list[dict[str, Any]]:
        return self.get_tickers(
            contract_types="call_options,put_options",
            underlying_asset_symbols=underlying,
            expiry_date=expiry_date,
        )

    def get_candles(
        self,
        symbol: str,
        resolution: str = "15m",
        limit: int = 150,
    ) -> list[dict[str, Any]]:
        """
        Read recent candles.

        Delta history/candles needs start and end Unix timestamps.
        The returned payload is normalized into dictionaries.
        """
        resolution_seconds = {
            "1m": 60,
            "3m": 180,
            "5m": 300,
            "15m": 900,
            "30m": 1800,
            "1h": 3600,
            "2h": 7200,
            "4h": 14400,
            "6h": 21600,
            "12h": 43200,
            "1d": 86400,
        }.get(resolution, 900)

        now = datetime.now(timezone.utc)
        end_ts = int(now.timestamp())
        start_ts = end_ts - (resolution_seconds * max(limit, 50))

        params = {
            "resolution": resolution,
            "symbol": symbol,
            "start": str(start_ts),
            "end": str(end_ts),
        }

        payload = self._get("/v2/history/candles", params=params)
        result = self._extract_result(payload)

        if isinstance(result, dict):
            for key in ("data", "candles", "items"):
                if isinstance(result.get(key), list):
                    result = result[key]
                    break

        if not isinstance(result, list):
            return []

        normalized: list[dict[str, Any]] = []

        for row in result:
            if isinstance(row, dict):
                normalized.append(row)
                continue

            if isinstance(row, (list, tuple)) and len(row) >= 5:
                normalized.append(
                    {
                        "timestamp": row[0],
                        "open": row[1],
                        "high": row[2],
                        "low": row[3],
                        "close": row[4],
                        "volume": row[5] if len(row) > 5 else 0,
                    }
                )

        return normalized[-limit:]

    def find_nearest_expiry(
        self,
        underlying: str,
    ) -> tuple[str | None, str | None]:
        """
        Return (API expiry date DD-MM-YYYY, display expiry).

        Products can use slightly different field names, so this method
        accepts common Delta response formats.
        """
        products = self.get_products(
            contract_types="call_options,put_options",
            states="live,upcoming",
            page_size=500,
        )

        today = datetime.now(timezone.utc).date()
        candidates: list[tuple[datetime.date, str]] = []

        for product in products:
            product_underlying = str(
                product.get("underlying_asset_symbol")
                or product.get("underlying_asset")
                or product.get("underlying")
                or ""
            ).upper()

            symbol = str(product.get("symbol") or "").upper()

            if underlying.upper() not in product_underlying:
                if not symbol.startswith(underlying.upper()):
                    continue

            raw_expiry = (
                product.get("expiry")
                or product.get("expiry_date")
                or product.get("settlement_time")
            )

            if not raw_expiry:
                continue

            parsed = self._parse_expiry(raw_expiry)

            if parsed and parsed >= today:
                candidates.append((parsed, parsed.strftime("%d-%m-%Y")))

        if not candidates:
            return None, None

        nearest_date, api_expiry = sorted(candidates, key=lambda x: x[0])[0]
        return api_expiry, nearest_date.isoformat()

    @staticmethod
    def _parse_expiry(value: Any):
        if isinstance(value, datetime):
            return value.date()

        text = str(value)

        formats = [
            "%Y-%m-%d",
            "%d-%m-%Y",
            "%Y/%m/%d",
            "%d/%m/%Y",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(text[: len(fmt)], fmt).date()
            except ValueError:
                continue

        return None
