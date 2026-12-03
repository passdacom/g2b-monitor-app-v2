from datetime import datetime, timedelta

from sqlalchemy import String, func

from app.core.logging import get_logger
from app.db.models import BidNotice, SuccessfulBid, SystemSetting
from app.db.session import insert_for
from app.schemas.admin import CrawlParams
from app.services import telegram_service
from app.services.g2b_client import KST

DEFAULT_MAX_FUTURE_DAYS = 120


def max_future_days(db):
    setting = db.get(SystemSetting, "max_future_days")
    return int(setting.value) if setting else DEFAULT_MAX_FUTURE_DAYS


def open_deadline(row, now):
    day = row.get("bid_clse_date")
    minute = (row.get("bid_clse_tm") or "2359").replace(":", "")[:4]
    try:
        deadline = datetime.strptime(f"{day} {minute}", "%Y-%m-%d %H%M").replace(tzinfo=KST)
    except ValueError:
        return False
    return deadline > now


def save_page(db, model, items, cutoff):
    rows = {}
    cutoff_fields = ("bid_ntce_date", "bid_clse_date") if model is BidNotice else ("openg_date",)
    lengths = {
        c.name: c.type.length
        for c in model.__table__.columns
        if isinstance(c.type, String) and c.type.length
    }
    for item in items:
        row = dict(item)
        for key, value in item.items():
            if isinstance(value, str):
                if key.endswith("_date"):
                    value = value.strip() or None
                if value and key in lengths:
                    value = value[: lengths[key]]
                row[key] = value
        if not row.get("bid_ntce_no") or any(
            (row.get(key) or "") > cutoff for key in cutoff_fields
        ):
            continue
        rows[row["bid_ntce_no"]] = row
    if not rows:
        return 0
    table = model.__table__
    stmt = insert_for(db.get_bind(), table)
    if model is SuccessfulBid:
        stmt = stmt.on_conflict_do_update(
            index_elements=["bid_ntce_no"],
            set_={"prtcpt_cnum": func.coalesce(stmt.excluded.prtcpt_cnum, table.c.prtcpt_cnum)},
        )
        db.execute(stmt, list(rows.values()))
        db.commit()
        return len(rows)
    stmt = stmt.on_conflict_do_nothing(index_elements=["bid_ntce_no"]).returning(
        table.c.bid_ntce_no
    )
    inserted = db.scalars(stmt, list(rows.values())).all()
    db.commit()
    now = datetime.now(KST)
    alerts = [rows[no] for no in inserted if open_deadline(rows[no], now)]
    if alerts:
        telegram_service.send_notifications_to_users(db, alerts)
    return len(inserted)


def run_crawl(db, api, params, checkpoint=None):
    options = CrawlParams.model_validate(params)
    today = datetime.now(KST).date()
    cutoff = (today + timedelta(days=max_future_days(db))).isoformat()
    last = options.end_date or today
    first = options.start_date or last - timedelta(days=options.days - 1)
    if first > last:
        raise ValueError("start_date must precede end_date")
    progress = {"bid_notices_inserted": 0, "successful_bids_processed": 0}
    logger = get_logger("g2b.crawl", "crawl.log")
    while first <= last:
        end = min(last, first + timedelta(days=options.chunk_days - 1))
        start_dt, end_dt = first.strftime("%Y%m%d0000"), end.strftime("%Y%m%d2359")
        for target in options.targets:
            if target == "bids":
                pages = api.iter_bid_notices(start_dt, end_dt, options.bsns_div_cd)
                model, counter = BidNotice, "bid_notices_inserted"
            else:
                pages = api.iter_successful_bids(start_dt, end_dt)
                model, counter = SuccessfulBid, "successful_bids_processed"
            progress.update(
                target=target, start_date=first.isoformat(), end_date=end.isoformat(), page=0
            )
            if checkpoint:
                checkpoint(progress)
            for items, page, total_pages, total in pages:
                progress[counter] += save_page(db, model, items, cutoff)
                progress.update(page=page, total_pages=total_pages, total_count=total)
                if checkpoint:
                    checkpoint(progress)
            logger.info(
                "Processed %s from %s through %s (%s=%d)",
                target,
                first,
                end,
                counter,
                progress[counter],
            )
        first = end + timedelta(days=1)
    return progress
