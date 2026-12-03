import re
from datetime import datetime, timedelta

from sqlalchemy import case, func, or_, select

from app.db.models import BidNotice, CrawlJob, FilterKeyword, KeywordGroup, SuccessfulBid
from app.schemas import fields
from app.services.g2b_client import KST, sanitize_g2b_url


def bid_dict(bid):
    return fields(bid) | {"bidNtceUrl": sanitize_g2b_url(bid.bid_ntce_url)}


def apply_keyword_filters(stmt, model_col, user_id, use_keywords, *, db):
    if user_id is None or not use_keywords:
        return stmt
    terms = db.execute(
        select(FilterKeyword.keyword_type, FilterKeyword.keyword)
        .join(KeywordGroup, FilterKeyword.group_id == KeywordGroup.id)
        .where(
            KeywordGroup.user_id == user_id,
            KeywordGroup.is_active.is_(True),
            FilterKeyword.user_id == user_id,
            FilterKeyword.is_active.is_(True),
        )
    )
    includes = []
    for kind, term in terms:
        match = model_col.icontains(term, autoescape=True)
        if kind == "include":
            includes.append(match)
        else:
            stmt = stmt.where(~match)
    return stmt.where(or_(*includes)) if includes else stmt


def filtered(db, model, date_col, opts, user):
    stmt = select(model)
    if opts.search:
        stmt = stmt.where(
            or_(
                *(
                    col.icontains(opts.search, autoescape=True)
                    for col in (model.bid_ntce_nm, model.bid_ntce_no, model.ntce_instt_nm)
                )
            )
        )
    if opts.start_date:
        stmt = stmt.where(date_col >= opts.start_date.isoformat())
    if opts.end_date:
        stmt = stmt.where(date_col <= opts.end_date.isoformat())
    if opts.bsns_div:
        stmt = stmt.where(model.bsns_div_nm == opts.bsns_div)
    return apply_keyword_filters(
        stmt, model.bid_ntce_nm, user and user.id, opts.use_keywords, db=db
    )


def statuses():
    today = datetime.now(KST).date()
    active = BidNotice.bid_clse_date >= today.isoformat()
    closing = active & (BidNotice.bid_clse_date <= (today + timedelta(days=3)).isoformat())
    return {
        "active": active,
        "closing": closing,
        "closed": (BidNotice.bid_clse_date < today.isoformat()) | BidNotice.bid_clse_date.is_(None),
        "today": BidNotice.bid_ntce_date == today.isoformat(),
    }


def metrics(db, stmt, conditions):
    counts = [func.count().label("totalBids")]
    for key in ("active", "closing", "today"):
        counts.append(func.count().filter(conditions[key]).label(key + "Bids"))
    return dict(
        db.execute(stmt.with_only_columns(*counts, maintain_column_froms=True)).mappings().one()
    )


def pagination(opts, total, items):
    return {
        "items": items,
        "total": total,
        "page": opts.skip // opts.size + 1,
        "per_page": opts.size,
        "pages": (total + opts.size - 1) // opts.size,
    }


def list_bids(db, opts, user):
    stmt = filtered(db, BidNotice, BidNotice.bid_ntce_date, opts, user)
    conditions = statuses()
    summary = metrics(db, stmt, conditions)
    total = summary.pop("totalBids")
    if opts.status:
        stmt = stmt.where(conditions[opts.status])
        total = db.scalar(stmt.with_only_columns(func.count(), maintain_column_froms=True))
    order = getattr(BidNotice, opts.sort)
    rows = db.scalars(
        stmt.order_by(order.desc().nulls_last(), BidNotice.id.desc())
        .offset(opts.skip)
        .limit(opts.size)
    )
    return (
        pagination(opts, total, [bid_dict(row) for row in rows])
        | summary
        | {"fetchedAt": datetime.now(KST)}
    )


def summary(db):
    counts = metrics(db, select(BidNotice), statuses())
    last = db.scalar(
        select(func.max(CrawlJob.finished_at)).where(
            CrawlJob.status == "completed", CrawlJob.job_type != "retry"
        )
    )
    if last is None:
        last = db.scalar(select(func.max(BidNotice.created_at)))
    return counts | {"lastSyncAt": last}


def list_successful_bids(db, opts, user):
    stmt = filtered(db, SuccessfulBid, SuccessfulBid.openg_date, opts, user)
    total = db.scalar(stmt.with_only_columns(func.count(), maintain_column_froms=True))
    stmt = (
        stmt.add_columns(BidNotice.bid_ntce_url)
        .outerjoin(BidNotice, SuccessfulBid.bid_ntce_no == BidNotice.bid_ntce_no)
        .order_by(SuccessfulBid.openg_date.desc().nulls_last(), SuccessfulBid.id.desc())
        .offset(opts.skip)
        .limit(opts.size)
    )
    return pagination(
        opts,
        total,
        [fields(row) | {"bidNtceUrl": sanitize_g2b_url(url)} for row, url in db.execute(stmt)],
    )


def title_contains_any(words):
    return or_(*(BidNotice.bid_ntce_nm.icontains(word, autoescape=True) for word in words))


def similar_bids(db, bid, same_institution):
    title = bid.bid_ntce_nm or ""
    brackets = re.findall(r"\(([^()]{2,})\)", title)
    cleaned = re.sub(r"\([^)]*\)|(?:19|20)\d{2}(?:년도?)?|'\d{2}|제?\d+[차회]", " ", title)
    pattern = " ".join(cleaned.split())
    stop = {"가입", "공고", "입찰", "계약", "체결", "구매", "용역", "선정", "긴급", "재공고"}
    words = [w for w in pattern.split() if len(w) >= 2 and w not in stop] + brackets
    roots = ("보험", "공제")
    for word in words.copy():
        while word.endswith(roots):
            word = word[:-2]
            if len(word) >= 2:
                words.append(word)
    words = list(dict.fromkeys(words))
    result = {"items": [], "originalName": title, "searchPattern": pattern, "keywords": words[:5]}
    if not words:
        return result
    stmt = select(BidNotice).where(BidNotice.id != bid.id, title_contains_any(words))
    if bid_date := bid.bid_ntce_date or bid.bid_clse_date:
        stmt = stmt.where(BidNotice.bid_ntce_date < bid_date)
    if any(root in title for root in roots):
        stmt = stmt.where(title_contains_any(roots))
    if brackets:
        stmt = stmt.where(title_contains_any(brackets))
    if bid.ntce_instt_nm:
        same = BidNotice.ntce_instt_nm == bid.ntce_instt_nm
        if same_institution:
            stmt = stmt.where(same)
        stmt = stmt.order_by(case((same, 0), else_=1))
    stmt = stmt.order_by(BidNotice.bid_ntce_date.desc().nulls_last(), BidNotice.id.desc()).limit(10)
    result["items"] = [bid_dict(row) for row in db.scalars(stmt)]
    return result
