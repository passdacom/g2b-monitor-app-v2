from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select, update

from app.api.deps import DB, CurrentUser
from app.db.models import FilterKeyword, KeywordGroup, User
from app.schemas import fields
from app.schemas.keywords import GroupInput, KeywordInput
from app.services.keyword_service import active_group, copy_keywords, group_keywords, owned_group

router = APIRouter()


@router.get("/groups")
def groups(db: DB, user: CurrentUser):
    count = (
        select(func.count(FilterKeyword.id))
        .where(FilterKeyword.group_id == KeywordGroup.id, FilterKeyword.user_id == user.id)
        .scalar_subquery()
    )
    return [
        fields(group) | {"keywordCount": size}
        for group, size in db.execute(
            select(KeywordGroup, count)
            .where(KeywordGroup.user_id == user.id)
            .order_by(KeywordGroup.id)
        )
    ]


@router.post("/groups", status_code=201)
def create_group(data: GroupInput, db: DB, user: CurrentUser):
    exists = select(KeywordGroup.id).filter_by(user_id=user.id, group_name=data.group_name)
    if db.scalar(exists):
        raise HTTPException(409, "Group already exists")
    group = KeywordGroup(user_id=user.id, group_name=data.group_name)
    db.add(group)
    db.commit()
    return fields(group)


@router.put("/groups/{group_id}/activate")
def activate(group_id: int, db: DB, user: CurrentUser):
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    group = owned_group(db, user.id, group_id)
    db.execute(update(KeywordGroup).where(KeywordGroup.user_id == user.id).values(is_active=False))
    group.is_active = True
    db.commit()
    return fields(group)


@router.delete("/groups/{group_id}")
def delete_group(group_id: int, db: DB, user: CurrentUser):
    db.execute(select(User.id).where(User.id == user.id).with_for_update())
    group = owned_group(db, user.id, group_id)
    if group.group_name == "전체":
        raise HTTPException(400, "Cannot delete default group")
    was_active = group.is_active
    db.delete(group)
    if was_active:
        db.flush()
        fallback = db.scalar(
            select(KeywordGroup)
            .where(KeywordGroup.user_id == user.id)
            .order_by((KeywordGroup.group_name == "전체").desc(), KeywordGroup.id)
            .limit(1)
        )
        if fallback is not None:
            fallback.is_active = True
    db.commit()
    return {"success": True}


def keyword_list(db, group):
    result = {"include": [], "exclude": []}
    if group:
        for kw in db.scalars(group_keywords(group).order_by(FilterKeyword.id)):
            result[kw.keyword_type].append(fields(kw))
    return result


def add(db, group, data):
    if not group:
        raise HTTPException(400, "Select an active group")
    if db.scalar(group_keywords(group).where(FilterKeyword.keyword == data.keyword)):
        raise HTTPException(409, "Keyword already exists")
    kw = FilterKeyword(user_id=group.user_id, group_id=group.id, **data.model_dump())
    db.add(kw)
    db.commit()
    return fields(kw)


@router.get("/groups/{group_id}/keywords")
def read_group_keywords(group_id: int, db: DB, user: CurrentUser):
    return keyword_list(db, owned_group(db, user.id, group_id))


@router.post("/groups/{group_id}/keywords", status_code=201)
def add_group_keyword(group_id: int, data: KeywordInput, db: DB, user: CurrentUser):
    return add(db, owned_group(db, user.id, group_id), data)


@router.post("/groups/{group_id}/copy-from/{source_id}")
def copy(group_id: int, source_id: int, db: DB, user: CurrentUser):
    n = copy_keywords(db, owned_group(db, user.id, source_id), owned_group(db, user.id, group_id))
    db.commit()
    return {"copiedCount": n}


@router.get("/keywords")
def read_keywords(db: DB, user: CurrentUser):
    return keyword_list(db, active_group(db, user.id))


@router.post("/keywords", status_code=201)
def add_keyword(data: KeywordInput, db: DB, user: CurrentUser):
    return add(db, active_group(db, user.id), data)


def owned_keyword(db, user_id, keyword_id):
    row = db.scalar(select(FilterKeyword).filter_by(id=keyword_id, user_id=user_id))
    if row is None:
        raise HTTPException(404, "Keyword not found")
    return row


@router.delete("/keywords/{keyword_id}")
def delete_keyword(keyword_id: int, db: DB, user: CurrentUser):
    db.delete(owned_keyword(db, user.id, keyword_id))
    db.commit()
    return {"success": True}


@router.put("/keywords/{keyword_id}/toggle")
def toggle_keyword(keyword_id: int, db: DB, user: CurrentUser):
    row = owned_keyword(db, user.id, keyword_id)
    row.is_active = not row.is_active
    db.commit()
    return fields(row)
