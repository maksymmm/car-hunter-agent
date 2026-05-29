"""
AI Analyzer — uses Claude API or rule-based fallback
"""
import re
import json
import logging
import anthropic
from src.config import Config

log = logging.getLogger("Analyzer")


class Analyzer:
    def __init__(self):
        if Config.ANTHROPIC_API_KEY:
            self.client  = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
            self.use_ai  = True
            log.info("AI analysis: Claude API enabled")
        else:
            self.client = None
            self.use_ai = False
            log.info("AI analysis: rule-based (no API key)")

    async def analyze(self, listing: dict) -> dict:
        if self.use_ai:
            try:
                return await self._claude(listing)
            except Exception as e:
                log.warning(f"Claude failed ({e}), falling back to rules")
        return self._rules(listing)

    async def _claude(self, listing: dict) -> dict:
        prompt = f"""Analysiere diese deutsche Autoannonce und antworte NUR mit JSON:

Titel: {listing.get('title','')}
Preis: {listing.get('price','')} EUR
Jahr: {listing.get('year','')}
Kilometerstand: {listing.get('mileage','')} km
Ort: {listing.get('location','')}
Verkäufer: {listing.get('seller_type','')}
Beschreibung: {listing.get('description','')[:1000]}

JSON-Format (KEIN Markdown, NUR JSON):
{{
  "score": <0-100 Dealqualität>,
  "summary": "<2-3 Sätze auf Deutsch über Vor/Nachteile>",
  "suspicious": <true/false>,
  "needs_repair": <true/false>,
  "is_dealer": <true/false>,
  "cheap_reason": "<Grund für günstigen Preis oder null>"
}}"""

        msg = self.client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = msg.content[0].text.strip()
        raw = re.sub(r"```json|```", "", raw).strip()
        data = json.loads(raw)
        return {
            "ai_score":     max(0, min(100, int(data.get("score", 50)))),
            "ai_summary":   data.get("summary", ""),
            "is_suspicious": bool(data.get("suspicious", False)),
            "needs_repair": bool(data.get("needs_repair", False)),
            "is_dealer":    bool(data.get("is_dealer", False)),
        }

    def _rules(self, listing: dict) -> dict:
        text = (listing.get("title","") + " " + listing.get("description","")).lower()

        needs_repair = any(kw in text for kw in Config.EXCLUDE_KEYWORDS)
        suspicious   = any(kw in text for kw in [
            "schnell verkaufen","dringend verkauf","sofort weg",
            "kein tüv","ohne tüv","as is","wie gesehen",
        ])
        is_dealer = (
            listing.get("seller_type","").lower() in ("dealer","händler") or
            any(kw in text for kw in ["autohaus","gmbh","autohändler","kfz-handel"])
        )

        score = 50
        price   = listing.get("price", 0) or 0
        year    = listing.get("year",  2017) or 2017
        mileage = listing.get("mileage", 200000) or 200000

        if price   < 6000:    score += 10
        if year    >= 2020:   score += 10
        if year    >= 2022:   score += 5
        if mileage < 80000:   score += 15
        if mileage < 50000:   score += 10
        if needs_repair:      score -= 40
        if suspicious:        score -= 20
        if is_dealer:         score -= 10

        score = max(0, min(100, score))

        parts = []
        if needs_repair: parts.append("⚠️ Reparaturbedarf erkannt.")
        if suspicious:   parts.append("🚨 Verdächtiges Inserat.")
        if is_dealer:    parts.append("🏢 Wahrscheinlich Händler.")
        parts.append(f"Baujahr {year}, {mileage} km, {price}€. Score: {score}/100.")
        summary = " ".join(parts)

        return {
            "ai_score":      score,
            "ai_summary":    summary,
            "is_suspicious": suspicious,
            "needs_repair":  needs_repair,
            "is_dealer":     is_dealer,
        }
