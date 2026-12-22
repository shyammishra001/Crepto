import math
import statistics
import time

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING

from delta_api import DeltaClient, to_number
from indicators import analyze_timeframe, volatility_label


def round_tick(value, tick_size, upward=False):
    value = Decimal(str(value))
    tick = Decimal(str(tick_size))

    if tick <= 0:
        raise ValueError("Invalid tick size")

    mode = ROUND_CEILING if upward else ROUND_FLOOR

    units = (value / tick).to_integral_value(
        rounding=mode
    )

    return float(units * tick)


def error_row(coin, message):
    return {
        "coin": coin,
        "symbol": f"{coin}USD",
        "signal": "WAIT",
        "bias": "UNKNOWN",
        "confidence": None,
        "error": str(message),
        "reasons": [],
        "warnings": [str(message)],
    }


def trend_direction(trend):
    if trend == "BULLISH":
        return 1

    if trend == "BEARISH":
        return -1

    return 0


def calculate_bias(tf5, tf15, tf60):
    value = (
        trend_direction(tf5["trend"]) * 1
        + trend_direction(tf15["trend"]) * 2
        + trend_direction(tf60["trend"]) * 3
    )

    if value >= 2:
        return "BULLISH"

    if value <= -2:
        return "BEARISH"

    return "NEUTRAL"


def calculate_confidence(
    tf5,
    tf15,
    tf60,
    bias,
    rr,
    spread_pct,
):
    parts = {
        "Multi-timeframe trend": 0,
        "EMA alignment": 0,
        "RSI momentum": 0,
        "MACD momentum": 0,
        "VWAP confirmation": 0,
        "Volume confirmation": 0,
        "ADX strength": 0,
        "Volatility quality": 0,
        "Market structure": 0,
        "Net risk reward": 0,
        "Spread quality": 0,
    }

    if bias == "NEUTRAL":
        return 1, parts

    bullish = bias == "BULLISH"

    if tf5["trend"] == bias:
        parts["Multi-timeframe trend"] += 5

    if tf15["trend"] == bias:
        parts["Multi-timeframe trend"] += 10

    if tf60["trend"] == bias:
        parts["Multi-timeframe trend"] += 10

    if bullish:
        ema_aligned = (
            tf15["ema9"]
            > tf15["ema21"]
            > tf15["ema50"]
        )

        ema_partial = (
            tf15["ema9"] > tf15["ema21"]
        )

        rsi_good = 52 <= tf15["rsi"] <= 70
        rsi_partial = 48 <= tf15["rsi"] <= 75

        macd_good = tf15["macd_hist"] > 0

        macd_improving = (
            tf15["macd_hist"] > tf15["previous_hist"]
        )

        vwap_good = (
            tf15["close"] > tf15["vwap"]
        )

        di_good = (
            tf15["plus_di"] > tf15["minus_di"]
        )

        breakout = tf15["breakout_up"]

        structure_good = (
            tf15["close"] > tf15["ema21"]
            and tf15["momentum"] > 0
        )

    else:
        ema_aligned = (
            tf15["ema9"]
            < tf15["ema21"]
            < tf15["ema50"]
        )

        ema_partial = (
            tf15["ema9"] < tf15["ema21"]
        )

        rsi_good = 30 <= tf15["rsi"] <= 48
        rsi_partial = 25 <= tf15["rsi"] <= 52

        macd_good = tf15["macd_hist"] < 0

        macd_improving = (
            tf15["macd_hist"] < tf15["previous_hist"]
        )

        vwap_good = (
            tf15["close"] < tf15["vwap"]
        )

        di_good = (
            tf15["minus_di"] > tf15["plus_di"]
        )

        breakout = tf15["breakout_down"]

        structure_good = (
            tf15["close"] < tf15["ema21"]
            and tf15["momentum"] < 0
        )

    if ema_aligned:
        parts["EMA alignment"] = 10

    elif ema_partial:
        parts["EMA alignment"] = 5

    if rsi_good:
        parts["RSI momentum"] = 8

    elif rsi_partial:
        parts["RSI momentum"] = 4

    if macd_good:
        parts["MACD momentum"] += 5

    if macd_improving:
        parts["MACD momentum"] += 3

    if vwap_good:
        parts["VWAP confirmation"] = 7

    volume_ratio = tf15["volume_ratio"]

    if volume_ratio >= 1.5:
        parts["Volume confirmation"] = 10

    elif volume_ratio >= 1:
        parts["Volume confirmation"] = 7

    elif volume_ratio >= 0.7:
        parts["Volume confirmation"] = 4

    if tf15["adx"] >= 25 and di_good:
        parts["ADX strength"] = 8

    elif tf15["adx"] >= 18 and di_good:
        parts["ADX strength"] = 4

    atr_pct = tf15["atr_pct"]

    if 0.15 <= atr_pct <= 1.5:
        parts["Volatility quality"] = 6

    elif 0.08 <= atr_pct <= 2.5:
        parts["Volatility quality"] = 3

    if breakout:
        parts["Market structure"] = 8

    elif structure_good:
        parts["Market structure"] = 5

    if rr >= 2:
        parts["Net risk reward"] = 6

    elif rr >= 1.5:
        parts["Net risk reward"] = 4

    elif rr >= 1:
        parts["Net risk reward"] = 2

    if spread_pct is not None:
        if spread_pct <= 0.05:
            parts["Spread quality"] = 4

        elif spread_pct <= 0.15:
            parts["Spread quality"] = 2

    score = sum(parts.values())

    return max(1, min(100, int(score))), parts


