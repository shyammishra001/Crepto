import math

import pandas as pd


def ema(series, period):
    return series.ewm(
        span=period,
        adjust=False,
        min_periods=period,
    ).mean()


def wilder(series, period):
    return series.ewm(
        alpha=1 / period,
        adjust=False,
        min_periods=period,
    ).mean()


def calculate_rsi(close, period=14):
    change = close.diff()

    gain = change.clip(lower=0)
    loss = -change.clip(upper=0)

    avg_gain = wilder(gain, period)
    avg_loss = wilder(loss, period)

    rs = avg_gain / avg_loss.where(avg_loss != 0)

    rsi = 100 - (100 / (1 + rs))

    rsi = rsi.mask(
        (avg_loss == 0) & (avg_gain > 0),
        100,
    )

    rsi = rsi.mask(
        (avg_gain == 0) & (avg_loss > 0),
        0,
    )

    rsi = rsi.mask(
        (avg_gain == 0) & (avg_loss == 0),
        50,
    )

    return rsi


def true_range(df):
    previous_close = df["close"].shift(1)

    return pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - previous_close).abs(),
            (df["low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)


def calculate_atr(df, period=14):
    return wilder(
        true_range(df),
        period,
    )


def calculate_adx(df, period=14):
    up_move = df["high"].diff()
    down_move = -df["low"].diff()

    plus_dm = up_move.where(
        (up_move > down_move) & (up_move > 0),
        0.0,
    )

    minus_dm = down_move.where(
        (down_move > up_move) & (down_move > 0),
        0.0,
    )

    atr = calculate_atr(df, period)

    denominator = atr.where(atr > 0)

    plus_di = 100 * wilder(
        plus_dm,
        period,
    ) / denominator

    minus_di = 100 * wilder(
        minus_dm,
        period,
    ) / denominator

    total_di = plus_di + minus_di

    dx = 100 * (
        plus_di - minus_di
    ).abs() / total_di.where(total_di > 0)

    dx = dx.mask(total_di == 0, 0)

    adx = wilder(dx, period)

    return adx, plus_di, minus_di


def calculate_vwap(df, window=50):
    typical_price = (
        df["high"]
        + df["low"]
        + df["close"]
    ) / 3

    price_volume = typical_price * df["volume"]

    volume_sum = df["volume"].rolling(window).sum()

    return (
        price_volume.rolling(window).sum()
        / volume_sum.where(volume_sum > 0)
    )


def calculate_macd(close):
    fast = ema(close, 12)
    slow = ema(close, 26)

    macd_line = fast - slow
    signal_line = ema(macd_line, 9)

    histogram = macd_line - signal_line

    return macd_line, signal_line, histogram


def volatility_label(atr_pct):
    if atr_pct < 0.15:
        return "VERY LOW"

    if atr_pct < 0.50:
        return "LOW"

    if atr_pct < 1.20:
        return "MEDIUM"

    if atr_pct < 2.50:
        return "HIGH"

    return "EXTREME"


def calculate_indicators(candles):
    df = pd.DataFrame(candles)

    required = [
        "time",
        "open",
        "high",
        "low",
        "close",
        "volume",
    ]

    if df.empty:
        raise ValueError("Empty candle data")

    if not all(col in df.columns for col in required):
        raise ValueError("Required candle fields missing")

    df = df[required].copy()

    for column in required:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

    df = (
        df.dropna()
        .sort_values("time")
        .drop_duplicates("time")
        .reset_index(drop=True)
    )

    if len(df) < 100:
        raise ValueError("Minimum 100 candles required")

    df["ema9"] = ema(df["close"], 9)
    df["ema21"] = ema(df["close"], 21)
    df["ema50"] = ema(df["close"], 50)

    df["rsi"] = calculate_rsi(
        df["close"],
        14,
    )

    df["atr"] = calculate_atr(df, 14)

    df["atr_pct"] = (
        df["atr"] / df["close"]
    ) * 100

    df["vwap"] = calculate_vwap(
        df,
        window=50,
    )

    (
        df["macd"],
        df["macd_signal"],
        df["macd_hist"],
    ) = calculate_macd(df["close"])

    (
        df["adx"],
        df["plus_di"],
        df["minus_di"],
    ) = calculate_adx(df)

    df["average_volume"] = (
        df["volume"]
        .shift(1)
        .rolling(20)
        .mean()
    )

    df["volume_ratio"] = (
        df["volume"]
        / df["average_volume"].where(
            df["average_volume"] > 0
        )
    )

    df["support"] = (
        df["low"]
        .shift(1)
        .rolling(20)
        .min()
    )

    df["resistance"] = (
        df["high"]
        .shift(1)
        .rolling(20)
        .max()
    )

    df["swing_low"] = (
        df["low"]
        .rolling(5)
        .min()
    )

    df["swing_high"] = (
        df["high"]
        .rolling(5)
        .max()
    )

    df["momentum"] = (
        df["close"].pct_change(5) * 100
    )

    df["ema21_slope"] = (
        df["ema21"]
        - df["ema21"].shift(3)
    )

    return df


def analyze_timeframe(candles):
    df = calculate_indicators(candles)

    latest = df.iloc[-1]
    previous = df.iloc[-2]

    fields = [
        "open",
        "high",
        "low",
        "close",
        "ema9",
        "ema21",
        "ema50",
        "rsi",
        "atr",
        "atr_pct",
        "vwap",
        "adx",
        "plus_di",
        "minus_di",
        "macd",
        "macd_signal",
        "macd_hist",
        "volume",
        "volume_ratio",
        "support",
        "resistance",
        "swing_low",
        "swing_high",
        "momentum",
        "ema21_slope",
    ]

    for field in fields:
        value = float(latest[field])

        if not math.isfinite(value):
            raise ValueError(
                f"Indicator unavailable: {field}"
            )

    if latest["atr"] <= 0:
        raise ValueError("ATR is zero or invalid")

    close = float(latest["close"])
    ema9_value = float(latest["ema9"])
    ema21_value = float(latest["ema21"])
    ema50_value = float(latest["ema50"])

    bullish = 0
    bearish = 0

    comparisons = [
        close - ema9_value,
        ema9_value - ema21_value,
        ema21_value - ema50_value,
        close - float(latest["vwap"]),
        float(latest["ema21_slope"]),
    ]

    for value in comparisons:
        if value > 0:
            bullish += 1

        elif value < 0:
            bearish += 1

    if bullish >= 4:
        trend = "BULLISH"

    elif bearish >= 4:
        trend = "BEARISH"

    else:
        trend = "SIDEWAYS"

    breakout_up = (
        close > latest["resistance"]
        and latest["volume_ratio"] >= 1.2
    )

    breakout_down = (
        close < latest["support"]
        and latest["volume_ratio"] >= 1.2
    )

    result = {
        field: float(latest[field])
        for field in fields
    }

    result.update(
        {
            "time": int(latest["time"]),
            "trend": trend,
            "bullish_points": bullish,
            "bearish_points": bearish,
            "breakout_up": bool(breakout_up),
            "breakout_down": bool(breakout_down),
            "previous_hist": float(previous["macd_hist"]),
            "previous_rsi": float(previous["rsi"]),
            "volatility_label": volatility_label(
                float(latest["atr_pct"])
            ),
        }
    )

    return result
