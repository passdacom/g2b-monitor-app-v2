from datetime import UTC, datetime, timedelta

import httpx
import pytest
from conftest import sign_in
from sqlalchemy import select

from app import worker
from app.core.config import get_settings
from app.db.models import (
    BidNotice,
    CrawlJob,
    FilterKeyword,
    KeywordGroup,
    SuccessfulBid,
    SystemSetting,
    User,
    UserSettings,
)
from app.services import crawl_service, telegram_service
from app.services.g2b_client import KST, G2BClient, ParticipationFetchError


def response(items, count):
    return httpx.Response(200, json={"response": {"body": {"items": items, "totalCount": count}}})


def test_streams_and_encoded_key_and_backoff():
    calls, delays = [], []

    def handle(req):
        calls.append(req)
        assert b"ServiceKey=A%2BB%3D" in req.url.query
        if len(calls) <= 3:
            return httpx.Response(429)
        return response([{"bidNtceNo": req.url.params["pageNo"]}], 2)

    with G2BClient(
        "A%2BB%3D", transport=httpx.MockTransport(handle), sleep=delays.append, page_size=1
    ) as api:
        pages = api.iter_bid_notices("202601010000", "202601012359", "5")
        assert not calls
        items, page, total_pages, total = next(pages)
        assert (items[0]["bid_ntce_no"], page, total_pages, total) == ("1", 1, 2, 2)
        assert delays == [5, 15, 30] and len(calls) == 4
        assert list(pages)[0][0][0]["bid_ntce_no"] == "2"


def test_results_stream_one_day_at_a_time():
    windows = []

    def handle(req):
        assert req.url.path.endswith("ScsbidInfoService/getOpengResultListInfoServc")
        params = req.url.params
        windows.append((params["inqryBgnDt"], params["inqryEndDt"]))
        return response(
            [
                {
                    "bidNtceNo": "A",
                    "opengDt": "2026-01-02 09:30:00",
                    "opengCorpInfo": "회사^123^대표^10000000000^95.12",
                }
            ],
            1,
        )

    with G2BClient(transport=httpx.MockTransport(handle)) as api:
        pages = api.iter_successful_bids("202601011430", "202601020931")
        item = next(pages)[0][0]
        assert item["openg_tm"] == "09:30" and item["sucsfbid_amt"] == 10000000000
        assert len(windows) == 1
        list(pages)
        assert windows == [("202601011430", "202601012359"), ("202601020000", "202601020931")]


@pytest.mark.parametrize(
    "pages",
    [
        [([{}], "2")],
        [([], 1)],
        [([{}], 2), ([{}], 3)],
        [([{}, {}], 3), ([], 3)],
        [([{}, {}], 1)],
        [([{}], 2)],
    ],
)
def test_bad_participation_pages_do_not_enter_cache(pages):
    it = iter(pages)

    def handle(req):
        if req.url.path.endswith("getOpengResultListInfoOpengCompt"):
            return response([], 0)
        return response(*next(it))

    with G2BClient(participation_page_size=2, transport=httpx.MockTransport(handle)) as api:
        with pytest.raises(ParticipationFetchError):
            api.fetch_participation_new_api_only("A", "2026-01-01", "5", "09:00")
        assert not api._cache


def test_past_fallback_and_slim_cache():
    calls = []

    def handle(req):
        if req.url.path.endswith("getOpengResultListInfoOpengCompt"):
            return response([], 0)
        params = req.url.params
        calls.append(params)
        if params["opengBgnDt"] == params["opengEndDt"]:
            return response([], 0)
        return response(
            [
                {
                    "bidNtceNo": "A",
                    "bidNtceOrd": "000",
                    "bidprcCorpBizrno": "123",
                    "opengRank": "2",
                    "largeUnused": "X" * 1000,
                }
            ],
            1,
        )

    with G2BClient(transport=httpx.MockTransport(handle)) as api:
        items = api.fetch_participation_new_api_only("A", "2026-01-01", "5", "09:00", "000")
        assert items[0]["rank"] == 2
        assert len(calls) == 2
        assert not any("largeUnused" in row for rows in api._cache.values() for row in rows)
        assert api.fetch_participation_new_api_only("A", "2026-01-01", "5", "09:00", "000") == items
        assert len(calls) == 2
        for n in range(9):
            api.fetch_participation_new_api_only("A", f"2026-01-{n + 2:02}", "5", "09:00", "000")
        assert len(api._cache) == 8
        api.clear_participation_cache()
        assert not api._cache


