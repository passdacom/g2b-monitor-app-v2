from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, select

from app.api.deps import DB, CurrentUser
from app.db.models import BidNotice, Favorite, User
from app.db.session import insert_for
from app.schemas import fields
from app.schemas.favorites import FavoriteInput
from app.services.bid_service import bid_dict

router = APIRouter(prefix="/favorites")


@router.get("")
def favorites(db: DB, user: CurrentUser):
    stmt = (
        select(Favorite, BidNotice)
        .outerjoin(BidNotice, Favorite.bid_ntce_no == BidNotice.bid_ntce_no)
        .where(Favorite.user_id == user.id)
        .order_by(Favorite.created_at.desc(), Favorite.id.desc())
    )
    items = [
        fields(fav) | {"bidInfo": bid_dict(bid) if bid else {}} for fav, bid in db.execute(stmt)
    ]
    return {"favorites": items, "bidNtceNos": [item["bidNtceNo"] for item in items]}


@router.get("/list")
def numbers(db: DB, user: CurrentUser):
    return {"bidNtceNos": db.scalars(select(Favorite.bid_ntce_no).filter_by(user_id=user.id)).all()}


@router.post("", status_code=201)
def add(data: FavoriteInput, db: DB, user: CurrentUser):
    keys = {"user_id": user.id, "bid_ntce_no": data.bid_ntce_no}
    db.execute(insert_for(db.get_bind(), Favorite).values(**keys).on_conflict_do_nothing())
    db.commit()
    return {"favorite": fields(db.scalars(select(Favorite).filter_by(**keys)).one())}


@router.delete("/{bid_ntce_no}")
def remove(bid_ntce_no: str, db: DB, user: CurrentUser):
    result = db.execute(delete(Favorite).filter_by(user_id=user.id, bid_ntce_no=bid_ntce_no))
    if not result.rowcount:
        raise HTTPException(404, "Favorite not found")
    db.commit()
    return {"success": True}


@router.post("/toggle")
def toggle(data: FavoriteInput, db: DB, user: CurrentUser):
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    keys = {"user_id": user.id, "bid_ntce_no": data.bid_ntce_no}
    removed = db.execute(delete(Favorite).filter_by(**keys)).rowcount
    if not removed:
        db.execute(insert_for(db.get_bind(), Favorite).values(**keys).on_conflict_do_nothing())
    db.commit()
    return {"isFavorite": not removed}
