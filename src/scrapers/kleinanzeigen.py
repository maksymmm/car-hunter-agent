"""
kleinanzeigen.de scraper — Playwright HTML scraping
"""
import hashlib
import logging
import re
from playwright.async_api import async_playwright
from src.scrapers.base import BaseScraper
from src.config import Config

log = logging.getLogger("kleinanzeigen.de")


class KleinanzigenScraper(BaseScraper):
    name = "kleinanzeigen.de"

    URL = (
        f"https://www.kleinanzeigen.de/s-autos/angebote/"
        f"preis:{Config.PRICE_MIN}:{Config.PRICE_MAX}/"
        f"c216+autos.ez_i:{Config.YEAR_MIN}%2C"
        f"?sortingField=SORTING_DATE_DESCENDING"
    )

    async def fetch(self) -> list[dict]:
        listings = []
        try:
            async with async_playwright() as pw:
                browser, page = await self._new_page(pw)
                await page.goto(self.URL, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(random.uniform(1500, 3000))

                # Accept cookies
                try:
                    await page.click("#gdpr-banner-accept, button[data-testid='gdpr-accept']", timeout=3000)
                    await page.wait_for_timeout(1000)
                except:
                    pass

                cards = await page.query_selector_all("article.aditem, li.ad-listitem article")
                log.info(f"[kleinanzeigen] Found {len(cards)} cards on page")

                for card in cards[:40]:
                    try:
                        listing = await self._parse_card(card)
                        if listing:
                            listings.append(listing)
                    except Exception as e:
                        log.debug(f"Card parse error: {e}")

                await browser.close()
        except Exception as e:
            log.error(f"Kleinanzeigen error: {e}")

        log.info(f"[kleinanzeigen] Extracted {len(listings)} valid listings")
        return listings

    async def _parse_card(self, card) -> dict | None:
        # Title
        title_el = await card.query_selector("h2.text-module-begin a, .aditem-main--top--left h2 a, h2 a")
        if not title_el: return None
        title = (await title_el.inner_text()).strip()
        href  = await title_el.get_attribute("href") or ""
        url   = f"https://www.kleinanzeigen.de{href}" if href.startswith("/") else href

        if self._contains_exclude(title): return None

        # Price
        price_el  = await card.query_selector(".aditem-main--middle--price-shipping--price, p.aditem-main--middle--price")
        price_txt = (await price_el.inner_text()).strip() if price_el else "0"
        price     = int(re.sub(r"[^\d]", "", price_txt) or 0)
        if not (Config.PRICE_MIN <= price <= Config.PRICE_MAX): return None

        # Description snippet
        desc_el = await card.query_selector(".aditem-main--middle--description, p.aditem-main--middle--description")
        desc    = (await desc_el.inner_text()).strip() if desc_el else ""
        if self._contains_exclude(desc): return None

        # Location & date
        loc_el  = await card.query_selector(".aditem-main--top--left span, span[class*='location']")
        location = (await loc_el.inner_text()).strip() if loc_el else ""

        # Image
        img_el = await card.query_selector("img[src], img[data-src]")
        img_src = ""
        if img_el:
            img_src = await img_el.get_attribute("src") or await img_el.get_attribute("data-src") or ""

        # Extract year & mileage from title/desc
        year    = self._extract_year(title + " " + desc)
        mileage = self._extract_mileage(title + " " + desc)

        if year and year < Config.YEAR_MIN: return None

        uid = hashlib.md5(f"kaz_{url}".encode()).hexdigest()

        return {
            "id":          uid,
            "source":      self.name,
            "title":       title,
            "price":       price,
            "year":        year,
            "mileage":     mileage,
            "location":    location,
            "seller_type": "Privat",  # kleinanzeigen is mostly private
            "description": desc,
            "url":         url,
            "images":      [img_src] if img_src else [],
        }

    def _extract_year(self, text: str) -> int | None:
        m = re.search(r"\b(201[7-9]|202[0-9])\b", text)
        return int(m.group(1)) if m else None

    def _extract_mileage(self, text: str) -> int | None:
        m = re.search(r"(\d[\d\.]+)\s*km", text, re.IGNORECASE)
        if m:
            return int(re.sub(r"\.", "", m.group(1)))
        return None


import random