def test_today_guard_and_settled_day_page_limit():
    params = []

    def handle(req):
        if req.url.path.endswith("getOpengResultListInfoOpengCompt"):
            return response([], 0)
        p = req.url.params
        params.append(p)
        return response([], 0) if p["opengBgnDt"] == p["opengEndDt"] else response([{}], 21000)

    with G2BClient(transport=httpx.MockTransport(handle)) as api:
        today = datetime.now(KST).date().isoformat()
        assert api.fetch_participation_new_api_only("A", today, "5", "13:15") == []
        assert api.fetch_participation_new_api_only("A", today, "5") == []
        assert len(params) == 1 and params[0]["opengBgnDt"] == params[0]["opengEndDt"]
        assert api.fetch_participation_new_api_only("A", "2025-01-01", "5", "13:15") == []
        assert len(params) == 3 and params[-1]["pageNo"] == "1"


def test_minute_window_page_limit():
    params = []

    def handle(req):
        if req.url.path.endswith("getOpengResultListInfoOpengCompt"):
            return response([], 0)
        params.append(req.url.params)
        return response([{"bidNtceNo": "A"}], 21000)

    with G2BClient(transport=httpx.MockTransport(handle)) as api:
        assert api.fetch_participation_new_api_only("A", "2025-01-01", "5", "13:15") == []
        assert len(params) == 2
        assert all(p["pageNo"] == "1" for p in params)


def test_direct_participation_api_primary():
    paths = []

    def handle(req):
        paths.append(req.url.path)
        assert req.url.params["bidNtceNo"] == "R26BK01850692"
        assert req.url.params["bidNtceOrd"] == "000"
        return response(
            [
                {
                    "bidNtceNo": "R26BK01850692",
                    "bidNtceOrd": "000",
                    "rbidNo": "000",
                    "opengRank": "1",
                    "prcbdrBizno": "old",
                    "prcbdrNm": "옛업체",
                    "prcbdrCeoNm": "홍길동",
                    "bidprcAmt": "100",
                    "bidprcrt": "70.0",
                    "rmrk": "정상",
                },
                {
                    "bidNtceNo": "R26BK01850692",
                    "bidNtceOrd": "000",
                    "rbidNo": "001",
                    "opengRank": "2",
                    "prcbdrBizno": "222",
                    "prcbdrNm": "이순위",
                    "prcbdrCeoNm": "이몽룡",
                    "bidprcAmt": "200",
                    "bidprcrt": "75.5",
                    "rmrk": "정상",
                },
                {
                    "bidNtceNo": "R26BK01850692",
                    "bidNtceOrd": "000",
                    "rbidNo": "001",
                    "opengRank": "1",
                    "prcbdrBizno": "111",
                    "prcbdrNm": "일순위",
                    "prcbdrCeoNm": "성춘향",
                    "bidprcAmt": "150",
                    "bidprcrt": "72.6",
                    "rmrk": "정상",
                },
            ],
            3,
        )

    with G2BClient(transport=httpx.MockTransport(handle)) as api:
        items = api.fetch_participation_new_api_only(
            "R26BK01850692", "2026-12-03", "5", "11:00", "000"
        )
        assert len(paths) == 1
        assert paths[0].endswith("getOpengResultListInfoOpengCompt")
        assert [row["cmpny_nm"] for row in items] == ["일순위", "이순위"]
        assert items[0]["bsns_no"] == "111"
        assert items[0]["bid_rate"] == 72.6
        assert items[0]["note"] == "정상"