def build_trade_plan(
    price,
    bias,
    tf15,
    product,
    settings,
):
    atr = tf15["atr"]

    tick_size = to_number(
        product.get("tick_size")
    )

    contract_value = to_number(
        product.get("contract_value")
    )

    if not tick_size or tick_size <= 0:
        raise ValueError("Product tick size unavailable")

    if not contract_value or contract_value <= 0:
        raise ValueError("Product contract value unavailable")

    if bias == "NEUTRAL":
        return None

    long_trade = bias == "BULLISH"

    sign = 1 if long_trade else -1

    entry_low = round_tick(
        price - atr * 0.10,
        tick_size,
        upward=False,
    )

    entry_high = round_tick(
        price + atr * 0.10,
        tick_size,
        upward=True,
    )

    if entry_low <= 0:
        raise ValueError("Invalid entry zone")

    if long_trade:
        entry = entry_high

        raw_stop = min(
            entry - atr * 1.4,
            tf15["swing_low"] - atr * 0.15,
        )

        stop_loss = round_tick(
            raw_stop,
            tick_size,
            upward=False,
        )

    else:
        entry = entry_low

        raw_stop = max(
            entry + atr * 1.4,
            tf15["swing_high"] + atr * 0.15,
        )

        stop_loss = round_tick(
            raw_stop,
            tick_size,
            upward=True,
        )

    distance = abs(entry - stop_loss)

    if distance <= 0:
        raise ValueError("Invalid stop distance")

    if stop_loss <= 0:
        raise ValueError("Invalid stop price")

    target_1 = round_tick(
        entry + sign * distance * 1.25,
        tick_size,
        upward=not long_trade,
    )

    target_2 = round_tick(
        entry + sign * distance * 2.5,
        tick_size,
        upward=not long_trade,
    )

    target_3 = round_tick(
        entry + sign * distance * 3.5,
        tick_size,
        upward=not long_trade,
    )

    if min(target_1, target_2, target_3) <= 0:
        raise ValueError("Invalid target prices")

    if long_trade:
        valid_order = (
            stop_loss < entry_low
            <= entry
            < target_1
            < target_2
            < target_3
        )

    else:
        valid_order = (
            target_3
            < target_2
            < target_1
            < entry
            <= entry_high
            < stop_loss
        )

    if not valid_order:
        raise ValueError("Trade levels invalid after tick rounding")

    capital = settings["capital"]
    risk_pct = settings["risk_pct"]
    usd_inr = settings["usd_inr"]
    leverage = settings["leverage"]

    risk_budget = capital * risk_pct / 100

    cost_rate = settings["cost_bps"] / 10000

    estimated_cost_per_coin = entry * cost_rate

    total_risk_per_coin = (
        distance + estimated_cost_per_coin
    )

    net_reward_t2_per_coin = (
        abs(target_2 - entry)
        - estimated_cost_per_coin
    )

    rr = (
        net_reward_t2_per_coin
        / total_risk_per_coin
    )

    risk_per_contract_inr = (
        total_risk_per_coin
        * contract_value
        * usd_inr
    )

    margin_per_contract = (
        entry
        * contract_value
        * usd_inr
        / leverage
    )

    if risk_per_contract_inr <= 0:
        raise ValueError("Risk per contract invalid")

    if margin_per_contract <= 0:
        raise ValueError("Margin calculation invalid")

    quantity_by_risk = math.floor(
        risk_budget / risk_per_contract_inr
    )

    quantity_by_capital = math.floor(
        capital / margin_per_contract
    )

    quantity = min(
        quantity_by_risk,
        quantity_by_capital,
    )

    exchange_limit = to_number(
        product.get("position_size_limit")
    )

    if exchange_limit is not None and exchange_limit > 0:
        quantity = min(
            quantity,
            int(exchange_limit),
        )

    quantity = max(0, quantity)

    estimated_risk = (
        quantity * risk_per_contract_inr
    )

    coin_quantity = quantity * contract_value

    margin_inr = (
        quantity * margin_per_contract
    )

    profit_t2 = (
        net_reward_t2_per_coin
        * coin_quantity
        * usd_inr
    )

    return {
        "entry": entry,
        "entry_low": entry_low,
        "entry_high": entry_high,
        "stop_loss": stop_loss,
        "target_1": target_1,
        "target_2": target_2,
        "target_3": target_3,
        "quantity": quantity,
        "contract_value": contract_value,
        "coin_quantity": coin_quantity,
        "estimated_risk": round(estimated_risk, 2),
        "margin_inr": round(margin_inr, 2),
        "profit_t2": round(profit_t2, 2),
        "rr": rr,
        "stop_atr": distance / atr,
        "risk_budget": risk_budget,
    }


