"""
mobile.de scraper — uses internal XHR JSON endpoint
"""
import hashlib
import logging
import aiohttp
import random
from src.scrapers.base import BaseScraper
from src.config import Config

log = logging.getLogger("mobile.de")


class MobileDeScaper(BaseScraper):
    name = "mobile.de"

    # Internal search API discovered via DevTools
    API_URL = "https://www.mobile.de/api/srp/search"

    PARAMS = {
        "pageSize":    50,
        "page":        1,
        "sortField":   "creationTime",
        "sortOrder":   "DESCENDING",
        "minPrice":    Config.PRICE_MIN,
        "maxPrice":    Config.PRICE_MAX,
        "minFirstRegistrationDate": f"{Config.YEAR_MIN}-01",
        "damageUnrepaired": "NO_DAMAGE_UNREPAIRED",
        "categories":  "Car",
        "isSearchRequest": "true",
    }

    async def fetch(self) -> list[dict]:
        headers = {
            "User-Agent":      random.choice(Config.USER_AGENTS),
            "Accept":          "application/json",
            "Accept-Language": "de-DE,de;q=0.9",
            "Referer":         "https://www.mobile.de/",
            "x-requested-with": "XMLHttpRequest",
        }
        listings = []
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(self.API_URL, params=self.PARAMS, timeout=aiohttp.ClientTimeout(total=20)) as r:
                    if r.status != 200:
                        log.warning(f"HTTP {r.status} — falling back to HTML scraping")
                        return await self._html_fallback()
                    data = await r.json(content_type=None)

            items = data.get("items") or data.get("results") or data.get("ads") or []
            for item in items:
                listing = self._parse(item)
                if listing:
                    listings.append(listing)

        except Exception as e:
            log.error(f"API fetch error: {e}")
            return await self._html_fallback()

        log.info(f"[mobile.de] Fetched {len(listings)} listings via API")
        return listings

    def _parse(self, item: dict) -> dict | None:
        try:
            title = item.get("title","") or item.get("name","")
            desc  = item.get("description","") or item.get("text","")

            if self._contains_exclude(title + " " + desc):
                return None

            price_raw = item.get("price") or item.get("grossPrice") or {}
            if isinstance(price_raw, dict):
                price = int(price_raw.get("amount", 0) or 0)
            else:
                price = int(price_raw or 0)

            if not (Config.PRICE_MIN <= price <= Config.PRICE_MAX):
                return None

            attrs = item.get("attributes",{}) or item.get("vehicleDetails",{}) or {}

            year_raw = attrs.get("firstRegistration","") or attrs.get("year","")
            year = int(str(year_raw)[:4]) if year_raw else None
            if year and year < Config.YEAR_MIN:
                return None

            mileage_raw = attrs.get("mileage",{})
            if isinstance(mileage_raw, dict):
                mileage = int(mileage_raw.get("value",0) or 0)
            else:
                mileage = int(mileage_raw or 0)

            listing_id = str(item.get("id","") or item.get("adId",""))
            uid = hashlib.md5(f"mobile_{listing_id}".encode()).hexdigest()

            url = item.get("url","") or item.get("link","")
            if url and not url.startswith("http"):
                url = "https://www.mobile.de" + url

            images = []
            for img in (item.get("images",[]) or item.get("photos",[])):
                if isinstance(img, dict):
                    src = img.get("url","") or img.get("src","")
                    if src: images.append(src)
                elif isinstance(img, str):
                    images.append(img)

            seller = item.get("seller",{}) or {}
            seller_type = "Händler" if seller.get("isDealer") else "Privat"

            location = ""
            loc_raw = item.get("location",{}) or seller.get("location",{}) or {}
            if isinstance(loc_raw, dict):
                location = loc_raw.get("city","") or loc_raw.get("zipCode","")
            else:
                location = str(loc_raw)

            return {
                "id":          uid,
                "source":      self.name,
                "title":       title,
                "price":       price,
                "year":        year,
                "mileage":     mileage,
                "location":    location,
                "seller_type": seller_type,
                "description": desc,
                "url":         url,
                "images":      images[:5],
            }
        except Exception as e:
            log.debug(f"Parse error: {e}")
            return None

    async def _html_fallback(self) -> list[dict]:
        """Playwright HTML fallback if JSON endpoint fails"""
        from playwright.async_api import async_playwright
        import re

        listings = []
        url = (
            f"https://www.mobile.de/auto/search/"
            f"?minPrice={Config.PRICE_MIN}&maxPrice={Config.PRICE_MAX}"
            f"&minFirstRegistrationDate={Config.YEAR_MIN}-01"
            f"&damageUnrepaired=NO_DAMAGE_UNREPAIRED"
            f"&sortOption.sortBy=creationTime&sortOption.sortOrder=DESCENDING"
        )

        try:
            async with async_playwright() as pw:
                browser, page = await self._new_page(pw)
                await page.goto(url, wait_until="domcontentloaded", timeout=30000)
                await page.wait_for_timeout(2000)

                # Accept cookies if present
                try:
                    await page.click("button[data-testid='gdpr-accept-btn']", timeout=3000)
                except:
                    pass

                cards = await page.query_selector_all("article.result-item, div[data-testid='result-item']")
                for card in cards[:30]:
                    try:
                        title_el = await card.query_selector("h2, .result-item__title, [data-testid='title']")
                        title    = (await title_el.inner_text()).strip() if title_el else ""

                        if self._contains_exclude(title): continue

                        price_el = await card.query_selector(".price-label, [data-testid='price'], .result-item__price")
                        price_txt = (await price_el.inner_text()).strip() if price_el else "0"
                        price = int(re.sub(r"[^\d]", "", price_txt) or 0)
                        if not (Config.PRICE_MIN <= price <= Config.PRICE_MAX): continue

                        link_el = await card.query_selector("a[href]")
                        href = await link_el.get_attribute("href") if link_el else ""
                        if href and not href.startswith("http"):
                            href = "https://www.mobile.de" + href

                        uid = hashlib.md5(f"mobile_html_{href}".encode()).hexdigest()

                        listings.append({
                            "id":          uid,
                            "source":      self.name,
                            "title":       title,
                            "price":       price,
                            "year":        None,
                            "mileage":     None,
                            "location":    "",
                            "seller_type": "",
                            "description": "",
                            "url":         href,
                            "images":      [],
                        })
                    except:
                        continue
                await browser.close()
        except Exception as e:
            log.error(f"HTML fallback error: {e}")

        log.info(f"[mobile.de] HTML fallback: {len(listings)} listings")
        return listings
