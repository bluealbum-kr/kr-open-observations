"""Fixed public syndication metadata and monthly IMF primary commodity prices."""
import base64
import concurrent.futures as futures
import csv
import email.utils
import gzip
import html
import io
import json
import math
import re
import time
import urllib.parse as urls
import urllib.request as http
import xml.etree.ElementTree as xml

CODES = ("POILBRE", "PCOPP", "PALUM", "PIORECR")
SECTIONS = "industry economy society met country international sokbo politics bank health".split()
QUERIES = (
    "(건설노조 OR 화물연대 OR 레미콘 OR 타워크레인) (파업 OR 휴업 OR 운송거부 OR 철회 OR 해제)",
    "(경기남부 OR 화성 OR 평택 OR 안성 OR 아산) (공사중단 OR 산재 OR 착공 OR 중대재해 OR 지반침하 OR 통제)",
    "(철골 OR 시멘트 OR 강재 OR 레미콘 OR 골재 OR 알루미늄 OR 전선) (수급 OR 공급중단 OR 품귀 OR 납기 OR 운송차질)",
    "(건설 OR 철근 OR 항만 OR 물류 OR 시멘트 OR 덤프트럭) (파업 OR 태업 OR 총파업 OR 운행중단 OR 조업중단)",
    "(물류 OR 화물 OR 항만 OR 운송 OR 해운) (통제 OR 중단 OR 지연 OR 차질 OR 봉쇄)",
    "(건설현장 OR 공사장 OR 공사현장 OR 물류창고) (추락 OR 사망 OR 사고 OR 붕괴 OR 매몰 OR 작업중지)",
    "(경기도 OR 충남 OR 수도권) (데이터센터 OR 산업단지 OR 반도체 OR 물류센터) (착공 OR 첫삽 OR 본공사)",
    "(지반침하 OR 토사유출 OR 싱크홀 OR 지하수위 OR 침수) (경기 OR 서울 OR 충남)",
    "(철강 OR 철근 OR 구리 OR 알루미늄 OR 원유 OR 철광석 OR 레미콘 OR 시멘트) (가격 OR 인상 OR 수입 OR 생산감소 OR 공급난)",
    "(건설노조 OR 화물연대 OR 타워크레인 OR 레미콘) (집회 OR 교섭 OR 운송중단 OR 휴업 OR 파업 OR 운행거부)",
)
TOPICS = re.compile("건설현장|건설사고|공사중|공사장|공사현장|안전사고|중대재해|산업재해|산재사망|작업중지|지반침하|토사유출|지하수위|착공|첫삽|산단조성|물류센터|화물연대|운송거부|파업|건설노조|크레인|지게차|거푸집|비계공|근로자.{0,10}(사망|추락|깔려)|평택항|당진항|레미콘|시멘트|골재|철강|철골|철근|강재|형강|철광석|방수재|방수공사|단열재|외장패널|샌드위치패널|데크플레이트|PC부재|프리캐스트|항타기|콘크리트|전력케이블|전선공급|구리가격|구리값|구리공급|알루미늄|아스콘|나프타|국제유가|원유공급|브렌트유|해상운임|호르무즈|수급난|납품중단|공급차질|출하중단", re.I)


def read(url, accept, timeout=10):
    req = http.Request(url, headers={"Accept": accept, "User-Agent": "PublicObservations/1.0", "Cache-Control": "no-cache"})
    with http.urlopen(req, timeout=timeout) as res:
        data = res.read(2000001)
    if not data or len(data) > 2000000:
        raise ValueError("Invalid length")
    return data