def scan_coin(coin, settings, snapshot_time):
    client = DeltaClient()

    symbol = f"{coin}USD"

    try:
        product = client.get_product(symbol)

        unit = str(
            product.get("contract_unit_currency", "")
        ).upper()

        if unit != coin:
            raise ValueError(
                f"Unsupported contract unit: {unit}"
            )

        quote_asset = product.get("quoting_asset") or {}

        if quote_asset.get("symbol") != "USD":
            raise ValueError(
                "Only USD quoted products supported"
            )

        limit = settings["candle_limit"]

        tf5 = analyze_timeframe(
            client.get_candles(
                symbol,
                "5m",
                limit,
                snapshot_time,
            )
        )

        tf15 = analyze_timeframe(
            client.get_candles(
                symbol,
                "15m",
                limit,
                snapshot_time,
            )
        )

        tf60 = analyze_timeframe(
            client.get_candles(
                symbol,
                "1h",
                limit,
                snapshot_time,
            )
        )

        ticker = client.get_ticker(symbol)

        price = to_number(ticker.get("close"))

        if price is None or price <= 0:
            raise ValueError("Current futures price unavailable")

        spot = to_number(
            ticker.get("spot_price")
        )

        oi = to_number(
            ticker.get("oi")
        )

        turnover = to_number(
            ticker.get("turnover_usd")
        )

        quotes = ticker.get("quotes") or {}

        if not isinstance(quotes, dict):
            quotes = {}

        bid = to_number(quotes.get("best_bid"))
        ask = to_number(quotes.get("best_ask"))

        spread_pct = None

        if (
            bid is not None
            and ask is not None
            and bid > 0
            and ask >= bid
        ):
            midpoint = (ask + bid) / 2

            spread_pct = (
                (ask - bid) / midpoint
            ) * 100

        bias = calculate_bias(tf5, tf15, tf60)

        plan = build_trade_plan(
            price,
            bias,
            tf15,
            product,
            settings,
        )

        rr = plan["rr"] if plan else 0.0

        confidence, parts = calculate_confidence(
            tf5,
            tf15,
            tf60,
            bias,
            rr,
            spread_pct,
        )

        reasons = []
        warnings = []

        reasons.append(
            f"5m {tf5['trend']}, "
            f"15m {tf15['trend']}, "
            f"1h {tf60['trend']}."
        )

        reasons.append(
            f"RSI {tf15['rsi']:.1f}, "
            f"ADX {tf15['adx']:.1f}."
        )

        if tf15["close"] > tf15["vwap"]:
            reasons.append(
                "15m close rolling VWAP के ऊपर है।"
            )
        else:
            reasons.append(
                "15m close rolling VWAP के नीचे है।"
            )

        if tf15["macd_hist"] > 0:
            reasons.append("MACD momentum positive है।")

        elif tf15["macd_hist"] < 0:
            reasons.append("MACD momentum negative है।")

        else:
            reasons.append("MACD momentum neutral है।")

        reasons.append(
            f"Volume previous 20 candles के average का "
            f"{tf15['volume_ratio']:.2f}x है।"
        )

        reasons.append(
            f"15m ATR volatility "
            f"{tf15['atr_pct']:.3f}% है।"
        )

        if tf15["breakout_up"]:
            reasons.append(
                "Volume-confirmed resistance breakout."
            )

        if tf15["breakout_down"]:
            reasons.append(
                "Volume-confirmed support breakdown."
            )

        if bias == "NEUTRAL":
            warnings.append(
                "Multi-timeframe direction clear नहीं है।"
            )

        if bias != "NEUTRAL":
            if tf15["trend"] != bias:
                warnings.append(
                    "15m trend direction confirm नहीं करता।"
                )

            if tf60["trend"] != bias:
                warnings.append(
                    "1h trend direction confirm नहीं करता।"
                )

            opposite = (
                "BEARISH"
                if bias == "BULLISH"
                else "BULLISH"
            )

            if tf5["trend"] == opposite:
                warnings.append(
                    "5m trend opposite direction में है।"
                )

        if confidence < settings["min_confidence"]:
            warnings.append(
                f"Confidence {confidence}/100 minimum "
                f"{settings['min_confidence']} से कम है।"
            )

        if tf15["adx"] < 18:
            warnings.append(
                "ADX low है; trend weak है।"
            )

        if tf15["volume_ratio"] < 0.65:
            warnings.append(
                "Volume confirmation कमजोर है।"
            )

        if tf15["atr_pct"] < 0.05:
            warnings.append(
                "Volatility बहुत कम है।"
            )

        if tf15["atr_pct"] > settings["max_volatility"]:
            warnings.append(
                "Volatility selected limit से ज्यादा है।"
            )

        if bias == "BULLISH" and tf15["rsi"] > 78:
            warnings.append(
                "RSI overbought; late BUY entry risk."
            )

        if bias == "BEARISH" and tf15["rsi"] < 22:
            warnings.append(
                "RSI oversold; late SELL entry risk."
            )

        if spread_pct is None:
            warnings.append(
                "Valid bid/ask spread उपलब्ध नहीं है।"
            )

        elif spread_pct > 0.20:
            warnings.append(
                "Bid/ask spread बहुत ज्यादा है।"
            )

        if turnover is None or turnover <= 0:
            warnings.append(
                "USD turnover available नहीं है।"
            )

        if oi is None or oi <= 0:
            warnings.append(
                "Open interest unavailable या zero है।"
            )

        ticker_time = to_number(
            ticker.get("timestamp")
        )

        if ticker_time is not None:
            while ticker_time > 100000000000:
                ticker_time /= 1000

            age = time.time() - ticker_time

            if age > 180 or age < -30:
                warnings.append(
                    "Ticker timestamp stale या invalid है।"
                )

        else:
            warnings.append(
                "Ticker freshness verify नहीं हो सकी।"
            )

        price_distance = abs(
            price - tf15["close"]
        )

        if price_distance > tf15["atr"] * 1.25:
            warnings.append(
                "Price latest closed candle से बहुत दूर जा चुका है।"
            )

        if plan:
            if plan["quantity"] < 1:
                warnings.append(
                    "Risk budget या capital एक contract के लिए कम है।"
                )

            if plan["rr"] < settings["min_rr"]:
                warnings.append(
                    f"Net R:R {plan['rr']:.2f} minimum से कम है।"
                )

            if plan["stop_atr"] > 3.5:
                warnings.append(
                    "Stop loss distance बहुत ज्यादा है।"
                )

            if bias == "BULLISH":
                resistance = tf15["resistance"]

                if (
                    plan["entry"] < resistance
                    < plan["target_1"]
                    and not tf15["breakout_up"]
                ):
                    warnings.append(
                        "Target 1 से पहले nearby resistance है।"
                    )

            elif bias == "BEARISH":
                support = tf15["support"]

                if (
                    plan["target_1"] < support
                    < plan["entry"]
                    and not tf15["breakout_down"]
                ):
                    warnings.append(
                        "Target 1 से पहले nearby support है।"
                    )

        preferred_signal = (
            "BUY"
            if bias == "BULLISH"
            else "SELL"
            if bias == "BEARISH"
            else "WAIT"
        )

        if (
            settings["direction"] != "BOTH"
            and preferred_signal != settings["direction"]
        ):
            warnings.append(
                "Selected direction filter match नहीं हुआ।"
            )

        signal = "WAIT"

        if not warnings and plan is not None:
            signal = preferred_signal

            reasons.append(
                "Trend, momentum, volatility और risk filters pass."
            )

        result = {
            "coin": coin,
            "symbol": symbol,
            "signal": signal,
            "bias": bias,
            "confidence": confidence,
            "price": price,
            "spot": spot,
            "oi": oi,
            "turnover": turnover,
            "spread_pct": spread_pct,
            "trend_5m": tf5["trend"],
            "trend_15m": tf15["trend"],
            "trend_1h": tf60["trend"],
            "ema9": tf15["ema9"],
            "ema21": tf15["ema21"],
            "ema50": tf15["ema50"],
            "rsi": round(tf15["rsi"], 2),
            "adx": round(tf15["adx"], 2),
            "vwap": tf15["vwap"],
            "atr": tf15["atr"],
            "atr_pct": round(tf15["atr_pct"], 4),
            "macd_hist": tf15["macd_hist"],
            "volume_ratio": round(
                tf15["volume_ratio"],
                3,
            ),
            "support": tf15["support"],
            "resistance": tf15["resistance"],
            "volatility_label": tf15["volatility_label"],
            "candle_time": tf15["time"],
            "score_parts": parts,
            "reasons": reasons,
            "warnings": warnings,
            "error": None,
        }

        if plan:
            result.update(plan)

        return result

    except Exception as exc:
        return error_row(
            coin,
            f"{symbol}: {exc}",
        )


