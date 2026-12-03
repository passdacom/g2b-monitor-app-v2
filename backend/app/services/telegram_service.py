from html import escape

import httpx
from sqlalchemy import select

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import KeywordGroup, UserSettings
from app.services.g2b_client import sanitize_g2b_url
from app.services.keyword_service import group_keywords


def format_bid_notification(bid):
    title = escape(bid.get("bid_ntce_nm") or "")
    agency = escape(bid.get("ntce_instt_nm") or "")
    url = sanitize_g2b_url(bid.get("bid_ntce_url"))
    if url and url.lower().startswith(("https://", "http://")):
        title = f'<a href="{escape(url, quote=True)}">{title}</a>'
    deadline = escape(f"{bid.get('bid_clse_date') or ''} {bid.get('bid_clse_tm') or ''}".strip())
    return f"{title}\n기관 {agency}\n마감 {deadline}"


def send_notifications_to_users(db, bids):
    settings = get_settings()
    if not bids or settings.TELEGRAM_DRY_RUN or not settings.TELEGRAM_BOT_TOKEN:
        return
    recipients = db.scalars(
        select(UserSettings).where(
            UserSettings.telegram_enabled.is_(True),
            UserSettings.telegram_chat_id != "",
            UserSettings.telegram_group_id.is_not(None),
        )
    )
    logger = get_logger("g2b.crawl", "crawl.log")
    endpoint = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    with httpx.Client(timeout=15.0) as client:
        for recipient in recipients:
            group = db.scalar(
                select(KeywordGroup).filter_by(
                    id=recipient.telegram_group_id, user_id=recipient.user_id
                )
            )
            if group is None:
                continue
            includes, excludes = [], []
            for kw in db.scalars(group_keywords(group)):
                if kw.is_active:
                    terms = includes if kw.keyword_type == "include" else excludes
                    terms.append(kw.keyword.casefold())
            if not includes:
                continue
            messages = []
            for bid in bids:
                title = (bid.get("bid_ntce_nm") or "").casefold()
                if includes and not any(term in title for term in includes):
                    continue
                if any(term in title for term in excludes):
                    continue
                messages.append(format_bid_notification(bid))
            # Stay under Telegram's 4096 character limit while grouping a page of alerts.
            batch = ""
            for msg in messages:
                if batch and len(batch) + len(msg) + 2 > 4000:
                    _send(client, endpoint, recipient, batch, logger)
                    batch = ""
                batch = f"{batch}\n\n{msg}" if batch else msg
            if batch:
                _send(client, endpoint, recipient, batch, logger)


def _send(client, endpoint, recipient, message, logger):
    try:
        response = client.post(
            endpoint,
            json={
                "chat_id": recipient.telegram_chat_id,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        detail = (
            f"{type(exc).__name__} status={exc.response.status_code}"
            if isinstance(exc, httpx.HTTPStatusError)
            else type(exc).__name__
        )
        logger.warning(
            "Telegram delivery failed for user %d (%s)", recipient.user_id, detail
        )
