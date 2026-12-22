from datetime import datetime, timezone, timedelta
import math

import pandas as pd
import streamlit as st

from scanner import scan_market


st.set_page_config(
    page_title="ASTRA Crypto Scanner PRO",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="collapsed",
)


IST = timezone(timedelta(hours=5, minutes=30))


st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1450px;
    }

    .astra-title {
        font-size: 30px;
        font-weight: 850;
        color: #20c997;
        line-height: 1.3;
    }

    .astra-subtitle {
        color: #94a3b8;
        font-size: 14px;
        margin-bottom: 20px;
    }

    div[data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,0.25);
        border-radius: 14px;
        padding: 12px;
    }

    div[data-testid="stMetricValue"] {
        font-size: 23px;
    }

    .stButton button {
        border-radius: 12px;
        min-height: 48px;
        font-weight: 700;
    }

    @media(max-width: 700px) {
        .astra-title {
            font-size: 24px;
        }

        div[data-testid="stMetricValue"] {
            font-size: 20px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def now_ist():
    return datetime.now(IST).strftime("%d-%m-%Y %I:%M:%S %p IST")


def price_fmt(value):
    try:
        value = float(value)

        if not math.isfinite(value):
            return "N/A"

        if abs(value) >= 1000:
            return f"{value:,.2f}"

        if abs(value) >= 1:
            return f"{value:,.4f}"

        return f"{value:,.8f}"

    except (TypeError, ValueError):
        return "N/A"


def number_fmt(value, digits=2):
    try:
        value = float(value)

        if not math.isfinite(value):
            return "N/A"

        return f"{value:,.{digits}f}"

    except (TypeError, ValueError):
        return "N/A"


def initialize_state():
    if "scan_result" not in st.session_state:
        st.session_state.scan_result = None

    if "paper_trades" not in st.session_state:
        st.session_state.paper_trades = []

    if "last_scan" not in st.session_state:
        st.session_state.last_scan = ""

    if "scan_settings" not in st.session_state:
        st.session_state.scan_settings = None


def save_paper_trade(row):
    trade_id = (
        f"{row['symbol']}_"
        f"{row['signal']}_"
        f"{row['candle_time']}"
    )

    existing_ids = {
        trade["Trade ID"]
        for trade in st.session_state.paper_trades
    }

    if trade_id in existing_ids:
        st.warning("यह paper trade पहले ही save हो चुका है।")
        return

    trade = {
        "Trade ID": trade_id,
        "Saved IST": now_ist(),
        "Symbol": row["symbol"],
        "Direction": row["signal"],
        "Entry USD": row["entry"],
        "SL USD": row["stop_loss"],
        "Target 1": row["target_1"],
        "Target 2": row["target_2"],
        "Target 3": row["target_3"],
        "Contracts": row["quantity"],
        "Contract Value": row["contract_value"],
        "Estimated Risk INR": row["estimated_risk"],
        "Confidence": row["confidence"],
        "RR": row["rr"],
        "Status": "PAPER PLAN",
    }

    st.session_state.paper_trades.append(trade)
    st.success("Paper trade plan save हो गया।")


def show_signal_card(row):
    with st.container(border=True):
        symbol = row.get("symbol", "UNKNOWN")
        signal = row.get("signal", "WAIT")

        if row.get("error"):
            st.subheader(f"⚠️ {symbol}")
            st.error(row["error"])
            st.write("**Status:** DATA UNAVAILABLE")
            return

        if signal == "BUY":
            st.subheader(f"🟢 {symbol} — BUY / LONG")
        elif signal == "SELL":
            st.subheader(f"🔴 {symbol} — SELL / SHORT")
        else:
            st.subheader(f"🟡 {symbol} — WAIT / NO TRADE")

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Futures price (USD)",
                price_fmt(row["price"]),
            )

        with col2:
            st.metric(
                "Confidence",
                f"{row['confidence']}/100",
            )

        st.progress(row["confidence"] / 100)

        st.caption(
            "Rule-based confidence — यह verified win probability नहीं है।"
        )

        st.write(
            f"**Direction:** {row['bias']}  \n"
            f"**Spot / Index:** ${price_fmt(row['spot'])}  \n"
            f"**Volatility:** {row['volatility_label']} "
            f"({row['atr_pct']:.3f}% ATR)  \n"
            f"**Volume strength:** {row['volume_ratio']:.2f}x"
        )

        st.write(
            f"**5m:** {row['trend_5m']} | "
            f"**15m:** {row['trend_15m']} | "
            f"**1h:** {row['trend_1h']}"
        )

        if signal in ("BUY", "SELL"):
            st.divider()

            st.markdown("#### 🎯 Trade Plan")

            st.write(
                f"**Entry zone:** "
                f"{price_fmt(row['entry_low'])} — "
                f"{price_fmt(row['entry_high'])} USD"
            )

            c1, c2 = st.columns(2)

            with c1:
                st.metric(
                    "Entry reference",
                    price_fmt(row["entry"]),
                )

                st.metric(
                    "Target 1",
                    price_fmt(row["target_1"]),
                )

                st.metric(
                    "Target 3",
                    price_fmt(row["target_3"]),
                )

            with c2:
                st.metric(
                    "Stop loss",
                    price_fmt(row["stop_loss"]),
                )

                st.metric(
                    "Target 2",
                    price_fmt(row["target_2"]),
                )

                st.metric(
                    "Net R:R at T2",
                    f"1:{row['rr']:.2f}",
                )

            st.markdown("#### 💰 Position Sizing")

            st.write(
                f"**Quantity:** {row['quantity']} contracts  \n"
                f"**Contract value:** {row['contract_value']} "
                f"{row['coin']}  \n"
                f"**Coin quantity:** "
                f"{row['coin_quantity']:.8f}  \n"
                f"**Estimated SL risk:** "
                f"₹{number_fmt(row['estimated_risk'])}  \n"
                f"**Estimated margin:** "
                f"₹{number_fmt(row['margin_inr'])}  \n"
                f"**Estimated T2 profit:** "
                f"₹{number_fmt(row['profit_t2'])}"
            )

            st.caption(
                "Risk calculation entry zone के adverse end पर आधारित है। "
                "यह guaranteed maximum loss नहीं है।"
            )

            if st.button(
                f"💾 Save {symbol} Paper Trade",
                key=f"save_{symbol}",
                width="stretch",
            ):
                save_paper_trade(row)

        else:
            st.warning("NO TRADE — अभी entry conditions पूरी नहीं हैं।")

        st.markdown("#### 🧠 Analysis")

        for reason in row["reasons"]:
            st.write(f"• {reason}")

        if row["warnings"]:
            st.markdown("#### ⚠️ Risk / Rejection Reasons")

            for reason in row["warnings"]:
                st.write(f"• {reason}")

        with st.expander("Complete Technical Analysis"):
            technical = {
                "RSI 14": number_fmt(row["rsi"]),
                "ADX 14": number_fmt(row["adx"]),
                "EMA 9": price_fmt(row["ema9"]),
                "EMA 21": price_fmt(row["ema21"]),
                "EMA 50": price_fmt(row["ema50"]),
                "Rolling VWAP": price_fmt(row["vwap"]),
                "ATR 14": price_fmt(row["atr"]),
                "MACD histogram": price_fmt(row["macd_hist"]),
                "Support": price_fmt(row["support"]),
                "Resistance": price_fmt(row["resistance"]),
                "Open interest": number_fmt(row["oi"]),
                "Turnover USD": number_fmt(row["turnover"]),
                "Spread %": number_fmt(row["spread_pct"], 4),
                "Volume ratio": number_fmt(row["volume_ratio"]),
            }

            st.dataframe(
                pd.DataFrame(
                    technical.items(),
                    columns=["Indicator", "Value"],
                ),
                hide_index=True,
                width="stretch",
            )

            st.write("**Confidence breakdown**")

            st.dataframe(
                pd.DataFrame(
                    row["score_parts"].items(),
                    columns=["Factor", "Points"],
                ),
                hide_index=True,
                width="stretch",
            )


def show_paper_trades():
    st.divider()
    st.subheader("📒 Paper Trade Journal")

    trades = st.session_state.paper_trades

    if not trades:
        st.info("अभी कोई paper trade save नहीं हुआ है।")
        return

    df = pd.DataFrame(trades)

    st.dataframe(
        df,
        hide_index=True,
        width="stretch",
    )

    st.download_button(
        "📥 Download Paper Trades CSV",
        data=df.to_csv(index=False).encode("utf-8-sig"),
        file_name="astra_paper_trades.csv",
        mime="text/csv",
        width="stretch",
    )

    if st.button(
        "🗑️ Clear Paper Journal",
        width="stretch",
    ):
        st.session_state.paper_trades = []
        st.rerun()

    st.caption(
        "Journal current browser session में save होता है। "
        "Permanent record के लिए CSV download करें।"
    )


def main():
    initialize_state()

    st.markdown(
        '<div class="astra-title">🚀 ASTRA CRYPTO SCANNER PRO</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div class="astra-subtitle">'
        'V2.0 | Multi-Timeframe Analysis | Paper Trading Only'
        '</div>',
        unsafe_allow_html=True,
    )

    with st.sidebar:
        st.header("⚙️ Scanner Settings")

        st.success("BTC + ETH always included")

        extra_coins = st.multiselect(
            "Additional cryptocurrencies",
            options=[
                "SOL",
                "XRP",
                "DOGE",
                "BNB",
                "ADA",
                "AVAX",
                "LINK",
                "LTC",
                "BCH",
                "DOT",
                "TRX",
                "SUI",
                "APT",
                "NEAR",
                "UNI",
                "AAVE",
                "POL",
                "ARB",
                "OP",
            ],
            default=["SOL", "XRP", "DOGE"],
            max_selections=8,
        )

        auto_count = st.slider(
            "Extra popular coins by turnover",
            min_value=0,
            max_value=5,
            value=2,
        )

        st.divider()
        st.subheader("💰 Risk Management")

        capital = st.number_input(
            "Total paper capital (₹)",
            min_value=1000.0,
            max_value=100000000.0,
            value=120000.0,
            step=5000.0,
        )

        risk_pct = st.slider(
            "Risk per trade (%)",
            min_value=0.1,
            max_value=3.0,
            value=0.5,
            step=0.1,
        )

        risk_budget = capital * risk_pct / 100

        st.metric(
            "Risk budget per trade",
            f"₹{risk_budget:,.2f}",
        )

        leverage = st.selectbox(
            "Paper leverage",
            [1, 2, 3, 5],
            index=0,
        )

        usd_inr = st.number_input(
            "USD to INR conversion (manual)",
            min_value=1.0,
            max_value=500.0,
            value=90.0,
            step=0.1,
        )

        st.caption(
            "₹90 केवल example assumption है। "
            "अपना applicable conversion rate डालें।"
        )

        cost_bps = st.number_input(
            "Estimated round-trip costs (bps)",
            min_value=0.0,
            max_value=100.0,
            value=15.0,
            step=1.0,
        )

        st.caption(
            "Fees + slippage estimate. 10 bps = 0.10%."
        )

        st.divider()
        st.subheader("🎯 Signal Filters")

        min_confidence = st.slider(
            "Minimum confidence",
            55,
            95,
            70,
        )

        min_rr = st.slider(
            "Minimum net risk:reward",
            1.0,
            3.0,
            1.5,
            0.1,
        )

        max_volatility = st.slider(
            "Maximum 15m ATR (%)",
            0.2,
            10.0,
            3.0,
            0.1,
        )

        direction = st.selectbox(
            "Allowed direction",
            ["BOTH", "BUY", "SELL"],
        )

        max_signals = st.slider(
            "Top setups to highlight",
            1,
            5,
            3,
        )

        candle_limit = st.slider(
            "Candles per timeframe",
            120,
            500,
            200,
            20,
        )

        st.divider()

        st.info(
            "Public market data only.\n\n"
            "API secrets not required.\n\n"
            "No live trading."
        )

    settings = {
        "extra_coins": extra_coins,
        "auto_count": auto_count,
        "capital": capital,
        "risk_pct": risk_pct,
        "leverage": leverage,
        "usd_inr": usd_inr,
        "cost_bps": cost_bps,
        "min_confidence": min_confidence,
        "min_rr": min_rr,
        "max_volatility": max_volatility,
        "direction": direction,
        "max_signals": max_signals,
        "candle_limit": candle_limit,
    }

    scan_clicked = st.button(
        "🔍 SCAN KARO — BTC + ETH + CRYPTO",
        type="primary",
        width="stretch",
    )

    if scan_clicked:
        st.session_state.scan_result = None

        with st.spinner(
            "Market data, trend, momentum और volatility analyze हो रहे हैं..."
        ):
            try:
                result = scan_market(settings)

                st.session_state.scan_result = result
                st.session_state.last_scan = now_ist()
                st.session_state.scan_settings = settings.copy()

            except Exception as exc:
                st.error(f"Scan failed: {exc}")

    result = st.session_state.scan_result

    if result is None:
        st.info(
            "Sidebar में settings चुनें और SCAN KARO दबाएँ।"
        )

        st.markdown(
            """
            ### Scanner analysis

            - BTC और ETH compulsory
            - 5m + 15m + 1h trend confirmation
            - Momentum और volume analysis
            - Dynamic ATR stop loss
            - Support और resistance
            - BUY / SELL / WAIT
            - INR paper position sizing
            """
        )

        show_paper_trades()
        return

    st.caption(
        f"Last scan: {st.session_state.last_scan}"
    )

    if settings != st.session_state.scan_settings:
        st.warning(
            "Settings बदल गई हैं। नए results के लिए दोबारा SCAN KARO दबाएँ।"
        )

    st.caption(
        "यह scan का snapshot है, continuously updating live signal नहीं।"
    )

    st.subheader("🌍 Market Overview")

    m1, m2 = st.columns(2)

    with m1:
        st.metric("Market Mood", result["mood"])
        st.metric("BUY setups", result["buy_count"])

    with m2:
        st.metric("Volatility", result["market_volatility"])
        st.metric("SELL setups", result["sell_count"])

    st.write(
        f"**Valid analysis:** {result['valid_count']} / "
        f"{len(result['rows'])}"
    )

    st.write(
        f"**Bullish breadth:** {result['bullish_pct']:.1f}% | "
        f"**Bearish breadth:** {result['bearish_pct']:.1f}%"
    )

    if result["errors"]:
        with st.expander("⚠️ Market Data Messages", expanded=True):
            for message in result["errors"]:
                st.warning(message)

    st.subheader("🏆 Top Paper Setups")

    if result["top"]:
        top_table = []

        for row in result["top"]:
            top_table.append(
                {
                    "Coin": row["coin"],
                    "Signal": row["signal"],
                    "Score": row["confidence"],
                    "Entry USD": price_fmt(row["entry"]),
                    "SL USD": price_fmt(row["stop_loss"]),
                    "T1": price_fmt(row["target_1"]),
                    "T2": price_fmt(row["target_2"]),
                    "T3": price_fmt(row["target_3"]),
                    "RR": f"1:{row['rr']:.2f}",
                    "Contracts": row["quantity"],
                    "Risk INR": row["estimated_risk"],
                }
            )

        st.dataframe(
            pd.DataFrame(top_table),
            hide_index=True,
            width="stretch",
        )

        st.caption(
            "हर setup की sizing अलग-अलग है। "
            "सभी positions एक साथ लेने का portfolio allocation नहीं है।"
        )

    else:
        st.warning(
            "NO TRADE — कोई setup सभी filters pass नहीं कर पाया।"
        )

    st.subheader("₿ BTC & ETH — Mandatory Analysis")

    mandatory = [
        row for row in result["rows"]
        if row["coin"] in ("BTC", "ETH")
    ]

    for row in mandatory:
        show_signal_card(row)

    other_rows = [
        row for row in result["rows"]
        if row["coin"] not in ("BTC", "ETH")
    ]

    if other_rows:
        st.subheader("🔥 Other Popular Cryptocurrencies")

        other_rows.sort(
            key=lambda x: (
                x.get("signal") in ("BUY", "SELL"),
                x.get("confidence", 0),
            ),
            reverse=True,
        )

        for row in other_rows:
            with st.expander(
                f"{row['symbol']} | "
                f"{row.get('signal', 'WAIT')} | "
                f"Score {row.get('confidence', 'N/A')}",
                expanded=row.get("signal") in ("BUY", "SELL"),
            ):
                show_signal_card(row)

    st.subheader("📊 Complete Market Analysis")

    table = []

    for row in result["rows"]:
        table.append(
            {
                "Coin": row["coin"],
                "Signal": row.get("signal"),
                "Bias": row.get("bias"),
                "Score": row.get("confidence"),
                "Price": row.get("price"),
                "5m": row.get("trend_5m"),
                "15m": row.get("trend_15m"),
                "1h": row.get("trend_1h"),
                "RSI": row.get("rsi"),
                "ADX": row.get("adx"),
                "ATR %": row.get("atr_pct"),
                "Volatility": row.get("volatility_label"),
                "Volume x": row.get("volume_ratio"),
                "OI": row.get("oi"),
                "Support": row.get("support"),
                "Resistance": row.get("resistance"),
                "Error": row.get("error"),
            }
        )

    market_df = pd.DataFrame(table)

    st.dataframe(
        market_df,
        hide_index=True,
        width="stretch",
    )

    st.download_button(
        "📥 Download Complete Analysis",
        data=market_df.to_csv(index=False).encode("utf-8-sig"),
        file_name="astra_market_analysis.csv",
        mime="text/csv",
        width="stretch",
    )

    show_paper_trades()

    st.divider()

    st.caption(
        "ASTRA V2.0 | Educational paper trading only. "
        "No guaranteed returns. No live orders."
    )


if __name__ == "__main__":
    main()
