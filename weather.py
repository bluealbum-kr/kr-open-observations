"""Keep a rolling 16-day set of publicly reported hourly observations."""
import datetime as dt
import json
from pathlib import Path
import math
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ZONE = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(ZONE)
END = (NOW-dt.timedelta(minutes=5)).replace(minute=0, second=0, microsecond=0)
SOURCE = 'https://www.weather.go.kr/w/observation/land/aws-obs-data.do'
STATIONS = [108, 119, 356]
OUT = Path('hourly.json')


def number(value, low, high):
    try:
        val = float(value)
        if math.isfinite(val) and low <= val <= high:
            return val
    except (TypeError, ValueError):
        pass
    return None


def obtain(station):
    params = dict(db='MINDB_60M', tm=END.strftime('%Y.%m.%d %H:00'),
                  stnId=station, sidoCode='asos', sort='', config='')
    req = Request(SOURCE+'?'+urlencode(params), headers={'Accept':'application/json'})
    with urlopen(req, timeout=16) as response:
        data = json.loads(response.read(1500000))
    if str(data['stnId']) != str(station) or data['windUnit'] != 'm/s':
        raise ValueError('station or unit mismatch')
    points = {}
    for item in data['items']:
        if item.get('awsStnId') != station:
            continue
        match = re.fullmatch(r'(\d\d)\.(\d\d)\.\(.{1,3}?\)\s+(\d\d):00', item.get('awsUpdated',''))
        if not match:
            continue
        mm, dd, hh = map(int, match.groups())
        year = END.year - int(mm > END.month)
        t = dt.datetime(year, mm, dd, hh, tzinfo=ZONE)
        if not END-dt.timedelta(hours=60) <= t <= END:
            continue
        row = [number(item.get(k), lo, hi) for k, lo, hi in [
            ('awsTmp',-70,65), ('awsWs10',0,150), ('awsPcpHr1',0,1000), ('awsPcpDay',0,2000)]]
        if any(n is not None for n in row[:3]):
            points[t.strftime('%Y%m%d%H')] = row
    return points


def main():
    prior = json.loads(OUT.read_bytes()) if OUT.exists() else {}
    keep = (END-dt.timedelta(days=16)).strftime('%Y%m%d%H')
    stations = {}
    count = 0
    for station in STATIONS:
        key = str(station)
        previous = prior.get('observations',{}).get(key,{})
        current = {t:v for t,v in previous.items() if t >= keep}
        try:
            new = obtain(station)
        except Exception as e:
            print('station', station, type(e).__name__)
            new = {}
        for t, row in new.items():
            old = current.get(t,[None]*4)
            current[t] = [v if v is not None else old[i] for i,v in enumerate(row)]
        if current:
            stations[key] = current
        count += len(new)
        print('station',station,'observations',len(new),'last',max(current,default='none'))
    if not count:
        raise RuntimeError('No new observations available')
    if prior.get('observations') != stations:
        content = {'schema':1,'source':'KMA','timezone':'Asia/Seoul','updated':int(NOW.timestamp()*1000),
                   'observations':stations}
        OUT.write_text(json.dumps(content, ensure_ascii=False, sort_keys=True, indent=1)+'\n',encoding='utf8')


if __name__ == '__main__':
    main()