def test_direct_participation_fallback_on_error():
    paths = []

    def handle(req):
        paths.append(req.url.path)
        if req.url.path.endswith("getOpengResultListInfoOpengCompt"):
            return httpx.Response(500)
        return response(
            [
                {
                    "bidNtceNo": "A",
                    "bidNtceOrd": "000",
                    "bidprcCorpBizrno": "123",
                    "bidprcCorpNm": "폴백사",
                    "opengRank": "1",
                }
            ],
            1,
        )

    with G2BClient(sleep=lambda _: None, transport=httpx.MockTransport(handle)) as api:
        items = api.fetch_participation_new_api_only("A", "2026-01-01", "5", "09:00", "000")
        assert any(p.endswith("getOpengResultListInfoOpengCompt") for p in paths)
        assert any(p.endswith("getDataSetOpnStdScsbidInfo") for p in paths)
        assert items[0]["cmpny_nm"] == "폴백사"


def test_crawl_inserts_only_new_live_notices(db, monkeypatch):
    today = datetime.now(KST).date()
    future = (today + timedelta(days=1)).isoformat()
    db.add_all([BidNotice(bid_ntce_no="known"), SystemSetting(key="max_future_days", value="2")])
    db.commit()
    sent, reads = [], []
    original = crawl_service.max_future_days

    def read(db):
        reads.append(1)
        return original(db)

    monkeypatch.setattr(crawl_service, "max_future_days", read)
    monkeypatch.setattr(
        telegram_service, "send_notifications_to_users", lambda db, rows: sent.extend(rows)
    )

    class API:
        participants = 2

        def iter_bid_notices(self, *args):
            yield (
                [
                    {"bid_ntce_no": n, "bid_clse_date": d}
                    for n, d in [
                        ("known", future),
                        ("new", future),
                        ("new", future),
                        ("expired", "2020-01-01"),
                        ("far", (today + timedelta(days=3)).isoformat()),
                    ]
                ],
                1,
                1,
                5,
            )

        def iter_successful_bids(self, *args):
            yield [{"bid_ntce_no": "result", "prtcpt_cnum": self.participants}], 1, 1, 1

    api = API()
    crawl_service.run_crawl(db, api, {})
    api.participants = 3
    crawl_service.run_crawl(db, api, {})
    assert len(reads) == 2 and [row["bid_ntce_no"] for row in sent] == ["new"]
    assert set(db.scalars(select(BidNotice.bid_ntce_no))) == {"known", "new", "expired"}
    assert db.scalar(select(SuccessfulBid.prtcpt_cnum)) == 3


def test_telegram_escapes_and_dry_run(db, monkeypatch):
    row = {
        "bid_ntce_nm": "<b>&",
        "ntce_instt_nm": "기관 <x>",
        "bid_ntce_url": " https://example.com/?a=1^b=2 ",
    }
    message = telegram_service.format_bid_notification(row)
    assert "&lt;b&gt;&amp;" in message and "기관 &lt;x&gt;" in message and "1&amp;b=2" in message
    monkeypatch.setattr(get_settings(), "TELEGRAM_BOT_TOKEN", "test")
    monkeypatch.setattr(
        httpx, "Client", lambda *a, **kw: pytest.fail("Dry-run opened an HTTP client")
    )
    telegram_service.send_notifications_to_users(db, [row])


def test_telegram_skips_empty_include_group_and_logs_status(db, monkeypatch, caplog):
    import json
    import logging

    admin = db.scalar(select(User).filter_by(username="admin"))
    member = db.scalar(select(User).filter_by(username="member"))
    empty_group = KeywordGroup(user_id=member.id, group_name="empty", is_active=True)
    active_group = KeywordGroup(user_id=admin.id, group_name="active", is_active=True)
    db.add_all([empty_group, active_group])
    db.flush()
    db.add_all(
        [
            FilterKeyword(
                user_id=admin.id, group_id=active_group.id, keyword="보험", keyword_type="include"
            ),
            UserSettings(
                user_id=member.id,
                telegram_enabled=True,
                telegram_chat_id="111",
                telegram_group_id=empty_group.id,
            ),
            UserSettings(
                user_id=admin.id,
                telegram_enabled=True,
                telegram_chat_id="222",
                telegram_group_id=active_group.id,
            ),
        ]
    )
    db.commit()

    posted = []

    def handle(req):
        chat_id = json.loads(req.content)["chat_id"]
        posted.append(chat_id)
        return httpx.Response(403, request=req)

    real_client = httpx.Client
    monkeypatch.setattr(get_settings(), "TELEGRAM_DRY_RUN", False)
    monkeypatch.setattr(get_settings(), "TELEGRAM_BOT_TOKEN", "test")
    monkeypatch.setattr(
        httpx,
        "Client",
        lambda *a, **kw: real_client(transport=httpx.MockTransport(handle)),
    )
    with caplog.at_level(logging.WARNING, logger="g2b.crawl"):
        telegram_service.send_notifications_to_users(
            db, [{"bid_ntce_nm": "화재보험 공고", "ntce_instt_nm": "조달청"}]
        )
    assert posted == ["222"]
    assert "HTTPStatusError status=403" in caplog.text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (None, []),
        ("", []),
        (" , \n\t, ", []),
        ("111, 222, 111, -100333", ["111", "222", "-100333"]),
        (" 111\n222\t-100333 111,,222\r\n ", ["111", "222", "-100333"]),
    ],
)
def test_telegram_parse_chat_ids_preserves_unique_order(raw, expected):
    assert telegram_service.parse_chat_ids(raw) == expected


