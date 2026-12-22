from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def _to_float_series(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").astype(float)


def ema(series: pd.Series, period: int = 20) -> pd.Series:
    values = _to_float_series(series)
    return values.ewm(span=period, adjust=False, min_periods=period).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    values = _to_float_series(series)
    delta = values.diff()

    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    average_gain = gain.ewm(
        alpha=1 / period,
        min_periods=period,
        adjust=False,
    ).mean()

    average_loss = loss.ewm(
        alpha=1 / period,
        min_periods=period,
        adjust=False,
    ).mean()

    relative_strength = average_gain / average_loss.replace(0, np.nan)
    result = 100 - (100 / (1 + relative_strength))

    return result.fillna(50.0)


def vwap(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    volume: pd.Series,
) -> pd.Series:
    high_values = _to_float_series(high)
    low_values = _to_float_series(low)
    close_values = _to_float_series(close)
    volume_values = _to_float_series(volume).fillna(0)

    typical_price = (high_values + low_values + close_values) / 3
    cumulative_volume = volume_values.cumsum()
    cumulative_value = (typical_price * volume_values).cumsum()

    result = cumulative_value / cumulative_volume.replace(0, np.nan)

    return result.ffill()


def atr(
    high: pd.Series,
    low: pd.Series,
    close: pd.Series,
    period: int = 14,
) -> pd.Series:
    high_values = _to_float_series(high)
    low_values = _to_float_series(low)
    close_values = _to_float_series(close)

    previous_close = close_values.shift(1)

    true_range = pd.concat(
        [
            high_values - low_values,
            (high_values - previous_close).abs(),
            (low_values - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    return true_range.ewm(
        alpha=1 / period,
        min_periods=period,
        adjust=False,
    ).mean()


def candles_to_dataframe(
    candles: list[dict[str, Any]],
) -> pd.DataFrame:
    if not candles:
        return pd.DataFrame()

    df = pd.DataFrame(candles)

    rename_map = {
        "time": "timestamp",
        "t": "timestamp",
        "o": "open",
        "h": "high",
        "l": "low",
        "c": "close",
        "v": "volume",
    }

    df = df.rename(columns=rename_map)

    required_columns = ["open", "high", "low", "close"]

    for column in required_columns:
        if column not in df.columns:
            return pd.DataFrame()

    if "volume" not in df.columns:
        df["volume"] = 0.0

    for column in ["open", "high", "low", "close", "volume"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df = df.dropna(subset=required_columns).reset_index(drop=True)

    if len(df) < 20:
        return pd.DataFrame()

    return df


def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    result = df.copy()

    result["ema_9"] = ema(result["close"], 9)
    result["ema_21"] = ema(result["close"], 21)
    result["rsi_14"] = rsi(result["close"], 14)
    result["vwap"] = vwap(
        high=result["high"],
        low=result["low"],
        close=result["close"],
        volume=result["volume"],
    )
    result["atr_14"] = atr(
        high=result["high"],
        low=result["low"],
        close=result["close"],
        period=14,
    )

    return result


def classify_trend(df: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {
            "trend": "UNKNOWN",
            "score": 0.0,
            "close": None,
            "ema_9": None,
            "ema_21": None,
            "rsi": None,
            "vwap": None,
            "atr": None,
        }

    latest = df.iloc[-1]

    close = float(latest["close"])
    ema_9_value = float(latest["ema_9"])
    ema_21_value = float(latest["ema_21"])
    rsi_value = float(latest["rsi_14"])
    vwap_value = float(latest["vwap"])
    atr_value = float(latest["atr_14"])

    bullish_points = 0.0
    bearish_points = 0.0

    if close > ema_9_value:
        bullish_points += 1.0
    else:
        bearish_points += 1.0

    if ema_9_value > ema_21_value:
        bullish_points += 1.5
    else:
        bearish_points += 1.5

    if close > vwap_value:
        bullish_points += 1.0
    else:
        bearish_points += 1.0

    if rsi_value >= 55:
        bullish_points += 1.0
    elif rsi_value <= 45:
        bearish_points += 1.0

    if bullish_points >= bearish_points + 1:
        trend = "BULLISH"
        trend_score = bullish_points
    elif bearish_points >= bullish_points + 1:
        trend = "BEARISH"
        trend_score = bearish_points
    else:
        trend = "SIDEWAYS"
        trend_score = max(bullish_points, bearish_points)

    return {
        "trend": trend,
        "score": trend_score,
        "close": close,
        "ema_9": ema_9_value,
        "ema_21": ema_21_value,
        "rsi": rsi_value,
        "vwap": vwap_value,
        "atr": atr_value,
    }
