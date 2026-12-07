import logging
import re
from contextvars import ContextVar
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from html import escape
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
from sqlalchemy import select

from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import KeywordGroup, UserSettings
from app.services.g2b_client import KST, sanitize_g2b_url
from app.services.keyword_service import group_keywords

_SENDING = ContextVar("telegram_sending", default=False)


def parse_chat_ids(raw: str | None) -> list[str]:
    """Accept comma/whitespace separated destinations, preserving first order."""
    return list(dict.fromkeys(re.findall(r"[^,\s]+", raw or "")))


def _text(value):
    return "" if value is None else str(value).strip()


def _safe_url(value):
    value = sanitize_g2b_url(_text(value)) or ""
    try:
        parsed = urlsplit(value)
        _ = parsed.port  # urlsplit validates a supplied port on access.
        if (parsed.scheme.lower() in {"http", "https"} and parsed.hostname
                and not any(c.isspace() or ord(c) < 32 for c in value)):
            return value
    except ValueError:
        pass
    return ""


def _amount(value):
    text = _text(value)
    if not text:
        return ""
    try:
        number = Decimal(text.replace(",", ""))
        if number.is_finite():
            return f"{number:,.0f}원"
    except InvalidOperation:
        pass
    return text


def _app_bid_url(app_url, bid_ntce_no):
    base = _safe_url(app_url) or "https://g2b.ttacom.net"
    if not bid_ntce_no:
        return base
    parsed = urlsplit(base)
    params = [
        (key, val)
        for key, val in parse_qsl(parsed.query, keep_blank_values=True)
        if key != "bid"
    ]
    params.append(("bid", bid_ntce_no))
    return urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path or "/", urlencode(params), parsed.fragment)
    )


def format_bid_notification(bid, *, matched_keywords=None, index=None,
                            app_url="https://g2b.ttacom.net"):
    def field(key):
        return _text(bid.get(key))

    def e(value):
        return escape(str(value), quote=True)

    title = field("bid_ntce_nm")
    division = field("bsns_div_nm")
    heading = " ".join(part for part in (f"[{division}]" if division else "", title) if part)
    lines = []
    if heading:
        lines.append((f"{e(index)}. " if index is not None else "") + f"<b>{e(heading)}</b>")
    if field("bid_ntce_no"):
        lines.append(f"• 공고번호: {e(field('bid_ntce_no'))}")
    demand, notice = field("dmnd_instt_nm"), field("ntce_instt_nm")
    if demand and notice and demand != notice:
        lines.append(f"• 수요기관: {e(demand)} (공고: {e(notice)})")
    elif demand or notice:
        lines.append(f"• 기관: {e(demand or notice)}")
    price, budget = _amount(bid.get("presmpt_prce")), _amount(bid.get("asign_bdgt_amt"))
    if price:
        lines.append(f"• 추정가격: {e(price)}" + (f" (배정예산: {e(budget)})" if budget else ""))
    elif budget:
        lines.append(f"• 배정예산: {e(budget)}")
    methods = [field(key) for key in ("cntrct_cncls_mthd_nm", "bidwinr_dcsn_mthd_nm") if field(key)]
    if methods:
        lines.append(f"• 방식: {e(' / '.join(methods))}")
    deadline = " ".join(filter(None, (field("bid_clse_date"), field("bid_clse_tm"))))
    opening = " ".join(filter(None, (field("openg_date"), field("openg_tm"))))
    if deadline:
        try:
            days = (date.fromisoformat(field("bid_clse_date")) - datetime.now(KST).date()).days
            deadline += f" ({'D-' + str(days) if days > 0 else 'D-Day' if days == 0 else '마감'})"
        except ValueError:
            pass
    dates = ([f"마감: {e(deadline)}"] if deadline else []) + ([f"개찰: {e(opening)}"] if opening else [])
    if dates:
        lines.append("• " + " · ".join(dates))
    keywords = [matched_keywords] if isinstance(matched_keywords, str) else (matched_keywords or [])
    keywords = [_text(term) for term in keywords if _text(term)]
    if keywords:
        lines.append(f"• 매칭: {e(', '.join(keywords))}")
    links = []
    for url, label in ((_safe_url(bid.get("bid_ntce_url")), "입찰 공고 보기"),
                       (_app_bid_url(app_url, field("bid_ntce_no")), "G2B 모니터에서 보기")):
        if url:
            links.append(f'<a href="{e(url)}">{label}</a>')
    if links:
        lines.append("🔗 " + " · ".join(links))
    return "\n".join(lines)


def _units(text):
    return len(text.encode("utf-16-le")) // 2


