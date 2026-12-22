# BTC ETH Options Paper Trading Scanner

यह एक Streamlit based paper trading scanner है जो Delta Exchange India से BTC और ETH का market data पढ़ता है।

यह app:

- BTC और ETH spot price दिखाता है
- EMA, RSI, VWAP और ATR से trend निकालता है
- Nearest available option expiry खोजता है
- CE और PE option chain पढ़ता है
- Premium, OI, volume, IV और delta दिखाता है
- Top 1 से 3 paper trading setups rank करता है
- Entry zone, stop loss, target 1, target 2 और risk:reward दिखाता है
- अच्छे setup न मिलने पर NO TRADE दिखाता है
- Paper trades को session में save करता है
- Saved paper trades को CSV में download करने देता है

## Important

यह project केवल analysis और paper trading के लिए है।

इस project में:

- कोई live order placement function नहीं है
- कोई buy या sell order submit नहीं होता
- API key code में hardcode नहीं की गई है
- `.streamlit/secrets.toml` GitHub पर upload नहीं करनी है

## Project structure

```text
crypto-options-scanner/
│
├── app.py
├── delta_api.py
├── indicators.py
├── scanner.py
├── requirements.txt
├── README.md
├── .gitignore
│
└── .streamlit/
    └── secrets.toml.example
```

## GitHub पर repository बनाना

1. GitHub account में sign in करें।
2. `New repository` चुनें।
3. Repository name रखें:

```text
crypto-options-scanner
```

4. Repository को Public या Private चुनें।
5. `Add a README file` को चाहें तो unchecked रखें क्योंकि README इस project में दिया गया है।
6. `Create repository` दबाएँ।

## GitHub पर files बनाना

Repository खोलकर:

1. `Add file` चुनें।
2. `Create new file` चुनें।
3. File name लिखें:

```text
app.py
```

4. इस project का `app.py` code paste करें।
5. `Commit changes` दबाएँ।

इसी तरह ये files बनाएँ:

```text
delta_api.py
indicators.py
scanner.py
requirements.txt
README.md
.gitignore
```

`.streamlit` folder बनाने के लिए:

1. `Add file`
2. `Create new file`
3. File name field में लिखें:

```text
.streamlit/secrets.toml.example
```

4. Code paste करें।
5. Commit करें।

ध्यान रखें कि असली `secrets.toml` file GitHub पर upload न करें।

## Streamlit Community Cloud पर deploy करना

1. Streamlit Community Cloud खोलें।
2. GitHub account से sign in करें।
3. `Create app` या `New app` दबाएँ।
4. अपनी GitHub repository चुनें।
5. Branch चुनें:

```text
main
```

6. Main file path में लिखें:

```text
app.py
```

7. चाहें तो custom app URL चुनें।
8. `Advanced settings` खोलें।
9. Python version चुनें। Python 3.12 इस project के लिए ठीक है।
10. Secrets field में अपनी Delta credentials डालें।
11. `Deploy` दबाएँ।

## Streamlit Secrets configure करना

Streamlit Cloud की Secrets field में यह TOML format डालें:

```toml
DELTA_API_KEY = "your_delta_api_key"
DELTA_API_SECRET = "your_delta_api_secret"
```

`your_delta_api_key` और `your_delta_api_secret` की जगह अपनी actual values डालें।

Secrets को:

- `app.py` में paste न करें
- GitHub पर commit न करें
- Chat या public post में share न करें

## Local testing के लिए optional secrets file

Local computer पर testing करनी हो तो `.streamlit` folder के अंदर एक नई file बनाएँ:

```text
.streamlit/secrets.toml
```

उसमें यह डालें:

```toml
DELTA_API_KEY = "your_delta_api_key"
DELTA_API_SECRET = "your_delta_api_secret"
```

यह file `.gitignore` में शामिल है, इसलिए इसे GitHub पर commit नहीं किया जाना चाहिए।

## App link कहाँ मिलेगा?

Deployment के बाद Streamlit Community Cloud आपको एक link देगा, जैसे:

```text
https://your-app-name.streamlit.app
```

यह link app deploy होने के बाद dashboard और app page दोनों जगह दिखाई देगा।

## अगर data नहीं आता

App crash करने के बजाय screen पर error message दिखाएगा।

संभावित कारण:

- Delta API temporarily unavailable है
- API endpoint ने empty response दिया
- Option expiry उपलब्ध नहीं है
- API symbol format बदल गया है
- Network request timeout हुई है
- API account या region के लिए अलग endpoint आवश्यक है

## Paper trade workflow

1. Scanner settings चुनें।
2. `SCAN KARO` दबाएँ।
3. Market summary देखें।
4. Option chain में premium, OI, volume, IV और delta देखें।
5. Best setup तभी दिखेगा जब trend, liquidity और risk/reward filters pass हों।
6. Setup को save करने के लिए `Save These Setups as Paper Trades` दबाएँ।
7. Saved trades को `Download Paper Trades CSV` से export करें।
```

---

# 7. `.gitignore`

```gitignore
# Python cache
__pycache__/
*.py[cod]
*$py.class

# Virtual environments
.venv/
venv/
env/
ENV/

# Environment and secret files
.env
.env.*
secrets.toml
.streamlit/secrets.toml

# Keep only the example secrets file
!.streamlit/secrets.toml.example

# Streamlit cache
.streamlit/cache/

# Local data and exports
*.csv
*.json
*.log

# Jupyter
.ipynb_checkpoints/

# Operating system files
.DS_Store
Thumbs.db

# IDE files
.vscode/
.idea/
```

---

# 8. `.streamlit/secrets.toml.example`

```toml
# Copy these keys into Streamlit Community Cloud:
# App settings > Secrets

DELTA_API_KEY = "paste_your_delta_api_key_here"
DELTA_API_SECRET = "paste_your_delta_api_secret_here"
