import re
import time
from collections import OrderedDict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from math import ceil
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import httpx
from pydantic.alias_generators import to_camel

from app.core.config import get_settings
from app.db.models import BidNotice

KST = ZoneInfo("Asia/Seoul")
STANDARD = "https://apis.data.go.kr/1230000/ao/PubDataOpnStdService"
NOTICES = f"{STANDARD}/getDataSetOpnStdBidPblancInfo"
PARTICIPATIONS = f"{STANDARD}/getDataSetOpnStdScsbidInfo"
DIRECT_PARTICIPATIONS = (
    "https://apis.data.go.kr/1230000/as/ScsbidInfoService/getOpengResultListInfoOpengCompt"
)
RESULTS = "https://apis.data.go.kr/1230000/as/ScsbidInfoService/getOpengResultListInfoServc"
DIVISIONS = {"용역": "5", "물품": "1", "공사": "3", "외자": "2"}
MAX_PARTICIPATION_PAGES = 20


class G2BError(RuntimeError):
    pass


class ParticipationFetchError(G2BError):
    pass


def sanitize_g2b_url(url: str | None) -> str | None:
    return url.strip().replace("^", "&") if url is not None else None


def number(value, numeric_type=int):
    if value is None or value == "":
        return None
    try:
        return numeric_type(Decimal(str(value).replace(",", "")))
    except (InvalidOperation, ValueError, OverflowError):
        return None


_notice_fields = {
    col.key: to_camel(col.key)
    for col in BidNotice.__table__.columns
    if col.key not in {"id", "created_at", "updated_at"}
}


def normalize_notice(item):
    row = {key: item.get(alias) for key, alias in _notice_fields.items()}
    row["ntce_instt_ofcl_email"] = (
        item.get("ntceInsttOfclEmailAdrs") or row["ntce_instt_ofcl_email"]
    )
    row["bid_ntce_url"] = sanitize_g2b_url(row["bid_ntce_url"])
    for key in ("asign_bdgt_amt", "presmpt_prce"):
        row[key] = number(row[key])
    return row


def normalize_result(item):
    company, _, _, amount, rate, *_ = (item.get("opengCorpInfo") or "").split("^") + [""] * 5
    opened = item.get("opengDt") or ""
    failed = item.get("progrsDivCdNm") == "유찰" or not company
    return {
        "bid_ntce_no": item.get("bidNtceNo"),
        "bid_ntce_ord": item.get("bidNtceOrd"),
        "bid_ntce_nm": item.get("bidNtceNm"),
        "bsns_div_nm": item.get("bsnsDivNm") or "용역",
        "sucsfbid_cmpny_nm": company,
        "sucsfbid_amt": number(amount),
        "sucsfbid_rate": number(rate, float),
        "openg_date": opened[:10],
        "openg_tm": opened[11:16],
        "ntce_instt_nm": item.get("ntceInsttNm"),
        "ntce_instt_cd": item.get("ntceInsttCd"),
        "cntrct_cncls_sttus_nm": item.get("cntrctCnclsSttusNm"),
        "cntrct_cncls_mthd_nm": item.get("cntrctCnclsMthdNm"),
        "bidwinr_dcsn_mthd_nm": item.get("bidwinrDcsnMthdNm"),
        "prtcpt_cnum": number(item.get("prtcptCnum")),
        "fail_reason": (item.get("rmk") or item.get("dqlfctnRsn") or "유찰") if failed else None,
    }


def candidate(item):
    rank = number(item.get("opengRank"))
    rate = item.get("bidprcRt") if item.get("bidprcRt") is not None else item.get("bidprcrt")
    return {
        "bid_ntce_no": item.get("bidNtceNo"),
        "order": str(item.get("bidNtceOrd") or ""),
        "rbid_no": str(item.get("rbidNo") or ""),
        "bsns_no": item.get("bidprcCorpBizrno") or item.get("prcbdrBizno"),
        "cmpny_nm": item.get("bidprcCorpNm") or item.get("prcbdrNm"),
        "ceo_nm": item.get("bidprcCorpCeoNm") or item.get("prcbdrCeoNm"),
        "bid_amt": number(item.get("bidprcAmt")),
        "bid_rate": number(rate, float),
        "sucsf_yn": item.get("sucsfYn"),
        "rank": 1 if rank is None and item.get("sucsfYn") == "Y" else rank,
        "note": item.get("rmk") or item.get("rmrk") or item.get("dqlfctnRsn"),
    }


