"""Publish allowlisted statistics. Never copy input records, identifiers or URLs."""
import collections
import concurrent.futures
import datetime as dt
import json
import math
import os
from pathlib import Path
import re
import secrets
import statistics
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ZONE = dt.timezone(dt.timedelta(hours=9))
OUT = Path("indicators.json")
NAMES = {"customs": "관세청", "port": "해수부", "price": "조달가격", "bid": "공사입찰", "permit": "건축HUB"}
CODES = "270900 271320 390410 740311 760110 2523 7214 7216".split()
GOODS = "시멘트 철광석 원유 석유정제품 석유가스 화학공업 고철 철강 비철금속 모래 금속".split()
TYPES = "공장 창고시설 업무시설 교육연구시설 의료시설 판매시설 단독주택 공동주택 근린생활시설 숙박시설 문화및집회시설 운동시설 노유자시설 자동차관련시설 위험물저장및처리시설 자원순환관련시설 위락시설".split()
TRADES = "콘크리트 토목 기초 골조 통신 전기 전력 소방 배관 상하수도 기계설비 냉난방 공조 승강기 에스컬레이터 증축 리모델링 건축공사 포장공사 철골 강구조 터파기 굴착 토공 철근 방수 도장 아스콘 레미콘".split()


def now():
    return int(time.time() * 1000)


def receive(part):
    root = os.environ["PUBLIC_FEED_ENDPOINT"]
    if not re.fullmatch(r"https://script\.google\.com/macros/s/[\w-]{24,200}/exec", root):
        raise ValueError()
    rid = secrets.token_hex(12)
    with urlopen(root + "?" + urlencode(dict(part=part, rid=rid)), timeout=40) as response:
        v = json.loads(response.read(2000000))
    if v.get("rid") != rid or v.get("v") != 1 or abs(v["issuedAt"] - now()) > 300000:
        raise ValueError()
    return v


def number(x, low=0, high=10**15):
    if type(x) not in (int, float) or not math.isfinite(x) or not low <= x <= high:
        raise ValueError()
    return x


def date(x, size=8):
    date_string = str(x)[:10].replace("-", "")[:size]
    dt.datetime.strptime(date_string, "%Y%m%d" if size == 8 else "%Y%m")
    if not re.fullmatch("20[0-9]{" + str(size-2) + "}", date_string):
        raise ValueError()
    return date_string


def summarize(kind, rows):
    if not isinstance(rows, list) or len(rows) > 3000:
        raise ValueError()
    groups = collections.defaultdict(list)
    for row in rows:
        if kind == "customs":
            code, month, kg = row
            if code not in CODES:
                raise ValueError()
            groups[code, date(month, 6)].append(number(kg))
        elif kind == "port":
            month, product, tons = row
            label = next((p for p in GOODS if p in product.replace(" ", "")), "기타")
            groups[date(month, 6), label].append(number(float(str(tons).replace(",", ""))))
        elif kind == "price":
            product, day, _, unit, value = row
            if product not in ("아스콘", "철근", "레미콘", "강관", "전선") or unit not in ("EA", "m", "개", "M", "톤", "t", "㎥", "kg", "M3", "m3"):
                continue
            if value is not None and number(value) > 0:
                groups[product, date(day), unit].append(value)
        elif kind == "permit":
            use, area, start, permit = row
            label = next((p for p in TYPES if p in use), "기타")
            band = 0 if area is None else 2 if number(area) >= 30000 else 1
            groups[label, band, date(start or permit), int(bool(start))].append(1)
        elif kind == "bid":
            title, day, _ = row
            keywords = "·".join(p for p in TRADES if p in title.replace(" ", "")) or "기타 공사"
            groups[keywords, date(day)].append(1)
    if rows and not groups:
        raise ValueError()
    if kind == "price":
        return [[*k, statistics.median(v), len(v)] for k, v in sorted(groups.items())]
    return [[*k, sum(v)] for k, v in sorted(groups.items())]


def water(scope):
    stamp = now() // 600000 * 600000 - 1200000
    when = dt.datetime.fromtimestamp(stamp/1000, ZONE).strftime("%Y%m%d%H%M")
    url = "https://www.hrfco.go.kr/servlet/sumun/wlList.do?" + urlencode(dict(Type="basin", obscd="11", obsnm="", ymdhm=when))
    with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=16) as res:
        readings = json.loads(res.read(2000000))
    values = []
    for item in readings:
        if not item.get("obsnm", "").startswith(scope + "시(") or item.get("wl") in (None, ""):
            continue
        w = number(float(item["wl"]), -100, 1000)
        level = float(item.get("wrnwl") or 0)
        values.append((w, level > 0 and w >= level))
    if not values:
        raise ValueError()
    return [stamp, [len(values), sum(v for _, v in values), min(w for w, _ in values), max(w for w, _ in values)]]


def collect(part):
    result = {}
    try:
        item = receive(part)
        stamp = item["issuedAt"]
        if part == "portal":
            if item.get("portal") != "configured":
                return result
            for kind, name in NAMES.items():
                group = {"customs": "trade", "permit": "construction"}.get(kind, "core")
                source = item["reports"][group]["sources"]
                if source["status"].get(name) not in ("수신", "해당 건 없음"):
                    continue
                try:
                    result[kind] = [stamp, summarize(kind, source["values"][name])]
                except (KeyError, TypeError, ValueError, OverflowError):
                    continue
        elif part == "traffic":
            source = item["reports"]["core"]["sources"]
            for key, v in source["values"].items():
                if key.endswith("교통") and source["status"].get(key) == "수신":
                    result["traffic"] = [stamp, [number(v["total"]), len(v["blocked"])]]
                    if re.fullmatch("[가-힣]{2,5}교통", key):
                        result["river"] = water(key[:-2])
        elif part == "wells":
            rows = item["reports"]["core"]["sources"]["values"]["지하수"]
            valid = [number(r["value"], -900, 9000) for r in rows if r.get("value") is not None]
            if rows:
                result["wells"] = [stamp, [len(rows), len(valid), statistics.median(valid) if valid else None]]
    except Exception:
        print(part, "unavailable")
    return result


def main():
    sources = {}
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for block in pool.map(collect, ["portal", "traffic", "wells"]):
            sources.update(block)
    print("Updated", sorted(sources))
    if not sources:
        raise SystemExit("No new observations")
    # No carry-forward here. Last known data is handled by readers using its own timestamp.
    data = {"schema": 1, "source": "KR-public", "items": sources}
    OUT.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))+"\n", encoding="utf8")


if __name__ == "__main__":
    main()
