from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pandas as pd
import streamlit as st

from delta_api import DeltaExchangeClient, DeltaAPIError
from scanner import scan_market


st.set_page_config(
    page_title="BTC ETH Options Paper Scanner",
    page_icon="📊",
    layout="wide",
)


def get_secret(name: str, default: str = "") -> str:
    """Read a Streamlit secret without crashing if it is not configured."""
    try:
        return str(st.secrets[name])
    except Exception:
        return default


def format_number(value: Any, digits: int = 2) -> str:
    try:
        return f"{float(value):,.{digits}f}"
    except (TypeError, ValueError):
        return "-"


def show_setup_card(setup: dict[str, Any], index: int) -> None:
    side = setup.get("side", "")
    side_color = "green" if side == "CE" else "red"

    st.markdown(
        f"### Setup {index}: "
        f"{setup.get('coin', '-')} "
        f":{side_color}[{side}] "
        f"{setup.get('strike', '-')}"
    )

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.write(f"**Expiry:** {setup.get('expiry', '-')}")
        st.write(f"**Trend:** {setup.get('trend', '-')}")
        st.write(f"**Entry zone:** {setup.get('entry_zone', '-')}")
    
    with col2:
        st.write(f"**Stop loss:** {setup.get('stop_loss', '-')}")
        st.write(f"**Target 1:** {setup.get('target_1', '-')}")
        st.write(f"**Target 2:** {setup.get('target_2', '-')}")
    
    with col3:
        st.write(f"**Quantity:** {setup.get('quantity', '-')}")
        st.write(f"**Lot size:** {setup.get('lot_size', '-')}")
        st.write(f"**Max loss:** ₹{format_number(setup.get('max_loss', 0))}")
    
    with col4:
        st.write(f"**Risk:Reward:** {setup.get('risk_reward', '-')}")
        st.write(f"**Score:** {format_number(setup.get('score', 0))}")
        st.write(f"**Delta:** {format_number(setup.get('delta', 0), 3)}")


def main() -> None:
    st.title("📊 BTC / ETH Options Paper Trading Scanner")

    st.caption(
        "यह app केवल market analysis और paper trading के लिए है। "
        "यह कोई live order place नहीं करता।"
    )

    with st.sidebar:
        st.header("Scanner Settings")

        timeframe = st.selectbox(
            "Trend timeframe",
            options=["5m", "15m", "30m", "1h"],
            index=1,
        )

        candle_limit = st.slider(
            "Candles",
            min_value=50,
            max_value=500,
            value=150,
            step=10,
        )

        risk_budget = st.number_input(
            "Per setup risk budget",
            min_value=100.0,
            max_value=1_000_000.0,
            value=1000.0,
            step=100.0,
        )

        max_setups = st.slider(
            "Maximum setups",
            min_value=1,
            max_value=3,
            value=3,
        )

        st.divider()
        st.write("API status")

        api_key_configured = bool(get_secret("DELTA_API_KEY"))
        api_secret_configured = bool(get_secret("DELTA_API_SECRET"))

        if api_key_configured and api_secret_configured:
            st.success("API secrets configured")
        else:
            st.info(
                "Public market data के लिए API secrets जरूरी नहीं हैं। "
                "फिर भी आप इन्हें Streamlit Secrets में सुरक्षित रूप से रख सकते हैं।"
            )

    if "paper_trades" not in st.session_state:
        st.session_state.paper_trades = []

    scan_clicked = st.button(
        "🔍 SCAN KARO",
        type="primary",
        use_container_width=True,
    )

    if not scan_clicked:
        st.info("Settings चुनकर SCAN KARO दबाएँ।")
        st.markdown(
            """
            ### App क्या करेगा?

            - BTC और ETH का current price दिखाएगा
            - EMA, RSI, VWAP और ATR से trend निकालेगा
            - उपलब्ध option expiry खोजेगा
            - CE और PE option chain पढ़ेगा
            - OI, volume, IV और delta के आधार पर setups rank करेगा
            - अच्छे setup न मिलने पर NO TRADE दिखाएगा
            - चुने गए setup को paper trade list में save करेगा
            """
        )
        return

    with st.spinner("Delta Exchange से market data पढ़ा जा रहा है..."):
        try:
            client = DeltaExchangeClient(
                api_key=get_secret("DELTA_API_KEY"),
                api_secret=get_secret("DELTA_API_SECRET"),
            )

            scan_result = scan_market(
                client=client,
                coins=["BTC", "ETH"],
                timeframe=timeframe,
                candle_limit=candle_limit,
                risk_budget=risk_budget,
                max_setups=max_setups,
            )

        except DeltaAPIError as exc:
            st.error(f"Delta API error: {exc}")
            return
        except Exception as exc:
            st.error(f"Unexpected error: {exc}")
            return

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    st.caption(f"Last scan: {generated_at}")

    market_rows = scan_result.get("market_summary", [])
    market_df = pd.DataFrame(market_rows)

    if not market_df.empty:
        st.subheader("Market Summary")

        display_market = market_df.copy()

        if "spot" in display_market.columns:
            display_market["spot"] = display_market["spot"].map(
                lambda x: format_number(x)
            )

        st.dataframe(
            display_market,
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.warning("BTC/ETH market summary उपलब्ध नहीं है।")

    errors = scan_result.get("errors", [])
    if errors:
        with st.expander("Data messages"):
            for error in errors:
                st.warning(error)

    chain_data = scan_result.get("chains", {})

    st.subheader("Option Chain")

    if not chain_data:
        st.warning("Option chain data उपलब्ध नहीं है।")
    else:
        for coin, chain_df in chain_data.items():
            st.markdown(f"#### {coin} option chain")

            if chain_df is None or chain_df.empty:
                st.info(f"{coin} के लिए option chain नहीं मिली।")
                continue

            st.dataframe(
                chain_df,
                use_container_width=True,
                hide_index=True,
            )

    setups = scan_result.get("setups", [])

    st.subheader("Best Setups")

    if not setups:
        st.error(
            "NO TRADE — अभी available data के आधार पर risk/reward या liquidity पर्याप्त नहीं है।"
        )
    else:
        st.success(f"{len(setups)} paper trading setup मिला।")

        for index, setup in enumerate(setups, start=1):
            show_setup_card(setup, index)

        if st.button(
            "💾 Save These Setups as Paper Trades",
            type="secondary",
            use_container_width=True,
        ):
            saved_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

            for setup in setups:
                saved_setup = dict(setup)
                saved_setup["saved_at"] = saved_at
                saved_setup["status"] = "PAPER"
                st.session_state.paper_trades.append(saved_setup)

            st.success("Setups paper trade list में save हो गए।")

    st.subheader("Saved Paper Trades")

    if not st.session_state.paper_trades:
        st.info("अभी कोई paper trade saved नहीं है।")
    else:
        paper_df = pd.DataFrame(st.session_state.paper_trades)
        st.dataframe(
            paper_df,
            use_container_width=True,
            hide_index=True,
        )

        csv_data = paper_df.to_csv(index=False).encode("utf-8")

        st.download_button(
            label="Download Paper Trades CSV",
            data=csv_data,
            file_name="paper_trades.csv",
            mime="text/csv",
            use_container_width=True,
        )

        if st.button("Clear Saved Paper Trades"):
            st.session_state.paper_trades = []
            st.rerun()


if __name__ == "__main__":
    main()
