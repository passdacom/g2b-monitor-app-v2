from datetime import datetime, timedelta

from sqlalchemy import delete, func, insert, or_, select

from app.core.logging import get_logger
from app.db.base import utcnow
from app.db.models import BidNotice, BidParticipation, SuccessfulBid
from app.services.g2b_client import DIVISIONS, KST, ParticipationFetchError


def fetch_for_bid(db, api, bid):
    notice = db.scalar(select(BidNotice).filter_by(bid_ntce_no=bid.bid_ntce_no))
    return api.fetch_participation_new_api_only(
        bid.bid_ntce_no,
        bid.openg_date or (notice and notice.openg_date),
        DIVISIONS.get(bid.bsns_div_nm or (notice and notice.bsns_div_nm)),
        bid.openg_tm or (notice and notice.openg_tm),
        bid_ntce_ord=bid.bid_ntce_ord,
    )


def replace_participations(db, bid_ntce_no, items):
    if not items:
        return 0
    bid = db.scalar(
        select(SuccessfulBid)
        .filter_by(bid_ntce_no=bid_ntce_no)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if not bid or (bid.prtcpt_cnum is not None and len(items) < bid.prtcpt_cnum):
        return 0
    payload = []
    for row in items:
        data = dict(row, bid_ntce_no=bid_ntce_no)
        if (
            data.get("sucsf_yn") is None
            and not bid.fail_reason
            and bid.sucsfbid_cmpny_nm
            and (data.get("cmpny_nm") or "").strip() == bid.sucsfbid_cmpny_nm.strip()
            and (
                bid.sucsfbid_amt is None
                or data.get("bid_amt") is None
                or data["bid_amt"] == bid.sucsfbid_amt
            )
        ):
            data["sucsf_yn"] = "Y"
        payload.append(data)
    with db.begin_nested():
        db.execute(delete(BidParticipation).where(BidParticipation.bid_ntce_no == bid_ntce_no))
        db.execute(insert(BidParticipation), payload)
    return len(items)


def run_retry_batch(db, api, limit=30, checkpoint=None, lookback_days: int | None = 30):
    actual = (
        select(func.count(BidParticipation.id))
        .where(BidParticipation.bid_ntce_no == SuccessfulBid.bid_ntce_no)
        .scalar_subquery()
    )
    conditions = [
        SuccessfulBid.fail_reason.is_(None),
        SuccessfulBid.participation_retry_count < 5,
        or_(
            SuccessfulBid.participation_last_tried_at.is_(None),
            SuccessfulBid.participation_last_tried_at < utcnow() - timedelta(minutes=30),
        ),
        actual < func.coalesce(SuccessfulBid.prtcpt_cnum, 1),
    ]
    if lookback_days is not None:
        cutoff = datetime.now(KST).date() - timedelta(days=lookback_days)
        conditions.append(SuccessfulBid.openg_date >= cutoff.isoformat())
    eligible = select(SuccessfulBid).where(*conditions)
    batch_limit = min(limit, 30)
    attempts = 0
    try:
        if batch_limit <= 0:
            return 0
        candidate_ids = db.scalars(
            select(SuccessfulBid.id)
            .where(*conditions)
            .order_by(SuccessfulBid.openg_date.desc().nulls_last(), SuccessfulBid.id.desc())
            .limit(batch_limit)
        ).all()
        for bid_id in candidate_ids:
            if checkpoint:
                checkpoint({"attempts": attempts})
            bid = db.scalar(
                eligible.where(SuccessfulBid.id == bid_id).with_for_update(skip_locked=True)
            )
            if bid is None:
                continue
            bid.participation_retry_count += 1
            bid.participation_last_tried_at = utcnow()
            db.commit()
            attempts += 1
            try:
                items = fetch_for_bid(db, api, bid)
                replace_participations(db, bid.bid_ntce_no, items)
                db.commit()
            except ParticipationFetchError as exc:
                db.rollback()
                get_logger("g2b.crawl", "crawl.log").warning("Bid %s: %s", bid.bid_ntce_no, exc)
    finally:
        api.clear_participation_cache()
    return attempts