def calculate_market_mood(rows):
    valid = [
        row for row in rows
        if not row.get("error")
    ]

    if not valid:
        return {
            "mood": "NO DATA",
            "market_volatility": "UNKNOWN",
            "bullish_pct": 0.0,
            "bearish_pct": 0.0,
            "valid_count": 0,
        }

    bullish = sum(
        row["bias"] == "BULLISH"
        for row in valid
    )

    bearish = sum(
        row["bias"] == "BEARISH"
        for row in valid
    )

    bullish_pct = bullish / len(valid) * 100
    bearish_pct = bearish / len(valid) * 100

    weighted_direction = 0
    total_weight = 0

    for row in valid:
        if row["coin"] == "BTC":
            weight = 3

        elif row["coin"] == "ETH":
            weight = 2

        else:
            weight = 1

        weighted_direction += (
            trend_direction(row["bias"]) * weight
        )

        total_weight += weight

    strength = weighted_direction / total_weight

    valid_coins = {
        row["coin"]
        for row in valid
    }

    if not {"BTC", "ETH"}.issubset(valid_coins):
        mood = "INCOMPLETE DATA"

    elif strength >= 0.65:
        mood = "STRONG BULLISH"

    elif strength >= 0.20:
        mood = "BULLISH"

    elif strength <= -0.65:
        mood = "STRONG BEARISH"

    elif strength <= -0.20:
        mood = "BEARISH"

    else:
        mood = "NEUTRAL"

    average_atr = statistics.median(
        row["atr_pct"]
        for row in valid
    )

    return {
        "mood": mood,
        "market_volatility": volatility_label(
            average_atr
        ),
        "bullish_pct": bullish_pct,
        "bearish_pct": bearish_pct,
        "valid_count": len(valid),
    }


