# 🚀 ASTRA Crypto Scanner PRO V2.0

Multi-timeframe cryptocurrency perpetual futures paper trading scanner.

Built using Python, Streamlit and Delta Exchange India public market data.

## Important

This project is for educational analysis and paper trading only.

- No live order placement.
- No automatic exchange trading.
- No guaranteed profits.
- No options or CE/PE system.
- No exchange account access required.
- No API key required for public market data.
- Confidence is a heuristic score, not verified win probability.

## Features

- Mandatory BTC analysis
- Mandatory ETH analysis
- Additional popular cryptocurrency selection
- Automatic turnover-based coin discovery
- BUY / LONG signals
- SELL / SHORT signals
- WAIT / NO TRADE
- Multi-timeframe trend confirmation
- Entry zone
- Dynamic stop loss
- Three profit targets
- Risk:Reward calculation
- INR risk management
- Contract-based position sizing
- Market mood
- Volatility analysis
- Technical analysis explanation
- Paper trade journal
- CSV download

## Indicators

- EMA 9
- EMA 21
- EMA 50
- RSI 14
- ATR 14
- ADX 14
- MACD 12,26,9
- Rolling 50-bar VWAP
- Relative volume
- 20-bar support and resistance
- Momentum
- Volume-confirmed breakout

## Timeframes

- 5 minutes: short-term confirmation
- 15 minutes: primary analysis
- 1 hour: higher timeframe trend

Only completed candles are used for technical indicators.

## Project Structure

```text
astra-crypto-scanner/
├── app.py
├── delta_api.py
├── indicators.py
├── scanner.py
├── requirements.txt
├── README.md
├── .gitignore
└── .streamlit/
    └── secrets.toml.example
```

## Step 1: Create GitHub Repository

1. Open https://github.com
2. Sign in.
3. Click New repository.
4. Enter repository name:

```text
astra-crypto-scanner
```

5. Select Public or Private.
6. Click Create repository.

## Step 2: Create Project Files

Open your GitHub repository.

Select:

```text
Add file → Create new file
```

Create these files one by one:

```text
app.py
delta_api.py
indicators.py
scanner.py
requirements.txt
README.md
.gitignore
```

Paste the correct code into each file.

Click Commit changes after adding each file.

## Step 3: Create Streamlit Folder

Select Add file → Create new file.

Enter this full filename:

```text
.streamlit/secrets.toml.example
```

GitHub will create the folder automatically.

Never upload real API credentials.

## Step 4: Deploy on Streamlit Community Cloud

Open:

https://share.streamlit.io

Sign in and connect your GitHub account.

Click Create app.

Choose:

```text
Yup, I have an app
```

Enter the following:

Repository:

```text
your-github-username/astra-crypto-scanner
```

Branch:

```text
main
```

Main file path:

```text
app.py
```

Open Advanced settings.

Select Python version:

```text
3.12
```

Click Save.

Click Deploy.

## Step 5: API Secrets

This application uses only public market data.

API credentials are not required.

The Secrets field can remain empty.

If credentials are ever required in a future authenticated version,
use Streamlit Secrets rather than hardcoding them.

Example TOML format:

```toml
DELTA_API_KEY = "YOUR_KEY"
DELTA_API_SECRET = "YOUR_SECRET"
```

Do not commit actual credentials to GitHub.

To edit secrets for an existing deployed app:

1. Open your Streamlit workspace.
2. Select the application.
3. Open Settings.
4. Open Secrets.
5. Paste valid TOML.
6. Save.

The current scanner does not use these credentials.

## Step 6: App URL

After successful deployment, Streamlit will assign a URL.

Example:

```text
https://astra-crypto-scanner-example.streamlit.app
```

The actual URL depends on your deployment settings and availability.

## Step 7: Updating an Existing App

If your application is already deployed:

1. Open your existing GitHub repository.
2. Replace the old files.
3. Commit all changes.
4. Open Streamlit Community Cloud.
5. Check application logs.
6. Reboot the application if needed.

## Example Paper Settings

These are example simulation settings, not financial advice.

```text
Paper capital: ₹120000
Risk per trade: 0.5%
Risk budget: ₹600
Leverage: 1x
Minimum confidence: 70
Minimum net RR: 1.5
Maximum 15m ATR: 3%
Candle history: 200
```

Enter the appropriate USD/INR conversion manually.

The default exchange rate is an example assumption,
not a live foreign exchange quote.

## How to Scan

1. Open the scanner.
2. Open sidebar settings.
3. Select additional cryptocurrencies.
4. Enter paper capital.
5. Set risk percentage.
6. Enter applicable USD/INR conversion.
7. Select your filters.
8. Click SCAN KARO.
9. Review market mood.
10. Review BTC and ETH cards.
11. Review additional cryptocurrency signals.
12. Save selected paper trade plans.
13. Download CSV.

## Confidence Score

The score is calculated using:

| Factor | Maximum |
|---|---:|
| Multi-timeframe trend | 25 |
| EMA alignment | 10 |
| RSI momentum | 8 |
| MACD momentum | 8 |
| VWAP confirmation | 7 |
| Volume confirmation | 10 |
| ADX strength | 8 |
| Volatility quality | 6 |
| Market structure | 8 |
| Net risk reward | 6 |
| Spread quality | 4 |
| Total | 100 |

This score is not a statistically calibrated probability.

A score of 80 does not mean an 80% chance of profit.

## Position Sizing

Risk budget:

```text
Capital × Risk percentage / 100
```

Estimated contract risk:

```text
(Stop distance + Estimated trading costs)
× Contract value
× USD/INR conversion
```

Contract quantity:

```text
Floor(Risk budget / Estimated contract risk)
```

Contract quantity is also limited by simulated available capital.

If even one contract cannot fit within the risk budget,
the setup is rejected.

## Price Units

- Entry, stop loss and targets are quoted in USD.
- Capital, estimated risk and estimated margin are displayed in INR.
- Quantity represents exchange contracts.
- Contract value is obtained from product metadata.

## Paper Journal

Saved paper trade plans are stored in Streamlit Session State.

The journal is not a permanent database.

Refreshing the browser, losing a session or restarting the application
may clear saved plans.

Download the CSV regularly.

The journal records plans only.

It does not automatically simulate fills, stop executions,
profit booking or realized P&L.

## Troubleshooting

### Data unavailable

Possible causes:

- Delta Exchange server unavailable.
- Unsupported cryptocurrency contract.
- API rate limit.
- Missing candles.
- Missing ticker fields.
- Streamlit hosting network restrictions.
- Invalid or incomplete product metadata.

### NO TRADE

A setup may be rejected because of:

- Low confidence.
- Weak trend.
- Opposite timeframe direction.
- Poor relative volume.
- Extreme volatility.
- Wide bid/ask spread.
- Invalid stop distance.
- Insufficient capital.
- Insufficient risk budget.
- Low net risk:reward.
- Nearby support or resistance.
- Stale market data.

### App does not start

Check:

1. Correct Python version.
2. Correct requirements.txt.
3. Correct file names.
4. All files committed.
5. Main file path is app.py.
6. Streamlit application logs.

## Local Testing

Install Python 3.12.

Open the project directory.

Run:

```bash
python -m pip install -r requirements.txt
```

Then:

```bash
python -m streamlit run app.py
```

## Limitations

This scanner has not been historically validated for profitability.

The strategy uses rule-based technical analysis.

Estimated trading costs and margin are simplified assumptions.

Funding, liquidation, taxes, gap risk, exchange-specific margin tiers
and actual execution conditions are not fully modeled.

Paper trading only.