def test_telegram_detailed_notification_escapes_and_formats_won():
    from html import unescape
    from html.parser import HTMLParser

    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.hrefs = []

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                self.hrefs.append(dict(attrs)["href"])

    deadline = (datetime.now(KST).date() + timedelta(days=3)).isoformat()
    bid = {
        "bid_ntce_no": "TEST<&001",
        "bid_ntce_ord": "000",
        "bsns_div_nm": "용역",
        "bid_ntce_nm": "보험 <특약> & 보장",
        "dmnd_instt_nm": "수요 <기관> & 본부",
        "ntce_instt_nm": "공고 <기관> & 지사",
        "asign_bdgt_amt": 1234567890,
        "presmpt_prce": 1681250000,
        "cntrct_cncls_mthd_nm": "제한 <경쟁> & 협상",
        "bidwinr_dcsn_mthd_nm": "적격 <심사>",
        "bid_clse_date": deadline,
        "bid_clse_tm": "18:00",
        "openg_date": deadline,
        "openg_tm": "19:00",
        "bid_ntce_url": " https://example.com/notice?a=1^b=2 ",
    }
    message = telegram_service.format_bid_notification(
        bid, matched_keywords=["보험", "<특약>&"], index=1
    )
    assert message.startswith("1. <b>[용역] 보험 &lt;특약&gt; &amp; 보장</b>")
    for escaped in (
        "TEST&lt;&amp;001",
        "수요 &lt;기관&gt; &amp; 본부",
        "(공고: 공고 &lt;기관&gt; &amp; 지사)",
        "제한 &lt;경쟁&gt; &amp; 협상",
        "적격 &lt;심사&gt;",
        "&lt;특약&gt;&amp;",
    ):
        assert escaped in message
    plain = unescape(message)
    assert "1,234,567,890원" in plain
    assert "• 추정가격: 1,681,250,000원 (배정예산: 1,234,567,890원)" in plain
    assert ">입찰 공고 보기</a>" in message and ">G2B 모니터에서 보기</a>" in message
    assert "억원" not in plain and "만원" not in plain
    assert f"{deadline} 18:00" in plain and "D-3" in plain
    assert f"{deadline} 19:00" in plain
    assert "마감" in plain and "개찰" in plain and "매칭" in plain
    links = Links()
    links.feed(message)
    assert len(links.hrefs) == 2
    assert "https://example.com/notice?a=1&b=2" in links.hrefs
    assert "https://g2b.ttacom.net/?bid=TEST%3C%26001" in links.hrefs
    custom = telegram_service.format_bid_notification(
        bid, app_url="https://app.example.test/?a=1&b=2"
    )
    assert "https://app.example.test/" in custom
    assert "a=1&amp;b=2&amp;bid=TEST%3C%26001" in custom
    assert "<특약>" not in message and "<기관>" not in message


@pytest.mark.parametrize("notice", [None, "수요처"])
def test_telegram_single_agency_and_invalid_url(notice):
    message = telegram_service.format_bid_notification(
        {"dmnd_instt_nm": "수요처", "ntce_instt_nm": notice, "bid_ntce_url": "https:///"}
    )
    assert "• 기관: 수요처\n" in message and "(공고:" not in message
    assert "입찰 공고 보기" not in message and 'href="https://g2b.ttacom.net"' in message
    assert "?bid=" not in message


