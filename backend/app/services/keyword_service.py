from fastapi import HTTPException
from sqlalchemy import select

from app.db.models import FilterKeyword, KeywordGroup


def owned_group(db, user_id, group_id):
    group = db.scalar(select(KeywordGroup).filter_by(id=group_id, user_id=user_id))
    if not group:
        raise HTTPException(404, "Group not found")
    return group


def group_keywords(group):
    return select(FilterKeyword).filter_by(group_id=group.id, user_id=group.user_id)


def active_group(db, user_id):
    return db.scalar(
        select(KeywordGroup).filter_by(user_id=user_id, is_active=True).order_by(KeywordGroup.id)
    )


def copy_keywords(db, source, target):
    existing = {kw.keyword for kw in db.scalars(group_keywords(target))}
    copied = 0
    for kw in db.scalars(group_keywords(source)):
        if kw.keyword not in existing:
            db.add(
                FilterKeyword(
                    group_id=target.id,
                    user_id=target.user_id,
                    keyword=kw.keyword,
                    keyword_type=kw.keyword_type,
                    category=kw.category,
                    is_active=kw.is_active,
                )
            )
            existing.add(kw.keyword)
            copied += 1
    return copied
