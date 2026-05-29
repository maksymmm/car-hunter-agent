"""
AI Аналізатор — використовує Claude API для аналізу оголошень
"""

import logging
import re
import anthropic
from src.config import Config

log = logging.getLogger("Analyzer")


class Analyzer:
    def __init__(self):
        if Config.ANTHROPIC_API_KEY:
            self.client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
            self.use_ai = True
            log.info("AI аналіз: увімкнено (Claude API)")
        else:
            self.use_ai = False
            log.info("AI аналіз: вимкнено (немає API ключа), використовуємо правила")

    async def analyze(self, listing: dict) -> dict:
        """Аналізує оголошення і повертає оцінку"""
        if self.use_ai:
            return await self._ai_analyze(listing)
        else:
            return self._rule_based_analyze(listing)

    async def _ai_analyze(self, listing: dict) -> dict:
        """Аналіз через Claude API"""
        try:
            text = f"""
Оголошення про продаж авто:
Назва: {listing.get('title', '')}
Ціна: {listing.get('price', '')} EUR
Рік: {listing.get('year', '')}
Пробіг: {listing.get('mileage', '')} км
Місто: {listing.get('location', '')}
Продавець: {listing.get('seller_type', '')}
Опис: {listing.get('description', '')[:800]}

Проаналізуй це оголошення і відповідь ТІЛЬКИ JSON:
{{
  "score": <число 1-10, де 10 = ідеальна угода>,
  "summary": "<2-3 речення українською про цей автомобіль>",
  "suspicious": <true/false — підозрілий продавець або оголошення>,
  "needs_repair": <true/false — потребує ремонту>,
  "is_dealer": <true/false — схоже на дилера а не приватника>,
  "cheap_reason": "<чому дешево або null>"
}}
"""
            message = self.client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=400,
                messages=[{"role": "user", "content": text}]
            )

            import json
            raw = message.content[0].text.strip()
            # Видаляємо markdown якщо є
            raw = re.sub(r'```json|```', '', raw).strip()
            result = json.loads(raw)
            return {
                'score':       result.get('score', 5),
                'summary':     result.get('summary', ''),
                'suspicious':  result.get('suspicious', False),
                'needs_repair': result.get('needs_repair', False),
                'is_dealer':   result.get('is_dealer', False),
            }
        except Exception as e:
            log.error(f"AI аналіз помилка: {e}")
            return self._rule_based_analyze(listing)

    def _rule_based_analyze(self, listing: dict) -> dict:
        """Аналіз на основі правил (без AI)"""
        text = (
            (listing.get('title', '') + ' ' +
             listing.get('description', '')).lower()
        )

        # Перевіряємо стоп-слова
        needs_repair = any(kw in text for kw in Config.EXCLUDE_KEYWORDS)

        # Підозрілі ознаки
        suspicious_keywords = [
            'schnell verkaufen', 'dringend', 'sofort',
            'kein tüv', 'ohne tüv', 'as is'
        ]
        suspicious = any(kw in text for kw in suspicious_keywords)

        # Дилер?
        dealer_keywords = ['autohändler', 'autohaus', 'händler', 'gmbh']
        is_dealer = (
            listing.get('seller_type', '').lower() == 'dealer' or
            any(kw in text for kw in dealer_keywords)
        )

        # Базовий скор
        score = 5
        price = listing.get('price', 0)
        year  = listing.get('year', 2017)
        mileage = listing.get('mileage', 200000)

        if price and price < 6000:
            score += 1
        if year and year >= 2019:
            score += 1
        if mileage and mileage < 100000:
            score += 2
        if needs_repair:
            score -= 4
        if suspicious:
            score -= 2
        if is_dealer:
            score -= 1

        score = max(1, min(10, score))

        summary = f"{'⚠️ Потребує ремонту. ' if needs_repair else ''}"
        summary += f"{'🚨 Підозрілий продавець. ' if suspicious else ''}"
        summary += f"Рік {year}, пробіг {mileage} км, ціна {price}€."

        return {
            'score':        score,
            'summary':      summary,
            'suspicious':   suspicious,
            'needs_repair': needs_repair,
            'is_dealer':    is_dealer,
        }