def test_telegram_multichat_chunks_reused_after_forbidden(db, monkeypatch, caplog):
    import json
    import logging
    import re

    admin = db.scalar(select(User).filter_by(username="admin"))
    group = KeywordGroup(user_id=admin.id, group_name="보험 <회귀> & 그룹", is_active=True)
    db.add(group)
    db.flush()
    db.add_all(
        [
            FilterKeyword(
                user_id=admin.id, group_id=group.id, keyword="보험", keyword_type="include"
            ),
            UserSettings(
                user_id=admin.id,
                telegram_enabled=True,
                telegram_chat_id="111, 222, 111, -100333",
                telegram_group_id=group.id,
            ),
        ]
    )
    db.commit()
    posted = []

    def handle(request):
        assert request.url.host == "api.telegram.org"
        assert request.url.path == "/bottest-only-token/sendMessage"
        payload = json.loads(request.content)
        posted.append(payload)
        status = 403 if payload["chat_id"] == "111" else 200
        return httpx.Response(status, json={"ok": status == 200}, request=request)

    real_client = httpx.Client
    monkeypatch.setattr(get_settings(), "TELEGRAM_DRY_RUN", False)
    monkeypatch.setattr(get_settings(), "TELEGRAM_BOT_TOKEN", "test-only-token")
    monkeypatch.setattr(
        httpx, "Client", lambda *a, **kw: real_client(transport=httpx.MockTransport(handle))
    )
    bids = [
        {
            "bid_ntce_no": f"TEST-{number:03}",
            "bid_ntce_nm": f"보험 회귀-{number:03} " + "상세내용 " * 35,
            "bsns_div_nm": "용역",
            "ntce_instt_nm": "테스트 기관",
            "bid_ntce_url": f"https://example.com/notices/{number}",
        }
        for number in range(24)
    ]
    with caplog.at_level(logging.WARNING, logger="g2b.crawl"):
        telegram_service.send_notifications_to_users(db, bids)

    assert {payload["chat_id"] for payload in posted} == {"111", "222", "-100333"}
    messages = {
        chat_id: [p["text"] for p in posted if p["chat_id"] == chat_id]
        for chat_id in ("111", "222", "-100333")
    }
    assert len(messages["222"]) > 1
    assert messages["111"] == messages["222"] == messages["-100333"]
    chunks = messages["222"]
    for number, text in enumerate(chunks, start=1):
        assert len(text) <= 4000
        assert f"({number}/{len(chunks)})" in text
        assert "보험 &lt;회귀&gt; &amp; 그룹" in text
    combined = "\n".join(chunks)
    assert re.findall(r"회귀-\d{3}", combined) == [f"회귀-{n:03}" for n in range(24)]
    for payload in posted:
        assert payload["parse_mode"] == "HTML"
        assert payload["disable_web_page_preview"] is True
    assert "HTTPStatusError status=403" in caplog.text
    assert "test-only-token" not in caplog.text
    assert "api.telegram.org/bot" not in caplog.text


def test_telegram_settings_accept_many_chat_ids_and_reject_501_chars(client, db):
    assert db.get_bind().dialect.name == "sqlite"
    assert sign_in(client, "admin").status_code == 200
    chat_ids = ", ".join(f"-10090000000{number:02}" for number in range(10))
    assert len(chat_ids) > 100
    saved = client.put("/api/auth/settings", json={"telegramChatId": chat_ids})
    assert saved.status_code == 200
    assert saved.json()["telegramChatId"] == chat_ids
    fetched = client.get("/api/auth/settings")
    assert fetched.status_code == 200
    assert fetched.json()["telegramChatId"] == chat_ids
    db.expire_all()
    admin = db.scalar(select(User).filter_by(username="admin"))
    assert db.scalar(select(UserSettings).filter_by(user_id=admin.id)).telegram_chat_id == chat_ids
    rejected = client.put("/api/auth/settings", json={"telegramChatId": "9" * 501})
    assert rejected.status_code == 422
    assert client.get("/api/auth/settings").json()["telegramChatId"] == chat_ids


