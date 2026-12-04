from datetime import datetime, timedelta
from unittest.mock import Mock

from sqlalchemy import select

from app.db.models import BidParticipation, SuccessfulBid
from app.services.g2b_client import KST
from app.services.retry_service import replace_participations, run_retry_batch


def test_partial_preserves_and_retry_is_bounded(db, client):
    db.add(SuccessfulBid(bid_ntce_no="A", openg_date="2026-01-01", prtcpt_cnum=3))
    db.flush()
    db.add(BidParticipation(bid_ntce_no="A", cmpny_nm="existing"))
    db.commit()

    class Partial:
        cleared = False

        def fetch_participation_new_api_only(self, *args, **kwargs):
            return [{"cmpny_nm": "partial"}]

        def clear_participation_cache(self):
            self.cleared = True

    api = Partial()
    assert not replace_participations(db, "A", [])
    assert run_retry_batch(db, api, lookback_days=None) == 1
    assert run_retry_batch(db, api, lookback_days=None) == 0
    assert api.cleared
    assert db.scalar(select(SuccessfulBid.participation_retry_count)) == 1
    assert db.scalar(select(BidParticipation.cmpny_nm)) == "existing"
    result = client.get("/api/bids/A/participations")
    assert result.headers["x-participation-incomplete"] == "true"
    assert replace_participations(db, "A", [{"rank": n} for n in (None, 2, 1)]) == 3
    db.commit()
    result = client.get("/api/bids/A/participations")
    assert [p["rank"] for p in result.json()] == [1, 2, None]
    assert result.headers["x-participation-incomplete"] == "false"


def test_manual_fetch_preserves_on_every_failure(client, db, monkeypatch):
    from conftest import sign_in
    from sqlalchemy import func

    from app.services.g2b_client import G2BClient, ParticipationFetchError

    sign_in(client, "admin")
    db.add(SuccessfulBid(bid_ntce_no="notice", prtcpt_cnum=2, openg_date="2025-01-02"))
    db.flush()
    db.add(BidParticipation(bid_ntce_no="notice", cmpny_nm="old"))
    db.commit()
    url = "/api/bids/notice/participations/fetch"
    for status, items in [(404, []), (409, [{"rank": 1}]), (502, None)]:

        def fetch(*args, **kwargs):
            if items is None:
                raise ParticipationFetchError("Unstable count")
            return items

        monkeypatch.setattr(G2BClient, "fetch_participation_new_api_only", fetch)
        assert client.post(url).status_code == status
        assert db.scalar(select(BidParticipation.cmpny_nm)) == "old"
    monkeypatch.setattr(
        G2BClient, "fetch_participation_new_api_only", lambda *a, **k: [{"rank": 2}, {"rank": 1}]
    )
    assert client.post(url).json()["count"] == 2
    assert db.scalar(select(func.count(BidParticipation.id))) == 2


def test_insert_error_rolls_back_deletion(db):
    import pytest
    from sqlalchemy.exc import IntegrityError

    db.add(SuccessfulBid(bid_ntce_no="A", prtcpt_cnum=2))
    db.flush()
    db.add(BidParticipation(id=1, bid_ntce_no="A", cmpny_nm="original"))
    db.commit()
    with pytest.raises(IntegrityError):
        replace_participations(db, "A", [{"id": 10}, {"id": 10}])
    assert db.scalars(select(BidParticipation.cmpny_nm)).all() == ["original"]


def test_retry_order_skips_and_limit(db):
    from app.db.base import utcnow

    records = [
        SuccessfulBid(bid_ntce_no="failed", fail_reason="유찰"),
        SuccessfulBid(bid_ntce_no="capped", participation_retry_count=5),
        SuccessfulBid(bid_ntce_no="fresh", participation_last_tried_at=utcnow()),
        SuccessfulBid(bid_ntce_no="none-expected", prtcpt_cnum=0),
    ]
    records.extend(
        SuccessfulBid(bid_ntce_no=f"B{i:02}", openg_date=f"2025-01-{i:02}") for i in range(1, 32)
    )
    db.add_all(records)
    db.commit()
    calls = []

    class Client:
        def fetch_participation_new_api_only(self, no, *args, **kwargs):
            calls.append(no)
            return [{"cmpny_nm": "ok"}]

        def clear_participation_cache(self):
            pass

    assert run_retry_batch(db, Client(), 100, lookback_days=None) == 30
    assert calls == [f"B{i:02}" for i in range(31, 1, -1)]


def test_retry_respects_lookback_days(db):
    today = datetime.now(KST).date()
    for name, days in [("recent", 1), ("boundary", 30), ("old", 31)]:
        openg_date = (today - timedelta(days=days)).isoformat()
        db.add(SuccessfulBid(bid_ntce_no=name, openg_date=openg_date))
    db.commit()
    api = Mock()
    api.fetch_participation_new_api_only.return_value = [{"cmpny_nm": "ok"}]

    assert run_retry_batch(db, api) == 2
    assert [call.args[0] for call in api.fetch_participation_new_api_only.call_args_list] == [
        "recent",
        "boundary",
    ]
    assert set(db.scalars(select(BidParticipation.bid_ntce_no))) == {"recent", "boundary"}
    old_retries = select(SuccessfulBid.participation_retry_count).filter_by(bid_ntce_no="old")
    assert db.scalar(old_retries) == 0


def test_replace_participations_infers_winner(db):
    db.add(
        SuccessfulBid(
            bid_ntce_no="W1",
            prtcpt_cnum=2,
            sucsfbid_cmpny_nm="삼성화재해상보험 주식회사",
            sucsfbid_amt=1220585500,
        )
    )
    db.flush()
    items = [
        {"cmpny_nm": "삼성화재해상보험 주식회사", "bid_amt": 1220585500, "rank": 1, "sucsf_yn": None},
        {"cmpny_nm": "메리츠화재해상보험주식회사", "bid_amt": 1227226448, "rank": 2, "sucsf_yn": None},
    ]
    assert replace_participations(db, "W1", items) == 2
    db.commit()
    rows = db.scalars(
        select(BidParticipation)
        .where(BidParticipation.bid_ntce_no == "W1")
        .order_by(BidParticipation.rank)
    ).all()
    assert [(r.cmpny_nm, r.sucsf_yn) for r in rows] == [
        ("삼성화재해상보험 주식회사", "Y"),
        ("메리츠화재해상보험주식회사", None),
    ]
