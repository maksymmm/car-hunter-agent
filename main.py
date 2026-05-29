"""
Car Hunter Agent — entry point
"""
import asyncio
import logging
import random
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from src.scrapers.mobile_de   import MobileDeScaper
from src.scrapers.kleinanzeigen import KleinanzigenScraper
from src.core.database  import Database
from src.core.notifier  import Notifier
from src.core.analyzer  import Analyzer
from src.config         import Config

os.makedirs("logs", exist_ok=True)
os.makedirs("data",  exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=[
        logging.FileHandler("logs/agent.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("CarHunter")


async def process(listings, db, notifier, analyzer, source):
    new_count = 0
    for listing in listings:
        if db.exists(listing["id"]):
            continue

        # AI analysis
        analysis = await analyzer.analyze(listing)
        listing.update(analysis)

        db.save(listing)

        if listing.get("needs_repair"):
            log.info(f"[{source}] ⛔ Skipped (repair): {listing['title']}")
            continue

        score = listing.get("ai_score", 0)
        log.info(
            f"[{source}] 🚗 NEW | Score:{score:>3}/100 | "
            f"{listing.get('price','')}€ | {listing.get('title','')[:50]}"
        )

        await notifier.send_email(listing)
        await notifier.send_telegram(listing)
        new_count += 1

    return new_count


async def main():
    log.info("=" * 60)
    log.info("🚗  Car Hunter Agent — starting")
    log.info(f"    Price:  {Config.PRICE_MIN}–{Config.PRICE_MAX}€")
    log.info(f"    Year:   {Config.YEAR_MIN}+")
    log.info(f"    Email:  {Config.EMAIL_TO}")
    log.info(f"    AI:     {'Claude API' if Config.ANTHROPIC_API_KEY else 'rule-based'}")
    log.info("=" * 60)

    db       = Database()
    notifier = Notifier()
    analyzer = Analyzer()
    scrapers = [MobileDeScaper(), KleinanzigenScraper()]

    cycle = 0
    while True:
        cycle += 1
        ts = datetime.now().strftime("%H:%M:%S")
        log.info(f"─── Cycle #{cycle}  {ts} {'─'*30}")

        total_new = 0
        for scraper in scrapers:
            try:
                listings  = await scraper.fetch()
                new_count = await process(listings, db, notifier, analyzer, scraper.name)
                total_new += new_count
            except Exception as e:
                log.error(f"[{scraper.name}] Fatal: {e}", exc_info=True)

        stats = db.stats()
        log.info(
            f"Cycle #{cycle} done — new alerts: {total_new} | "
            f"DB total: {stats['total']} | last hour: {stats['last_hour']}"
        )

        delay = random.randint(Config.CHECK_INTERVAL_MIN, Config.CHECK_INTERVAL_MAX)
        log.info(f"Next check in {delay}s...\n")
        await asyncio.sleep(delay)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Agent stopped by user.")