class _CardSplitter(HTMLParser):
    """Split only text boundaries; close/reopen tags, never cut entities/URLs."""

    def __init__(self, limit):
        super().__init__(convert_charrefs=True)
        self.limit = limit
        self.parts = []
        self.stack = []
        self.current = ""
        self.size = 0

    def _closing(self):
        return "".join(f"</{tag}>" for tag, _ in reversed(self.stack))

    def _flush(self):
        self.parts.append(self.current + self._closing())
        self.current = "".join(markup for _, markup in self.stack)
        self.size = _units(self.current)

    def handle_starttag(self, tag, attrs):
        markup = "<" + tag + "".join(f' {key}="{escape(value or "", quote=True)}"' for key, value in attrs) + ">"
        if self.size + _units(markup + f"</{tag}>" + self._closing()) > self.limit:
            self._flush()
        self.stack.append((tag, markup))
        self.current += markup
        self.size += _units(markup)

    def handle_endtag(self, tag):
        self.stack.pop()
        markup = f"</{tag}>"
        self.current += markup
        self.size += _units(markup)

    def handle_data(self, data):
        for character in data:
            text = escape(character, quote=True)
            size = _units(text)
            if self.size + size + _units(self._closing()) > self.limit:
                self._flush()
            self.current += text
            self.size += size


def _notification_chunks(messages, group_name):
    # Leave ample room for the header and the final (part/total) suffix.
    name = _text(group_name)
    if _units(escape(name, quote=True)) > 500:
        short = ""
        for char in name:
            if _units(escape(short + char, quote=True)) > 499:
                break
            short += char
        name = short + "…"
    header = f"<b>📋 [G2B 신규 공고 {len(messages)}건 · {escape(name, quote=True)}]</b>"
    limit = 4000 - _units(header) - 64
    bodies, batch = [], ""
    for message in messages:
        parts = [message]
        if _units(message) > limit:
            parser = _CardSplitter(limit)
            parser.feed(message)
            parser.close()
            parts = [*parser.parts, parser.current]
        for part in parts:
            if batch and _units(batch + "\n\n" + part) > limit:
                bodies.append(batch)
                batch = ""
            batch = batch + "\n\n" + part if batch else part
    if batch:
        bodies.append(batch)
    return [header + (f" ({i}/{len(bodies)})" if len(bodies) > 1 else "") + "\n\n" + body
            for i, body in enumerate(bodies, 1)]


class _TelegramLogFilter(logging.Filter):
    def filter(self, record):
        return not _SENDING.get()


_HTTP_LOG_FILTER = _TelegramLogFilter()


def _protect_http_logs():
    # Filters on parents do not apply to records propagated by child loggers.
    names = {"httpx", "httpcore", *logging.Logger.manager.loggerDict}
    for name in names:
        if name in {"httpx", "httpcore"} or name.startswith(("httpx.", "httpcore.")):
            logging.getLogger(name).addFilter(_HTTP_LOG_FILTER)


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
        _protect_http_logs()
        for recipient in recipients:
            chat_ids = parse_chat_ids(recipient.telegram_chat_id)
            if not chat_ids:
                continue
            group = db.scalar(
                select(KeywordGroup).filter_by(
                    id=recipient.telegram_group_id, user_id=recipient.user_id
                )
            )
            if group is None:
                continue
            includes, excludes = [], []
            for kw in db.scalars(group_keywords(group)):
                if kw.is_active and _text(kw.keyword):
                    terms = includes if kw.keyword_type == "include" else excludes
                    terms.append(kw.keyword)
            if not includes:
                continue
            messages = []
            for bid in bids:
                title = (bid.get("bid_ntce_nm") or "").casefold()
                matched = [term for term in includes if term.casefold() in title]
                if not matched:
                    continue
                if any(term.casefold() in title for term in excludes):
                    continue
                messages.append(format_bid_notification(
                    bid, matched_keywords=matched, index=len(messages) + 1
                ))
            if not messages:
                continue
            chunks = _notification_chunks(messages, group.group_name)
            delivered_chats = 0
            delivered_chunks = 0
            for chat_id in chat_ids:
                chat_ok = True
                for chunk in chunks:
                    if _send(client, endpoint, recipient.user_id, chat_id, chunk, logger):
                        delivered_chunks += 1
                    else:
                        chat_ok = False
                if chat_ok:
                    delivered_chats += 1
            if delivered_chunks > 0:
                logger.info(
                    "Telegram delivered to user %d (group=%s, bids=%d, chats=%d/%d, chunks=%d)",
                    recipient.user_id,
                    group.group_name,
                    len(messages),
                    delivered_chats,
                    len(chat_ids),
                    delivered_chunks,
                )


def _send(client, endpoint, user_id, chat_id, message, logger) -> bool:
    token = _SENDING.set(True)
    try:
        response = client.post(
            endpoint,
            json={
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            },
        )
        response.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        detail = (
            f"{type(exc).__name__} status={exc.response.status_code}"
            if isinstance(exc, httpx.HTTPStatusError)
            else type(exc).__name__
        )
        logger.warning("Telegram delivery failed for user %d (%s)", user_id, detail)
        return False
    finally:
        _SENDING.reset(token)