def scan_market(settings):
    client = DeltaClient()

    errors = []

    coins = ["BTC", "ETH"]

    for coin in settings["extra_coins"]:
        if coin not in coins:
            coins.append(coin)

    if settings["auto_count"] > 0:
        try:
            tickers = client.get_all_perpetual_tickers()

            popular = client.popular_coins(
                tickers=tickers,
                excluded=set(coins),
                count=settings["auto_count"],
            )

            for coin in popular:
                if coin not in coins:
                    coins.append(coin)

        except Exception as exc:
            errors.append(
                f"Automatic coin selection failed: {exc}"
            )

    snapshot_time = int(time.time())

    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(
                scan_coin,
                coin,
                settings,
                snapshot_time,
            )
            for coin in coins
        ]

        rows = [
            future.result()
            for future in futures
        ]

    for row in rows:
        if row.get("error"):
            errors.append(row["error"])

    mood = calculate_market_mood(rows)

    eligible = [
        row for row in rows
        if row.get("signal") in ("BUY", "SELL")
    ]

    eligible.sort(
        key=lambda row: (
            row["confidence"],
            row["rr"],
            row["volume_ratio"],
        ),
        reverse=True,
    )

    top = eligible[:settings["max_signals"]]

    buy_count = sum(
        row["signal"] == "BUY"
        for row in eligible
    )

    sell_count = sum(
        row["signal"] == "SELL"
        for row in eligible
    )

    return {
        "rows": rows,
        "top": top,
        "errors": errors,
        "buy_count": buy_count,
        "sell_count": sell_count,
        **mood,
    }
