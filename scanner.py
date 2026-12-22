from __future__ import annotations

import math
from typing import Any

import pandas as pd

from delta_api import DeltaAPIError, DeltaExchangeClient
from indicators import calculate_indicators, candles_to_dataframe, classify_trend


def first_value(item: dict[str, Any], keys: list[str], default: Any = None) -> Any:
    for key in keys:
        value = item.get(key)
        if value is not None and value != "":
            return value
    return default


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
        if math.isnan(number) or math.isinf(number):
            return default
        return number
    except (TypeError, ValueError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def normalize_option_ticker(
    ticker: dict[str, Any],
    coin: str,
) -> dict[str, Any]:
    symbol = str(
        first_value(ticker, ["symbol", "product_symbol"], "")
    )

    contract_type = str(
        first_value(
            ticker,
            ["contract_type", "type", "option_type"],
            "",
        )
    ).lower()

    if "call" in contract_type or symbol.upper().startswith("C-"):
        side = "CE"
    elif "put" in contract_type or symbol.upper().startswith("P-"):
        side = "PE"
    else:
        side = ""

    strike = safe_float(
        first_value(
            ticker,
            ["strike_price", "strike", "strikePrice"],
            0,
        )
    )

    premium = safe_float(
        first_value(
            ticker,
            ["mark_price", "mark", "close", "last_price", "price"],
            0,
        )
    )

    bid = safe_float(
        first_value(ticker, ["best_bid", "bid", "quotes.best_bid"], premium)
    )

    ask = safe_float(
        first_value(ticker, ["best_ask", "ask", "quotes.best_ask"], premium)
    )

    volume = safe_float(
        first_value(
            ticker,
            ["volume", "volume_24h", "turnover", "daily_volume"],
            0,
        )
    )

    open_interest = safe_float(
        first_value(
            ticker,
            ["open_interest", "oi", "openInterest"],
            0,
        )
    )

    iv = safe_float(
        first_value(
            ticker,
            ["implied_volatility", "iv", "impliedVolatility"],
            0,
        )
    )

    delta = safe_float(
        first_value(
            ticker,
            ["delta", "greeks.delta", "option_delta"],
            0,
        )
    )

    expiry = str(
        first_value(
            ticker,
            ["expiry", "expiry_date", "settlement_time"],
            "",
        )
    )

    return {
        "coin": coin,
        "symbol": symbol,
        "side": side,
        "strike": strike,
        "premium": premium,
        "bid": bid,
        "ask": ask,
        "volume": volume,
        "oi": open_interest,
        "iv": iv,
        "delta": delta,
        "expiry": expiry,
    }


def normalize_chain(
    tickers: list[dict[str, Any]],
    coin: str,
) -> pd.DataFrame:
    rows = [
        normalize_option_ticker(ticker, coin)
        for ticker in tickers
    ]

    rows = [
        row
        for row in rows
        if row["side"] in {"CE", "PE"} and row["strike"] > 0
    ]

    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(rows)

    return df.sort_values(
        by=["strike", "side"],
        ascending=[True, True],
    ).reset_index(drop=True)


def make_chain_display(
    chain_df: pd.DataFrame,
    spot: float,
    max_rows: int = 15,
) -> pd.DataFrame:
    if chain_df.empty:
        return pd.DataFrame()

    strikes = (
        chain_df[["strike"]]
        .drop_duplicates()
        .assign(distance=lambda x: (x["strike"] - spot).abs())
        .sort_values("distance")
        .head(max_rows)["strike"]
        .tolist()
    )

    selected = chain_df[chain_df["strike"].isin(strikes)].copy()

    calls = (
        selected[selected["side"] == "CE"]
        .set_index("strike")
        .reindex(strikes)
    )

    puts = (
        selected[selected["side"] == "PE"]
        .set_index("strike")
        .reindex(strikes)
    )

    output_rows: list[dict[str, Any]] = []

    for strike in strikes:
        call_row = calls.loc[strike] if strike in calls.index else None
        put_row = puts.loc[strike] if strike in puts.index else None

        def value(row: Any, column: str) -> Any:
            if row is None:
                return 0
            try:
                return row[column]
            except (KeyError, TypeError):
                return 0

        output_rows.append(
            {
                "Strike": strike,
                "CE Premium": value(call_row, "premium"),
                "PE Premium": value(put_row, "premium"),
                "CE OI": value(call_row, "oi"),
                "PE OI": value(put_row, "oi"),
                "CE Volume": value(call_row, "volume"),
                "PE Volume": value(put_row, "volume"),
                "CE IV": value(call_row, "iv"),
                "PE IV": value(put_row, "iv"),
                "CE Delta": value(call_row, "delta"),
                "PE Delta": value(put_row, "delta"),
            }
        )

    display = pd.DataFrame(output_rows)

    numeric_columns = [
        "Strike",
        "CE Premium",
        "PE Premium",
        "CE OI",
        "PE OI",
        "CE Volume",
        "PE Volume",
        "CE IV",
        "PE IV",
        "CE Delta",
        "PE Delta",
    ]

    for column in numeric_columns:
        display[column] = pd.to_numeric(
            display[column],
            errors="coerce",
        ).fillna(0)

    return display


def infer_lot_size(
    option_row: dict[str, Any],
    product_rows: list[dict[str, Any]] | None = None,
) -> float:
    value = first_value(
        option_row,
        ["contract_size", "lot_size", "size"],
        None,
    )

    if value is not None:
        return max(safe_float(value, 1.0), 1.0)

    if product_rows:
        for product in product_rows:
            if str(product.get("symbol", "")) == str(
                option_row.get("symbol", "")
            ):
                product_lot = first_value(
                    product,
                    ["contract_size", "lot_size", "contract_value"],
                    1,
                )
                return max(safe_float(product_lot, 1.0), 1.0)

    return 1.0


def choose_setup(
    chain_df: pd.DataFrame,
    spot: float,
    trend_info: dict[str, Any],
    expiry: str,
    risk_budget: float,
) -> dict[str, Any] | None:
    if chain_df.empty or spot <= 0:
        return None

    trend = trend_info.get("trend", "UNKNOWN")

    if trend == "BULLISH":
        preferred_side = "CE"
    elif trend == "BEARISH":
        preferred_side = "PE"
    else:
        return None

    side_df = chain_df[chain_df["side"] == preferred_side].copy()

    if side_df.empty:
        return None

    side_df["distance"] = (side_df["strike"] - spot).abs()
    side_df = side_df.sort_values(
        by=["distance", "volume", "oi"],
        ascending=[True, False, False],
    )

    candidates: list[dict[str, Any]] = []

    for _, row in side_df.head(12).iterrows():
        premium = safe_float(row.get("premium"), 0)
        volume = safe_float(row.get("volume"), 0)
        oi = safe_float(row.get("oi"), 0)
        iv = safe_float(row.get("iv"), 0)
        delta = safe_float(row.get("delta"), 0)
        strike = safe_float(row.get("strike"), 0)

        if premium <= 0 or strike <= 0:
            continue

        distance_ratio = abs(strike - spot) / spot

        if distance_ratio > 0.12:
            continue

        liquidity_score = 0.0

        if volume > 0:
            liquidity_score += 1.0

        if oi > 0:
            liquidity_score += 1.0

        if premium >= max(1.0, spot * 0.00005):
            liquidity_score += 1.0

        delta_quality = 0.0
        absolute_delta = abs(delta)

        if 0.25 <= absolute_delta <= 0.75:
            delta_quality = 2.0
        elif 0.15 <= absolute_delta <= 0.85:
            delta_quality = 1.0

        proximity_score = max(0.0, 2.0 - distance_ratio * 20)
        trend_score = safe_float(trend_info.get("score"), 0)

        total_score = (
            liquidity_score
            + delta_quality
            + proximity_score
            + trend_score
        )

        candidates.append(
            {
                "coin": row.get("coin", ""),
                "side": preferred_side,
                "symbol": row.get("symbol", ""),
                "strike": strike,
                "premium": premium,
                "volume": volume,
                "oi": oi,
                "iv": iv,
                "delta": delta,
                "expiry": expiry,
                "score": total_score,
                "distance_ratio": distance_ratio,
            }
        )

    if not candidates:
        return None

    best = sorted(
        candidates,
        key=lambda item: item["score"],
        reverse=True,
    )[0]

    if best["score"] < 6.0:
        return None

    entry = best["premium"]
    stop_loss = max(entry * 0.72, 0.01)
    target_1 = entry * 1.25
    target_2 = entry * 1.50

    risk_per_unit = max(entry - stop_loss, 0.01)
    lot_size = 1.0

    quantity = math.floor(
        risk_budget / (risk_per_unit * lot_size)
    )

    quantity = max(quantity, 1)

    max_loss = risk_per_unit * quantity * lot_size
    reward_to_target_2 = (target_2 - entry) * quantity * lot_size
    risk_reward = reward_to_target_2 / max_loss if max_loss else 0

    entry_low = entry * 0.98
    entry_high = entry * 1.03

    return {
        "coin": best["coin"],
        "side": best["side"],
        "symbol": best["symbol"],
        "strike": best["strike"],
        "expiry": best["expiry"],
        "trend": trend,
        "entry_zone": f"{entry_low:.4f} - {entry_high:.4f}",
        "entry_price": round(entry, 6),
        "stop_loss": round(stop_loss, 6),
        "target_1": round(target_1, 6),
        "target_2": round(target_2, 6),
        "quantity": quantity,
        "lot_size": lot_size,
        "max_loss": round(max_loss, 2),
        "risk_reward": f"1:{risk_reward:.2f}",
        "score": round(best["score"], 2),
        "delta": round(best["delta"], 4),
        "iv": round(best["iv"], 4),
        "oi": round(best["oi"], 2),
        "volume": round(best["volume"], 2),
    }


def scan_market(
    client: DeltaExchangeClient,
    coins: list[str],
    timeframe: str,
    candle_limit: int,
    risk_budget: float,
    max_setups: int = 3,
) -> dict[str, Any]:
    market_summary: list[dict[str, Any]] = []
    chain_tables: dict[str, pd.DataFrame] = {}
    setups: list[dict[str, Any]] = []
    errors: list[str] = []

    for coin in coins:
        try:
            perpetual_symbol = f"{coin}USD"

            ticker = client.get_ticker(perpetual_symbol)
            spot = safe_float(
                first_value(
                    ticker,
                    [
                        "spot_price",
                        "mark_price",
                        "close",
                        "last_price",
                        "price",
                    ],
                    0,
                )
            )

            candles = client.get_candles(
                symbol=perpetual_symbol,
                resolution=timeframe,
                limit=candle_limit,
            )

            candle_df = candles_to_dataframe(candles)
            indicator_df = calculate_indicators(candle_df)
            trend_info = classify_trend(indicator_df)

            if spot <= 0:
                spot = safe_float(trend_info.get("close"), 0)

            market_summary.append(
                {
                    "Coin": coin,
                    "Spot": spot,
                    "Trend": trend_info.get("trend", "UNKNOWN"),
                    "RSI": round(
                        safe_float(trend_info.get("rsi"), 0),
                        2,
                    ),
                    "EMA 9": round(
                        safe_float(trend_info.get("ema_9"), 0),
                        2,
                    ),
                    "EMA 21": round(
                        safe_float(trend_info.get("ema_21"), 0),
                        2,
                    ),
                    "VWAP": round(
                        safe_float(trend_info.get("vwap"), 0),
                        2,
                    ),
                    "ATR": round(
                        safe_float(trend_info.get("atr"), 0),
                        2,
                    ),
                }
            )

            expiry_api, expiry_display = client.find_nearest_expiry(coin)

            if not expiry_api:
                errors.append(f"{coin}: nearest option expiry नहीं मिली।")
                continue

            chain_tickers = client.get_option_chain(
                underlying=coin,
                expiry_date=expiry_api,
            )

            chain_df = normalize_chain(
                tickers=chain_tickers,
                coin=coin,
            )

            chain_tables[coin] = make_chain_display(
                chain_df=chain_df,
                spot=spot,
                max_rows=15,
            )

            setup = choose_setup(
                chain_df=chain_df,
                spot=spot,
                trend_info=trend_info,
                expiry=expiry_display or expiry_api,
                risk_budget=risk_budget,
            )

            if setup:
                setups.append(setup)

        except DeltaAPIError as exc:
            errors.append(f"{coin}: {exc}")
        except Exception as exc:
            errors.append(f"{coin}: data processing error: {exc}")

    setups = sorted(
        setups,
        key=lambda item: safe_float(item.get("score"), 0),
        reverse=True,
    )[:max_setups]

    return {
        "market_summary": market_summary,
        "chains": chain_tables,
        "setups": setups,
        "errors": errors,
    }