def test_worker_and_compatibility(client, db, monkeypatch):
    sign_in(client, "admin")
    started = client.post(
        "/api/admin/batch/start", json={"start_date": "2026-01-01", "end_date": "2026-01-01"}
    ).json()
    assert client.get("/api/admin/batch/status").json()["is_running"]
    assert client.post("/api/admin/batch/stop").json()["cancelRequested"]
    assert db.get(CrawlJob, started["id"]).status == "stopped"
    worker.heartbeat()
    assert client.get("/api/admin/stats").json()["workerHeartbeat"]
    job = client.post(
        "/api/admin/jobs/crawl", json={"job_type": "historical", "params": {"targets": ["bids"]}}
    ).json()

    def pages(*args):
        yield [], 1, 2, 0
        client.post(f"/api/admin/jobs/{job['id']}/stop").raise_for_status()
        yield [], 2, 2, 0
        pytest.fail("Worker fetched a page after cancellation")

    monkeypatch.setattr(G2BClient, "iter_bid_notices", pages)
    assert worker.run_one()
    db.expire_all()
    row = db.get(CrawlJob, job["id"])
    assert row.status == "stopped" and row.finished_at and row.progress_json["page"] == 1
    assert not worker.run_one()


def test_worker_restart_reaps_only_running_jobs_before_polling(db, monkeypatch):
    running = CrawlJob(job_type="historical", status="running", progress_json={"page": 5})
    queued = CrawlJob(job_type="batch")
    completed = CrawlJob(job_type="manual", status="completed")
    db.add_all([running, queued, completed])
    db.commit()

    def check_first_poll():
        db.expire_all()
        assert running.status == "failed"
        assert running.error_message == "Interrupted by worker restart"
        assert running.finished_at and running.progress_json == {"page": 5}
        assert queued.status == "queued" and queued.finished_at is None
        assert completed.status == "completed" and completed.error_message is None
        raise KeyboardInterrupt

    monkeypatch.setattr(worker.signal, "signal", lambda *args: None)
    monkeypatch.setattr(worker, "run_one", check_first_poll)
    with pytest.raises(KeyboardInterrupt):
        worker.main()


@pytest.mark.parametrize("heartbeat", [None, "", "bad timestamp", "2000-01-01T00:00:00Z"])
def test_stop_batch_unblocks_when_worker_is_unavailable(client, db, heartbeat):
    sign_in(client, "admin")
    db.add(CrawlJob(job_type="batch", status="running"))
    if heartbeat is not None:
        db.add(SystemSetting(key="worker_heartbeat", value=heartbeat))
    db.commit()
    assert client.post("/api/admin/batch/start").status_code == 409
    stopped = client.post("/api/admin/batch/stop").json()
    assert stopped["status"] == "stopped" and stopped["cancelRequested"] and stopped["finishedAt"]
    assert client.post("/api/admin/batch/start").status_code == 202


@pytest.mark.parametrize(("seconds_ago", "status"), [(60, "running"), (61, "stopped")])
def test_batch_stop_heartbeat_boundary(client, db, monkeypatch, seconds_ago, status):
    from app.api.routes import admin

    now = datetime(2026, 12, 3, 1, 30)
    monkeypatch.setattr(admin, "utcnow", lambda: now)
    heartbeat = (now.replace(tzinfo=UTC) - timedelta(seconds=seconds_ago)).astimezone(KST)
    db.add_all(
        [
            CrawlJob(job_type="batch", status="running"),
            SystemSetting(key="worker_heartbeat", value=heartbeat.isoformat()),
        ]
    )
    db.commit()
    sign_in(client, "admin")
    result = client.post("/api/admin/batch/stop").json()
    assert result["status"] == status and result["cancelRequested"]
    assert (result["finishedAt"] is None) == (status == "running")