def _finalize_participations(matches, order):
    if order is not None:
        matches = [row for row in matches if row["order"] == str(order)]
    if len({row["order"] for row in matches}) > 1:
        raise ParticipationFetchError("Multiple bid orders in participation results")
    rbids = {row["rbid_no"] for row in matches if row["rbid_no"]}
    if len(rbids) > 1:
        latest_rbid = max(rbids)
        matches = [row for row in matches if row["rbid_no"] == latest_rbid]
    unique = {}
    for row in matches:
        if row["bsns_no"] or row["cmpny_nm"]:
            identity = row["bsns_no"] or (
                row["cmpny_nm"],
                row["rank"],
                row["bid_amt"],
                row["bid_rate"],
            )
            unique.setdefault(
                identity,
                {k: v for k, v in row.items() if k not in {"order", "bid_ntce_no", "rbid_no"}},
            )
    if not unique:
        return []
    return sorted(unique.values(), key=lambda row: (row["rank"] is None, row["rank"] or 0))


class G2BClient:
    def __init__(
        self,
        api_key=None,
        *,
        transport=None,
        sleep=time.sleep,
        page_size=100,
        participation_page_size=999,
    ):
        self.api_key = get_settings().G2B_API_KEY if api_key is None else api_key
        self.client = httpx.Client(timeout=60.0, transport=transport)
        self.sleep = sleep
        self.page_size = page_size
        self.participation_page_size = participation_page_size
        self._cache = OrderedDict()
        self.max_entries = 8

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.client.close()

    def _body(self, endpoint, **params):
        query = urlencode({"type": "json", **params})
        url = f"{endpoint}?ServiceKey={self.api_key}&{query}"
        for delay in (5, 15, 30, None):
            try:
                response = self.client.get(url)
            except httpx.TransportError:
                if delay is None:
                    raise G2BError("G2B transport failure") from None
            else:
                if response.is_success:
                    try:
                        envelope = response.json()["response"]
                        code = envelope.get("header", {}).get("resultCode")
                        if code not in (None, "00", "000", "0", 0):
                            raise G2BError("G2B rejected the request")
                        body = envelope["body"]
                        if not isinstance(body, dict):
                            raise ValueError()
                        return body
                    except (ValueError, KeyError, TypeError, AttributeError):
                        raise G2BError("Invalid G2B response") from None
                if delay is None or response.status_code not in {408, 429, 500, 502, 503, 504}:
                    raise G2BError(f"G2B returned HTTP {response.status_code}")
            self.sleep(delay)

    def _pages(self, endpoint, params, size, *, strict=False, max_pages=None):
        count = None
        page = 1
        received = 0
        while True:
            body = self._body(endpoint, pageNo=page, numOfRows=size, **params)
            total = body.get("totalCount")
            error = ParticipationFetchError if strict else G2BError
            if not strict and isinstance(total, str) and total.isdecimal():
                total = int(total)
            if type(total) is not int or total < 0:
                raise error("Invalid G2B totalCount")
            if count is None:
                count = total
            if strict and total != count:
                raise error("G2B totalCount changed during pagination")
            pages = ceil(count / size)
            if max_pages is not None and pages > max_pages:
                return
            items = body.get("items") or []
            if isinstance(items, dict):
                items = items.get("item", [])
                if isinstance(items, dict):
                    items = [items]
            if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
                raise error("Invalid G2B items")
            if not items and total:
                raise error("Empty G2B page for nonempty range")
            received += len(items)
            if strict and (received > count or (page >= pages and received != count)):
                raise error("Incomplete G2B range")
            yield items, page, pages, count
            if page >= pages:
                return
            page += 1

    def iter_bid_notices(self, start_dt, end_dt, bsns_div_cd=None):
        params = {"bidNtceBgnDt": start_dt, "bidNtceEndDt": end_dt}
        if bsns_div_cd:
            params["bsnsDivCd"] = bsns_div_cd
        for items, page, pages, total in self._pages(NOTICES, params, self.page_size):
            yield [normalize_notice(item) for item in items], page, pages, total

    def iter_successful_bids(self, start_dt, end_dt):
        day = datetime.strptime(start_dt, "%Y%m%d%H%M").date()
        last = datetime.strptime(end_dt, "%Y%m%d%H%M").date()
        while day <= last:
            prefix = day.strftime("%Y%m%d")
            params = {
                "inqryDiv": 1,
                "inqryBgnDt": max(start_dt, prefix + "0000"),
                "inqryEndDt": min(end_dt, prefix + "2359"),
            }
            for items, page, pages, total in self._pages(RESULTS, params, self.page_size):
                yield [normalize_result(item) for item in items], page, pages, total
            day += timedelta(days=1)

    def clear_participation_cache(self):
        self._cache.clear()

    def _range_matches(self, no, division, start, end, max_pages):
        key = division, start, end
        if key in self._cache:
            self._cache.move_to_end(key)
            return [row for row in self._cache[key] if row["bid_ntce_no"] == no]
        params = {"bsnsDivCd": division, "opengBgnDt": start, "opengEndDt": end}
        matches, cacheable = [], []
        total = None
        for items, _, _, total in self._pages(
            PARTICIPATIONS, params, self.participation_page_size, strict=True, max_pages=max_pages
        ):
            for item in items:
                if total <= 5000 or item.get("bidNtceNo") == no:
                    row = candidate(item)
                    if row["bid_ntce_no"] == no:
                        matches.append(row)
                    if total <= 5000:
                        cacheable.append(row)
        if total is not None and total <= 5000:
            self._cache[key] = cacheable
            if len(self._cache) > self.max_entries:
                self._cache.popitem(last=False)
        return matches

    def _direct_matches(self, no, order):
        params = {"bidNtceNo": no}
        if order is not None and str(order) != "":
            params["bidNtceOrd"] = str(order)
        matches = []
        for items, _, _, _ in self._pages(
            DIRECT_PARTICIPATIONS,
            params,
            self.participation_page_size,
            strict=True,
            max_pages=MAX_PARTICIPATION_PAGES,
        ):
            for item in items:
                if not item.get("bidNtceNo") or item.get("bidNtceNo") == no:
                    matches.append(candidate(item))
        return matches

    def fetch_participation_new_api_only(
        self, bid_ntce_no, openg_date, bsns_div_cd=None, openg_tm=None, bid_ntce_ord=None
    ):
        try:
            day = date.fromisoformat(openg_date)
        except (TypeError, ValueError):
            return []
        today = datetime.now(KST).date()
        if day > today:
            return []
        prefix = day.strftime("%Y%m%d")
        minute = (openg_tm or "").replace(":", "")[:4]
        windows = []
        if re.fullmatch(r"(?:[01]\d|2[0-3])[0-5]\d", minute):
            windows.append((prefix + minute, prefix + minute, MAX_PARTICIPATION_PAGES))
        if day < today:
            windows.append((prefix + "0000", prefix + "2359", MAX_PARTICIPATION_PAGES))
        base, sep, suffix = bid_ntce_no.rpartition("-")
        no = base if sep and suffix.isdigit() else bid_ntce_no
        order = (
            bid_ntce_ord if bid_ntce_ord is not None else (suffix if no != bid_ntce_no else None)
        )
        try:
            direct = self._direct_matches(no, order)
        except G2BError as exc:
            if not windows:
                raise ParticipationFetchError(str(exc)) from exc
            direct = []
        if direct:
            result = _finalize_participations(direct, order)
            if result:
                return result
        for start, end, max_pages in windows:
            for division in [bsns_div_cd] if bsns_div_cd else DIVISIONS.values():
                try:
                    matches = self._range_matches(no, division, start, end, max_pages)
                except G2BError as exc:
                    raise ParticipationFetchError(str(exc)) from exc
                result = _finalize_participations(matches, order)
                if result:
                    return result
        return []
