"""
Base scraper — shared Playwright logic, proxy/UA rotation
"""
import random
import logging
from abc import ABC, abstractmethod
from playwright.async_api import async_playwright
from src.config import Config

log = logging.getLogger("Scraper")


class BaseScraper(ABC):
    name = "base"

    def _random_ua(self):
        return random.choice(Config.USER_AGENTS)

    def _random_proxy(self):
        if Config.PROXY_LIST:
            p = random.choice(Config.PROXY_LIST)
            return {"server": p}
        return None

    async def _new_page(self, playwright):
        proxy = self._random_proxy()
        browser = await playwright.chromium.launch(
            headless=True,
            proxy=proxy,
            args=["--no-sandbox","--disable-dev-shm-usage","--disable-blink-features=AutomationControlled"],
        )
        ctx = await browser.new_context(
            user_agent=self._random_ua(),
            viewport={"width": random.randint(1200,1920), "height": random.randint(800,1080)},
            locale="de-DE",
            timezone_id="Europe/Berlin",
            extra_http_headers={"Accept-Language": "de-DE,de;q=0.9"},
        )
        # Hide automation signals
        await ctx.add_init_script("""
            Object.defineProperty(navigator,'webdriver',{get:()=>undefined});
            Object.defineProperty(navigator,'plugins',{get:()=>[1,2,3]});
        """)
        page = await ctx.new_page()
        return browser, page

    @abstractmethod
    async def fetch(self) -> list[dict]:
        """Return list of listing dicts"""
        pass

    def _contains_exclude(self, text: str) -> bool:
        t = text.lower()
        return any(kw in t for kw in Config.EXCLUDE_KEYWORDS)