def test_telegram_delivery_summary_logging(db, monkeypatch, caplog):
    import json
    import logging

    admin = db.scalar(select(User).filter_by(username="admin"))
    group = KeywordGroup(user_id=admin.id, group_name="알림테스트", is_active=True)
    db.add(group)
    db.flush()
    db.add_all(
        [
            FilterKeyword(
                user_id=admin.id, group_id=group.id, keyword="보험", keyword_type="include"
            ),
            UserSettings(
                user_id=admin.id,
                telegram_enabled=True,
                telegram_chat_id="111, 222, -100333",
                telegram_group_id=group.id,
            ),
        ]
    )
    db.commit()

    fail_all = False

    def handle(request):
        payload = json.loads(request.content)
        status = 403 if (fail_all or payload["chat_id"] == "111") else 200
        return httpx.Response(status, json={"ok": status == 200}, request=request)

    real_client = httpx.Client
    monkeypatch.setattr(get_settings(), "TELEGRAM_DRY_RUN", False)
    monkeypatch.setattr(get_settings(), "TELEGRAM_BOT_TOKEN", "secret-bot-token")
    monkeypatch.setattr(
        httpx, "Client", lambda *a, **kw: real_client(transport=httpx.MockTransport(handle))
    )

    matching_bid = [{"bid_ntce_no": "B1", "bid_ntce_nm": "화재보험 공고"}]
    with caplog.at_level(logging.INFO, logger="g2b.crawl"):
        telegram_service.send_notifications_to_users(db, matching_bid)
        assert (
            f"Telegram delivered to user {admin.id} (group=알림테스트, bids=1, chats=2/3, chunks=2)"
            in caplog.text
        )
        assert "HTTPStatusError status=403" in caplog.text
        assert "secret-bot-token" not in caplog.text
        for chat_id in ("111", "222", "-100333"):
            assert chat_id not in caplog.text

        caplog.clear()
        telegram_service.send_notifications_to_users(
            db, [{"bid_ntce_no": "B2", "bid_ntce_nm": "청소 용역 공고"}]
        )
        assert "Telegram delivered" not in caplog.text

        fail_all = True
        caplog.clear()
        telegram_service.send_notifications_to_users(db, matching_bid)
        assert "Telegram delivered" not in caplog.text
        assert "HTTPStatusError status=403" in caplog.text


def test_worker_prune_old_jobs_preserves_recent_active_and_pointers(db, caplog):
    import logging

    from app.db.base import utcnow

    now = utcnow()
    old = now - timedelta(days=45)
    older = now - timedelta(days=60)
    fresh = now - timedelta(days=5)

    old_retry = CrawlJob(job_type="retry", status="completed", created_at=older, finished_at=older)
    old_failed = CrawlJob(job_type="manual", status="failed", created_at=older, finished_at=older)
    old_stopped = CrawlJob(
        job_type="historical", status="stopped", created_at=older, finished_at=older
    )
    old_scheduled_early = CrawlJob(
        job_type="scheduled", status="completed", created_at=older, finished_at=older
    )
    old_scheduled_latest = CrawlJob(
        job_type="scheduled", status="completed", created_at=old, finished_at=old
    )
    old_batch_latest = CrawlJob(
        job_type="batch", status="completed", created_at=older, finished_at=older
    )
    old_running = CrawlJob(job_type="manual", status="running", created_at=older)
    old_queued = CrawlJob(job_type="retry", status="queued", created_at=older)
    recent_1 = CrawlJob(job_type="retry", status="completed", created_at=fresh, finished_at=fresh)
    recent_2 = CrawlJob(job_type="retry", status="completed", created_at=now, finished_at=now)
    db.add_all(
        [
            old_retry,
            old_failed,
            old_stopped,
            old_scheduled_early,
            old_scheduled_latest,
            old_batch_latest,
            old_running,
            old_queued,
            recent_1,
            recent_2,
        ]
    )
    db.commit()

    with caplog.at_level(logging.INFO, logger="g2b.worker"):
        deleted = worker.prune_old_jobs(retention_days=30, keep_recent=2)

    assert deleted == 4
    assert "Pruned 4 old crawl jobs (retention_days=30)" in caplog.text
    remaining = set(db.scalars(select(CrawlJob.id)))
    assert remaining == {
        old_scheduled_latest.id,
        old_batch_latest.id,
        old_running.id,
        old_queued.id,
        recent_1.id,
        recent_2.id,
    }
