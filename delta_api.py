import math
import time

import requests


BASE_URL = "https://api.india.delta.exchange"


class DeltaAPIError(Exception):
    pass


def to_number(value, default=None):
    try:
        value = float(value)

        if math.isfinite(value):
            return value

        return default

    except (TypeError, ValueError):
        return default


class DeltaClient:

    def __init__(self):
        self.base_url = BASE_URL

        self.headers = {
            "Accept": "application/json",
            "User-Agent": "AstraPaperScanner/2.0",
        }

    def get(self, path, params=None):
        url = self.base_url + path

        last_error = "Unknown API error"

        for attempt in range(2):
            try:
                response = requests.get(
                    url,
                    headers=self.headers,
                    params=params or {},
                    timeout=(5, 12),
                )

                if response.status_code == 429:
                    last_error = "Rate limit reached. कुछ देर बाद scan करें।"

                    if attempt == 0:
                        time.sleep(2)
                        continue

                    raise DeltaAPIError(last_error)

                if response.status_code >= 500:
                    last_error = (
                        f"Delta server error: HTTP {response.status_code}"
                    )

                    if attempt == 0:
                        time.sleep(1)
                        continue

                    raise DeltaAPIError(last_error)

                if response.status_code != 200:
                    raise DeltaAPIError(
                        f"HTTP {response.status_code} on {path}"
                    )

                try:
                    payload = response.json()

                except ValueError as exc:
                    raise DeltaAPIError(
                        f"Invalid JSON response on {path}"
                    ) from exc

                if not isinstance(payload, dict):
                    raise DeltaAPIError(
                        f"Invalid API response on {path}"
                    )

                if payload.get("success") is False:
                    error = payload.get("error", "Unknown API error")

                    if isinstance(error, dict):
                        error = error.get("code", "API request failed")

                    raise DeltaAPIError(
                        f"{path}: {error}"
                    )

                result = payload.get("result")

                if result is None:
                    raise DeltaAPIError(
                        f"No result returned by {path}"
                    )

                return result

            except requests.RequestException as exc:
                last_error = f"Network error: {exc}"

                if attempt == 0:
                    time.sleep(1)
                    continue

        raise DeltaAPIError(last_error)

    def get_all_perpetual_tickers(self):
        result = self.get(
            "/v2/tickers",
            {
                "contract_types": "perpetual_futures",
            },
        )

        if not isinstance(result, list):
            raise DeltaAPIError("Invalid perpetual ticker list")

        tickers = {}

        for item in result:
            if not isinstance(item, dict):
                continue

            symbol = str(item.get("symbol", "")).upper()

            contract_type = item.get("contract_type")

            if contract_type and contract_type != "perpetual_futures":
                continue

            if not symbol.endswith("USD"):
                continue

            if not symbol.isalnum():
                continue

            tickers[symbol] = item

        if not tickers:
            raise DeltaAPIError(
                "No perpetual futures tickers available"
            )

        return tickers

    def get_ticker(self, symbol):
        result = self.get(
            f"/v2/tickers/{symbol}"
        )

        if not isinstance(result, dict):
            raise DeltaAPIError(
                f"{symbol}: invalid ticker"
            )

        return result

    def get_product(self, symbol):
        result = self.get(
            f"/v2/products/{symbol}"
        )

        if not isinstance(result, dict):
            raise DeltaAPIError(
                f"{symbol}: invalid product metadata"
            )

        if result.get("contract_type") != "perpetual_futures":
            raise DeltaAPIError(
                f"{symbol}: perpetual contract नहीं है"
            )

        if result.get("state") != "live":
            raise DeltaAPIError(
                f"{symbol}: product live नहीं है"
            )

        if result.get("trading_status") not in (
            None,
            "operational",
        ):
            raise DeltaAPIError(
                f"{symbol}: product operational नहीं है"
            )

        if result.get("notional_type") != "vanilla":
            raise DeltaAPIError(
                f"{symbol}: unsupported contract type"
            )

        if result.get("is_quanto") is True:
            raise DeltaAPIError(
                f"{symbol}: quanto contract unsupported"
            )

        return result

    def get_candles(
        self,
        symbol,
        resolution,
        limit=200,
        snapshot_time=None,
    ):
        intervals = {
            "5m": 300,
            "15m": 900,
            "1h": 3600,
        }

        if resolution not in intervals:
            raise DeltaAPIError("Unsupported timeframe")

        interval = intervals[resolution]

        now = int(
            snapshot_time
            if snapshot_time is not None
            else time.time()
        )

        current_open = (now // interval) * interval

        end_time = current_open - 1
        start_time = current_open - (limit + 10) * interval

        result = self.get(
            "/v2/history/candles",
            {
                "symbol": symbol,
                "resolution": resolution,
                "start": start_time,
                "end": end_time,
            },
        )

        if not isinstance(result, list):
            raise DeltaAPIError(
                f"{symbol} {resolution}: invalid candle response"
            )

        normalized = {}

        for candle in result:
            if not isinstance(candle, dict):
                continue

            raw_time = candle.get(
                "time",
                candle.get("timestamp"),
            )

            timestamp = to_number(raw_time)

            if timestamp is None:
                continue

            while timestamp > 100000000000:
                timestamp /= 1000

            timestamp = int(timestamp)

            if timestamp >= current_open:
                continue

            open_price = to_number(candle.get("open"))
            high = to_number(candle.get("high"))
            low = to_number(candle.get("low"))
            close = to_number(candle.get("close"))
            volume = to_number(candle.get("volume"))

            values = [
                open_price,
                high,
                low,
                close,
                volume,
            ]

            if any(value is None for value in values):
                continue

            if min(open_price, high, low, close) <= 0:
                continue

            if volume < 0:
                continue

            if high < max(open_price, close):
                continue

            if low > min(open_price, close):
                continue

            normalized[timestamp] = {
                "time": timestamp,
                "open": open_price,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume,
            }

        candles = [
            normalized[key]
            for key in sorted(normalized)
        ][-limit:]

        if len(candles) < 100:
            raise DeltaAPIError(
                f"{symbol} {resolution}: "
                f"सिर्फ {len(candles)} valid candles मिलीं"
            )

        expected_time = current_open - interval

        if candles[-1]["time"] != expected_time:
            raise DeltaAPIError(
                f"{symbol} {resolution}: latest closed candle missing"
            )

        recent = candles[-100:]

        for previous, current in zip(recent, recent[1:]):
            if current["time"] - previous["time"] != interval:
                raise DeltaAPIError(
                    f"{symbol} {resolution}: candle history में gap है"
                )

        return candles

    def popular_coins(
        self,
        tickers,
        excluded,
        count=3,
    ):
        if count <= 0:
            return []

        ranked = []

        for symbol, ticker in tickers.items():
            if not symbol.endswith("USD"):
                continue

            coin = symbol[:-3]

            if coin in excluded:
                continue

            if coin in {
                "USDT",
                "USDC",
                "DAI",
                "USD",
            }:
                continue

            turnover = to_number(
                ticker.get("turnover_usd"),
                0,
            )

            price = to_number(
                ticker.get("close"),
                0,
            )

            if turnover <= 0 or price <= 0:
                continue

            ranked.append(
                (coin, turnover)
            )

        ranked.sort(
            key=lambda item: item[1],
            reverse=True,
        )

        return [
            coin
            for coin, _ in ranked[:count]
        ]
