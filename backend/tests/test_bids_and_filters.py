import pytest
from conftest import sign_in

from app.db.models import BidNotice, SuccessfulBid


@pytest.mark.parametrize("second_group, expected", [("전체", "전체"), ("기타", "첫 그룹")])
def test_delete_active_group_selects_user_fallback(client, second_group, expected):
    sign_in(client, "admin")
    client.post("/api/groups", json={"groupName": "전체"}).raise_for_status()
    sign_in(client, "member")
    for name in ("첫 그룹", second_group, "임시 그룹"):
        created = client.post("/api/groups", json={"groupName": name})
        created.raise_for_status()
    active_id = created.json()["id"]
    client.put(f"/api/groups/{active_id}/activate").raise_for_status()
    client.delete(f"/api/groups/{active_id}").raise_for_status()
    groups = client.get("/api/groups").json()
    assert [g["groupName"] for g in groups if g["isActive"]] == [expected]
    assert active_id not in [g["id"] for g in groups]


def test_shared_filters_and_scope(client, db):
    sign_in(client, "member")
    group = client.post("/api/groups", json={"groupName": "my group"}).json()["id"]
    client.put(f"/api/groups/{group}/activate")
    for word, kind in (("보험", "include"), ("제외", "exclude")):
        client.post("/api/keywords", json={"keyword": word, "keywordType": kind}).raise_for_status()
    for number, name in enumerate(("계약", "보험 계약", "제외 보험")):
        for model in (BidNotice, SuccessfulBid):
            db.add(model(bid_ntce_no=str(number), bid_ntce_nm=name, ntce_instt_nm="기관"))
    db.commit()
    for path in ("bids", "successful-bids"):
        assert client.get(f"/api/{path}?search=기관").json()["total"] == 1
        assert client.get(f"/api/{path}?use_keywords=false&limit=200").json()["per_page"] == 50
    sign_in(client, "admin")
    assert client.get(f"/api/groups/{group}/keywords").status_code == 404
    assert client.get("/api/keywords").json()["include"] == []


def test_links_and_similar_order(client, db):
    for no, agency, day in (("A", "agency", "05"), ("B", "other", "04"), ("C", "agency", "01")):
        db.add(
            BidNotice(
                bid_ntce_no=no,
                ntce_instt_nm=agency,
                bid_ntce_nm="보험 계약",
                bid_ntce_date="2026-01-" + day,
                bid_ntce_url=" https://example.org/?a=1^b=2 ",
            )
        )
    db.add(SuccessfulBid(bid_ntce_no="A"))
    db.commit()
    assert [
        x["bidNtceNo"]
        for x in client.get("/api/bids/A/similar?same_institution=false").json()["items"]
    ] == ["C", "B"]
    sign_in(client, "member")
    client.post("/api/favorites", json={"bid_ntce_no": "A"}).raise_for_status()
    detail = client.get("/api/bids/A").json()
    assert detail["isFavorite"]
    for item in (
        detail,
        client.get("/api/favorites").json()["favorites"][0]["bidInfo"],
        client.get("/api/successful-bids").json()["items"][0],
    ):
        assert item["bidNtceUrl"] == "https://example.org/?a=1&b=2"


def test_missing_closing_dates_in_crawl_and_status_metrics(client, db):
    from datetime import datetime

    from app.services.crawl_service import save_page
    from app.services.g2b_client import KST

    today = datetime.now(KST).date().isoformat()
    title = "가" * 671
    db.add_all(
        [
            BidNotice(bid_ntce_no="migrated", bid_clse_date=None),
            BidNotice(bid_ntce_no="old-empty", bid_clse_date=""),
        ]
    )
    db.commit()
    items = [
        {"bid_ntce_no": no, "bid_ntce_nm": title, "bid_clse_date": day, "bid_begin_date": "  "}
        for no, day in [("empty", ""), ("blank", " \t"), ("past", "2000-01-01"), ("live", today)]
    ]
    save_page(db, BidNotice, items, today)
    save_page(
        db,
        SuccessfulBid,
        [{"bid_ntce_no": "award", "bid_ntce_nm": title, "openg_date": " "}],
        today,
    )
    for no in ("blank", "empty"):
        row = client.get(f"/api/bids/{no}").json()
        assert row["bidClseDate"] is None and row["bidBeginDate"] is None
        assert row["bidNtceNm"] == title
    award = client.get("/api/successful-bids").json()["items"][0]
    assert award["opengDate"] is None and award["bidNtceNm"] == title
    for status, expected in [
        ("active", {"live"}),
        ("closing", {"live"}),
        ("closed", {"empty", "blank", "migrated", "old-empty", "past"}),
    ]:
        result = client.get("/api/bids", params={"status": status}).json()
        assert {row["bidNtceNo"] for row in result["items"]} == expected
        assert result["total"] == len(expected)
        assert result["activeBids"] == result["closingBids"] == 1
    summary = client.get("/api/bids/summary").json()
    assert summary["totalBids"] == 6 and summary["activeBids"] == summary["closingBids"] == 1
