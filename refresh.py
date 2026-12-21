"""Fetch public data on demand. A receipt is tied to a single Actions run."""
import concurrent.futures
import json
import os
from pathlib import Path
import re
import tempfile

import forecast
import indicators
import weather
import market_news


def observations():
    stations = {}
    for station in weather.STATIONS:
        try:
            rows = weather.obtain(station)
        except Exception:
            continue
        if rows:
            stations[str(station)] = rows
    if not stations:
        raise ValueError()
    return dict(schema=1, source="KMA", timezone="Asia/Seoul",
                updated=indicators.now(), observations=stations)


def gfs():
    # Run in a new directory so a failed request cannot reuse an existing file.
    forecast.main()
    return json.loads(Path("forecast.json").read_bytes())


def refresh(run):
    if not re.fullmatch(r"[1-9][0-9]{0,17}", run):
        raise ValueError("Invalid run")
    started = indicators.now()
    data, stats = {}, {}
    with concurrent.futures.ThreadPoolExecutor(7) as pool:
        jobs = {"hourly": pool.submit(observations), "forecast": pool.submit(gfs)}
        jobs["news"] = pool.submit(market_news.news)
        jobs["prices"] = pool.submit(market_news.prices)
        for part in ("portal", "traffic", "wells"):
            jobs[part] = pool.submit(indicators.collect, part)
        for name, job in jobs.items():
            try:
                item = job.result()
                if name in ("hourly", "forecast", "prices", "news"):
                    data[name] = item
                else:
                    stats.update(item)
            except Exception:
                print(name, "unavailable")
    if stats:
        data["indicators"] = dict(schema=1, source="KR-public", items=stats)
    print("Received", sorted(data), sorted(stats))
    if not data:
        raise RuntimeError("All upstream requests failed")
    return dict(schema=1, run=run, started=started, finished=indicators.now(), data=data)


if __name__ == "__main__":
    dest = Path("refresh").absolute()
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        here = os.getcwd()
        try:
            os.chdir(tmp)
            result = refresh(os.environ["GITHUB_RUN_ID"])
        finally:
            os.chdir(here)
    text = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(text.encode()) > 700000:
        raise ValueError("Result too large")
    (dest / (result["run"] + ".json")).write_text(text + "\n", encoding="utf8")
    prior = [f for f in dest.glob("*.json") if f.stem.isdecimal() and f.stem != result["run"]]
    for f in sorted(prior, key=lambda f: int(f.stem), reverse=True)[5:]:
        f.unlink()
