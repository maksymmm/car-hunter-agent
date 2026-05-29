import os
from dotenv import load_dotenv
load_dotenv()

class Config:
    EMAIL_TO       = os.getenv("EMAIL_TO",       "rudokvas@ukr.net")
    EMAIL_FROM     = os.getenv("EMAIL_FROM",     "rudokvas@ukr.net")
    EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
    SMTP_HOST      = os.getenv("SMTP_HOST",      "smtp.ukr.net")
    SMTP_PORT      = int(os.getenv("SMTP_PORT",  "465"))
    SMTP_SSL       = os.getenv("SMTP_SSL",       "true").lower() == "true"

    TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN",   "")
    TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

    PRICE_MIN = int(os.getenv("PRICE_MIN", "4000"))
    PRICE_MAX = int(os.getenv("PRICE_MAX", "10000"))
    YEAR_MIN  = int(os.getenv("YEAR_MIN",  "2017"))

    CHECK_INTERVAL_MIN = int(os.getenv("CHECK_INTERVAL_MIN", "60"))
    CHECK_INTERVAL_MAX = int(os.getenv("CHECK_INTERVAL_MAX", "180"))

    DATABASE_PATH = os.getenv("DATABASE_PATH", "data/listings.db")
    PROXY_LIST = [p.strip() for p in os.getenv("PROXY_LIST","").split(",") if p.strip()]

    EXCLUDE_KEYWORDS = [
        "motorschaden","unfallwagen","bastlerfahrzeug",
        "nicht fahrbereit","defekt","fuer export",
        "export","ersatzteile","bastler","totalschaden",
        "kein tuev","ohne tuev","technische maengel",
    ]

    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    ]
