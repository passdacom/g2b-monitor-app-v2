from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select

from app.api.deps import DB, OptionalUser, require_admin
from app.db.models import BidNotice, BidParticipation, Favorite, SuccessfulBid
from app.schemas import fields
from app.schemas.bids import BidQuery
from app.services import bid_service
from app.services.g2b_client import G2BClient, ParticipationFetchError
from app.services.retry_service import fetch_for_bid, replace_participations

router = APIRouter()
Options = Annotated[BidQuery, Query()]


def notice_or_404(db, no):
    bid = db.scalar(select(BidNotice).filter_by(bid_ntce_no=no))
    if bid is None:
        raise HTTPException(404, "Notice not found")
    return bid


@router.get("/bids")
def bids(db: DB, opts: Options, user: OptionalUser):
    return bid_service.list_bids(db, opts, user)


@router.get("/bids/summary")
def summary(db: DB):
    return bid_service.summary(db)


@router.get("/bids/{bid_ntce_no}")
def detail(bid_ntce_no: str, db: DB, user: OptionalUser):
    bid = notice_or_404(db, bid_ntce_no)
    favorite = user and db.scalar(
        select(Favorite.id).filter_by(user_id=user.id, bid_ntce_no=bid_ntce_no)
    )
    return bid_service.bid_dict(bid) | {"isFavorite": bool(favorite)}


@router.get("/bids/{bid_ntce_no}/similar")
def similar(bid_ntce_no: str, db: DB, same_institution: bool = False):
    return bid_service.similar_bids(db, notice_or_404(db, bid_ntce_no), same_institution)


@router.get("/successful-bids")
def successful(db: DB, opts: Options, user: OptionalUser):
    return bid_service.list_successful_bids(db, opts, user)


@router.get("/bids/{bid_ntce_no}/participations")
def participations(bid_ntce_no: str, db: DB, response: Response):
    rows = db.scalars(
        select(BidParticipation)
        .filter_by(bid_ntce_no=bid_ntce_no)
        .order_by(BidParticipation.rank.asc().nulls_last(), BidParticipation.id)
    ).all()
    expected = db.scalar(select(SuccessfulBid.prtcpt_cnum).filter_by(bid_ntce_no=bid_ntce_no))
    response.headers["X-Participation-Actual"] = str(len(rows))
    response.headers["X-Participation-Expected"] = "" if expected is None else str(expected)
    response.headers["X-Participation-Incomplete"] = str(
        expected is not None and len(rows) < expected
    ).lower()
    return [fields(row) for row in rows]


@router.post("/bids/{bid_ntce_no}/participations/fetch", dependencies=[Depends(require_admin)])
def fetch_participations(bid_ntce_no: str, db: DB):
    bid = db.scalar(select(SuccessfulBid).filter_by(bid_ntce_no=bid_ntce_no))
    if bid is None:
        raise HTTPException(404, "Successful bid not found")
    try:
        with G2BClient() as api:
            items = fetch_for_bid(db, api, bid)
    except ParticipationFetchError as exc:
        raise HTTPException(502, str(exc)) from exc
    if not items:
        raise HTTPException(404, "No participation data")
    count = replace_participations(db, bid_ntce_no, items)
    if not count:
        raise HTTPException(409, "Incomplete participation data")
    db.commit()
    return {"success": True, "count": count}
