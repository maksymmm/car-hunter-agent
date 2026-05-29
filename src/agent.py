"""
Car Hunter Agent — головний файл
Моніторить mobile.de та kleinanzeigen.de кожні 1-3 хвилини
"""

import asyncio
import logging
import random
from datetime import datetime
from src.scrapers.mobile_de import MobileDeScaper
from src.scrapers.kleinanzeigen import KleinanzigenScraper
from src.database import Database
from src.notifier import Notifier
from src.analyzer import Analyzer
from src.config import Config

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s — %(message)s',
    handlers=[
        logging.FileHandler('logs/agent.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
log = logging.getLogger("CarHunter")


async def process_listings(listings, db, notifier, analyzer, source):
    new_count = 0
    for listing in listings:
        # Перевірка дублікатів
        if db.exists(listing['id']):
            continue

        # AI аналіз оголошення
        analysis = await analyzer.analyze(listing)
        listing['ai_score']    = analysis['score']
        listing['ai_summary']  = analysis['summary']
        listing['is_suspicious'] = analysis['suspicious']
        listing['needs_repair']  = analysis['needs_repair']

        # Пропускаємо підозрілі або ті що потребують ремонту
        if listing['needs_repair']:
            log.info(f"[{source}] Пропущено (ремонт): {listing['title']}")
            db.save(listing)
            continue

        # Зберігаємо в БД
        db.save(listing)
        new_count += 1

        # Відправляємо сповіщення
        log.info(f"[{source}] 🚗 НОВЕ: {listing['title']} | "
                 f"{listing['price']}€ | Score: {listing['ai_score']}/10")
        await notifier.send_email(listing)

    return new_count


async def main():
    log.info("=" * 60)
    log.info("🚗 Car Hunter Agent запущено")
    log.info(f"Цільова пошта: {Config.EMAIL_TO}")
    log.info("=" * 60)

    db       = Database()
    notifier = Notifier()
    analyzer = Analyzer()

    scrapers = [
        MobileDeScaper(),
        KleinanzigenScraper(),
    ]

    cycle = 0
    while True:
        cycle += 1
        log.info(f"--- Цикл #{cycle} | {datetime.now().strftime('%H:%M:%S')} ---")

        total_new = 0
        for scraper in scrapers:
            try:
                listings = await scraper.fetch()
                log.info(f"[{scraper.name}] Знайдено {len(listings)} оголошень")
                new = await process_listings(
                    listings, db, notifier, analyzer, scraper.name
                )
                total_new += new
            except Exception as e:
                log.error(f"[{scraper.name}] Помилка: {e}")

        log.info(f"Цикл #{cycle} завершено. Нових: {total_new}")

        # Чекаємо 1-3 хвилини (випадково щоб не виглядати як бот)
        delay = random.randint(60, 180)
        log.info(f"Наступна перевірка через {delay} сек...")
        await asyncio.sleep(delay)


if __name__ == "__main__":
    asyncio.run(main())
