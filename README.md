# 🚗 Car Hunter Agent

Automatically monitors **mobile.de** and **kleinanzeigen.de** every 1–3 minutes
and sends instant email (+ optional Telegram) alerts when a matching car appears.

## Features
- ⚡ Checks both sites every 60–180 seconds
- 🤖 AI analysis via Claude API (or rule-based fallback)
- 📧 Beautiful HTML email alerts with deal score
- 🔕 Deduplication — no duplicate alerts
- 🔄 Proxy + user-agent rotation
- 🐳 Docker support

## Quick Start

### 1. Clone & configure
```bash
cp .env.example .env
# Edit .env with your email credentials and API keys
```

### 2. Gmail App Password
1. Go to Google Account → Security → 2-Step Verification → App Passwords
2. Create app password for "Mail"
3. Paste into EMAIL_PASSWORD in .env

### 3. Install & run (local)
```bash
pip install -r requirements.txt
playwright install chromium
python main.py
```

### 4. Run with Docker
```bash
docker-compose up -d
docker-compose logs -f
```

## Configuration (.env)

| Variable | Default | Description |
|---|---|---|
| EMAIL_TO | gasantest@gmail.com | Where to send alerts |
| EMAIL_FROM | — | Your Gmail address |
| EMAIL_PASSWORD | — | Gmail App Password |
| PRICE_MIN | 4000 | Min price (€) |
| PRICE_MAX | 10000 | Max price (€) |
| YEAR_MIN | 2017 | Min production year |
| CHECK_INTERVAL_MIN | 60 | Min wait between checks (sec) |
| CHECK_INTERVAL_MAX | 180 | Max wait between checks (sec) |
| ANTHROPIC_API_KEY | — | Optional: enables Claude AI analysis |
| TELEGRAM_TOKEN | — | Optional: Telegram bot token |
| TELEGRAM_CHAT_ID | — | Optional: your Telegram chat ID |
| PROXY_LIST | — | Optional: comma-separated proxy URLs |

## Project Structure
```
car_hunter/
├── main.py                  # Entry point
├── src/
│   ├── config.py            # All settings
│   ├── scrapers/
│   │   ├── base.py          # Playwright base class
│   │   ├── mobile_de.py     # mobile.de scraper
│   │   └── kleinanzeigen.py # kleinanzeigen scraper
│   └── core/
│       ├── database.py      # SQLite deduplication
│       ├── analyzer.py      # AI / rule-based analysis
│       └── notifier.py      # Email + Telegram
├── data/listings.db         # Auto-created
├── logs/agent.log           # Auto-created
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## Run on Android (Termux)
```bash
pkg install python
pip install -r requirements.txt
playwright install chromium
# Copy .env and run:
python main.py
```