def prices():
    path = "G001.PCOPP+PALUM+PIORECR+POILBRE.USD.M?lastNObservations=13"
    prefix = "https://api.imf.org/external/sdmx/"
    all_rows = {}
    month = time.strftime("%Y-%m", time.gmtime(time.time()+32400))
    for endpoint in ("3.0/data/dataflow/IMF.RES/PCPS/~/", "2.1/data/IMF.RES,PCPS,~/"):
        try:
            raw = read(prefix + endpoint + path, "text/csv", 15)
            for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
                code = row["INDICATOR"]
                ym = row["TIME_PERIOD"].replace("-M", "-")
                if (code not in CODES or row["COUNTRY"] != "G001" or row["FREQUENCY"] != "M"
                        or row["DATA_TRANSFORMATION"] != "USD" or row.get("SCALE") not in (None, "", "0")
                        or not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", ym) or ym > month):
                    continue
                try:
                    value = float(row["OBS_VALUE"])
                except (TypeError, ValueError):
                    continue
                if math.isfinite(value) and value > 0:
                    all_rows.setdefault(code+"USDM", {})[ym] = value
            if len(all_rows) == len(CODES):
                break
        except Exception:
            continue
    if not all_rows:
        raise ValueError("No IMF data")
    print("IMF", {c: max(points) for c, points in all_rows.items()})
    return dict(schema=1, updated=int(time.time()*1000), source="IMF", series=all_rows)


def feed(task):
    category, source = task
    google = category.isdecimal()
    if google:
        url = "https://news.google.com/rss/search?" + urls.urlencode(dict(q=source+" when:7d", hl="ko", gl="KR", ceid="KR:ko"))
    else:
        url = "https://www.newsis.com/RSS/"+category+".xml"
    root = xml.fromstring(read(url, "application/rss+xml,application/xml,text/xml"))
    channel = root.find("channel")
    if channel is None:
        raise ValueError("No channel")
    rows = []
    now = int(time.time())
    for item in channel.findall("item")[:160]:
        try:
            pub = (item.findtext("source") or "국내 보도").strip()[:80] if google else "뉴시스"
            title = html.unescape(item.findtext("title", "")).strip().removesuffix(" - "+pub)[:250]
            link = item.findtext("link", "").strip()
            expected = "news.google.com" if google else "www.newsis.com"
            date = int(email.utils.parsedate_to_datetime(item.findtext("pubDate")).timestamp())
            if not title or not now-7*86400 <= date <= now+300 or not link.startswith("https://"+expected+"/") or len(link)>2000:
                continue
            if not google and not TOPICS.search(re.sub(r"\s+", "", title)):
                continue
            origin = item.find("source")
            host = urls.urlsplit(origin.get("url", "")).hostname if origin is not None else expected
            if re.search(r"베\s*트\s*남|하노이|호찌민|호치민|viet.?nam|\.vn\b|@|01[016789]-?\d{3,4}-?\d{4}|[?&](token|key|servicekey|authkey|apikey)=", title+" "+pub+" "+(host or "")+" "+link, re.I):
                continue
            thumb = ""
            if not google:
                tag = item.find("{*}content")
                thumb = tag.get("url", "") if tag is not None else ""
                if not thumb:
                    hit = re.search(r"""<img\b[^>]*?\bsrc=["']([^"']+)""", item.findtext("description", ""), re.I)
                    thumb = html.unescape(hit[1]) if hit else ""
                if not thumb.startswith("https://image.newsis.com/") or len(thumb)>600:
                    thumb = ""
            rows.append([date,link,title,pub,(host or expected)[:110],category,thumb])
        except (TypeError, ValueError, OverflowError, AttributeError):
            continue
    return rows


def fetch_feed(task):
    try:
        return feed(task)
    except Exception:
        time.sleep(0.8)
        return feed(task)


def news():
    tasks = [(s,None) for s in SECTIONS]+[(str(i),q) for i,q in enumerate(QUERIES)]
    seen, rows, received = set(), [], []
    with futures.ThreadPoolExecutor(7) as ex:
        jobs = [(k,ex.submit(fetch_feed,(k,v))) for k,v in tasks]
        for k,job in jobs:
            try:
                items = job.result()
            except Exception:
                continue
            received.append(k)
            for row in items:
                if row[1] not in seen:
                    seen.add(row[1])
                    rows.append(row)
    if not received:
        raise ValueError("No feeds")
    rows.sort(key=lambda r:r[0], reverse=True)
    size = len(rows)
    while True:
        raw = json.dumps(rows, separators=(",",":"), ensure_ascii=False).encode()
        zipped = base64.b64encode(gzip.compress(raw, mtime=0)).decode("ascii")
        if len(zipped)<535000 and len(raw)<1700000:
            break
        rows = rows[:len(rows)*9//10]
    print("RSS", len(received), "/", len(tasks), "unique", size, "published", len(rows))
    return dict(schema=1, updated=int(time.time()*1000), received=received, total=len(tasks),
                count=len(rows), available=size, gzip=zipped)
