"""
Notifier — email + optional Telegram alerts
"""
import smtplib
import logging
import aiohttp
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from src.config import Config

log = logging.getLogger("Notifier")

SCORE_COLOR = {
    range(0,  40): "#e74c3c",
    range(40, 60): "#f39c12",
    range(60, 80): "#27ae60",
    range(80,101): "#2ecc71",
}

def score_color(score):
    for r, c in SCORE_COLOR.items():
        if score in r:
            return c
    return "#888888"

def score_stars(score):
    filled = round(score / 20)
    return "★" * filled + "☆" * (5 - filled)


class Notifier:
    async def send_email(self, listing: dict):
        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = (
                f"🚗 [{listing.get('ai_score',0)}/100] "
                f"{listing.get('title','Neues Auto')} — "
                f"{listing.get('price','')}€"
            )
            msg["From"] = Config.EMAIL_FROM
            msg["To"]   = Config.EMAIL_TO

            html = self._build_html(listing)
            msg.attach(MIMEText(html, "html", "utf-8"))

            # ukr.net uses SSL on 465, Gmail uses STARTTLS on 587
            if Config.SMTP_SSL:
                with smtplib.SMTP_SSL(Config.SMTP_HOST, Config.SMTP_PORT) as s:
                    s.login(Config.EMAIL_FROM, Config.EMAIL_PASSWORD)
                    s.sendmail(Config.EMAIL_FROM, Config.EMAIL_TO, msg.as_string())
            else:
                with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT) as s:
                    s.starttls()
                    s.login(Config.EMAIL_FROM, Config.EMAIL_PASSWORD)
                    s.sendmail(Config.EMAIL_FROM, Config.EMAIL_TO, msg.as_string())

            log.info(f"Email sent: {listing.get('title')}")
        except Exception as e:
            log.error(f"Email error: {e}")

    def _build_html(self, l: dict) -> str:
        score  = l.get("ai_score", 0)
        color  = score_color(score)
        stars  = score_stars(score)
        images = l.get("images", [])
        img_html = ""
        if images:
            img_html = f'<img src="{images[0]}" style="max-width:100%;border-radius:8px;margin-bottom:12px;" />'

        flags = ""
        if l.get("is_suspicious"): flags += '<span style="background:#e74c3c;color:white;padding:2px 8px;border-radius:4px;margin-right:6px;font-size:12px;">🚨 Verdächtig</span>'
        if l.get("is_dealer"):     flags += '<span style="background:#f39c12;color:white;padding:2px 8px;border-radius:4px;margin-right:6px;font-size:12px;">🏢 Händler</span>'
        if l.get("needs_repair"):  flags += '<span style="background:#c0392b;color:white;padding:2px 8px;border-radius:4px;font-size:12px;">🔧 Reparatur</span>'

        return f"""
<!DOCTYPE html><html><body style="font-family:Arial,sans-serif;max-width:600px;margin:0 auto;background:#f5f5f5;padding:20px;">
<div style="background:white;border-radius:12px;overflow:hidden;box-shadow:0 2px 12px rgba(0,0,0,0.1);">
  <div style="background:{color};padding:20px;text-align:center;">
    <div style="font-size:32px;color:white;font-weight:bold;">{score}/100</div>
    <div style="font-size:24px;color:white;">{stars}</div>
    <div style="color:rgba(255,255,255,0.9);font-size:14px;">Deal Score</div>
  </div>
  <div style="padding:24px;">
    {img_html}
    <h2 style="margin:0 0 8px;color:#2c3e50;">{l.get('title','')}</h2>
    <div style="margin-bottom:12px;">{flags}</div>
    <table style="width:100%;border-collapse:collapse;margin-bottom:16px;">
      <tr style="background:#f8f9fa;">
        <td style="padding:8px 12px;font-weight:bold;color:#666;">💰 Preis</td>
        <td style="padding:8px 12px;font-size:20px;font-weight:bold;color:#27ae60;">{l.get('price','')} €</td>
      </tr>
      <tr>
        <td style="padding:8px 12px;font-weight:bold;color:#666;">📅 Baujahr</td>
        <td style="padding:8px 12px;">{l.get('year','—')}</td>
      </tr>
      <tr style="background:#f8f9fa;">
        <td style="padding:8px 12px;font-weight:bold;color:#666;">🛣️ Kilometerstand</td>
        <td style="padding:8px 12px;">{l.get('mileage','—')} km</td>
      </tr>
      <tr>
        <td style="padding:8px 12px;font-weight:bold;color:#666;">📍 Ort</td>
        <td style="padding:8px 12px;">{l.get('location','—')}</td>
      </tr>
      <tr style="background:#f8f9fa;">
        <td style="padding:8px 12px;font-weight:bold;color:#666;">👤 Verkäufer</td>
        <td style="padding:8px 12px;">{l.get('seller_type','—')}</td>
      </tr>
      <tr>
        <td style="padding:8px 12px;font-weight:bold;color:#666;">🌐 Quelle</td>
        <td style="padding:8px 12px;">{l.get('source','—')}</td>
      </tr>
    </table>
    <div style="background:#eaf4fb;border-left:4px solid #3498db;padding:12px 16px;border-radius:4px;margin-bottom:16px;">
      <strong>🤖 KI-Analyse:</strong><br/>
      <span style="color:#2c3e50;">{l.get('ai_summary','')}</span>
    </div>
    <a href="{l.get('url','#')}" style="display:block;background:{color};color:white;text-align:center;padding:14px;border-radius:8px;text-decoration:none;font-weight:bold;font-size:16px;">
      🔗 Inserat öffnen →
    </a>
  </div>
  <div style="background:#f8f9fa;padding:12px;text-align:center;color:#999;font-size:12px;">
    Car Hunter Agent • {l.get('source','')} • Auto-Benachrichtigung
  </div>
</div>
</body></html>"""

    async def send_telegram(self, listing: dict):
        if not Config.TELEGRAM_TOKEN or not Config.TELEGRAM_CHAT_ID:
            return
        try:
            score = listing.get("ai_score", 0)
            text  = (
                f"🚗 *{listing.get('title','')}*\n"
                f"💰 {listing.get('price','')}€  |  📅 {listing.get('year','')}  |  🛣 {listing.get('mileage','')} km\n"
                f"📍 {listing.get('location','')}  |  🌐 {listing.get('source','')}\n"
                f"🤖 Score: *{score}/100*\n"
                f"_{listing.get('ai_summary','')}_\n\n"
                f"[Inserat öffnen]({listing.get('url','')})"
            )
            url = f"https://api.telegram.org/bot{Config.TELEGRAM_TOKEN}/sendMessage"
            async with aiohttp.ClientSession() as session:
                await session.post(url, json={
                    "chat_id":    Config.TELEGRAM_CHAT_ID,
                    "text":       text,
                    "parse_mode": "Markdown",
                    "disable_web_page_preview": False,
                })
        except Exception as e:
            log.error(f"Telegram error: {e}")
