"""NOAA GFS from dynamical.org (CC BY 4.0). A regional grid point, six variables."""
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
import json
import math
import time

UNITS = dict(temperature_2m="degree_Celsius", precipitation_surface="kg m-2 s-1",
             wind_u_10m="m s-1", wind_v_10m="m s-1", total_cloud_cover_atmosphere="percent",
             percent_frozen_precipitation_surface="percent")
POINT = dict(latitude=37, longitude=127)
PRODUCT = "noaa-gfs-forecast"


def main():
    query = dict(dataProductId=PRODUCT, location=POINT, variables=list(UNITS))
    req = Request("https://api.dynamical.org/v1/forecasts", data=json.dumps({"queries": [query]}).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=25) as res:
        data = json.loads(res.read(1500000))["results"][0]
    record = data["forecasts"][0]
    if data["dataProduct"]["id"] != PRODUCT or any(data["point"]["selected"][k] != v for k, v in POINT.items()):
        raise ValueError("Grid changed")
    init = datetime.fromisoformat(record["initTime"].replace("Z", "+00:00"))
    if init.tzinfo is None or not -300 < time.time()-init.timestamp() < 18*3600:
        raise ValueError("Old run")
    leads = record["leadTimeHours"]
    if not 121 <= len(leads) <= 385 or len(record["validTimes"]) != len(leads):
        raise ValueError("Incomplete forecast")
    for i, h in enumerate(leads):
        at = datetime.fromisoformat(record["validTimes"][i].replace("Z", "+00:00"))
        if h != (i if i<=120 else 120+(i-120)*3) or (at-init).total_seconds() != h*3600:
            raise ValueError("Forecast time mismatch")
    for k, unit in UNITS.items():
        values = record["data"][k]
        if (data["variables"][k]["unit"] != unit or len(values) != len(leads)
                or not all(n is None or type(n) in (int, float) and math.isfinite(n) for n in values)):
            raise ValueError("Forecast units changed")
    packet = dict(schema=1, source="NOAA GFS from dynamical.org", license="https://creativecommons.org/licenses/by/4.0/",
                  dataset="https://dynamical.org/catalog/noaa-gfs-forecast/", grid=POINT, units=UNITS,
                  run=init.isoformat(), lead=leads, values={k:record["data"][k] for k in UNITS})
    Path("forecast.json").write_text(json.dumps(packet, separators=(",", ":"), allow_nan=False)+"\n", encoding="utf8")
    print("Forecast", packet["run"], len(leads))


if __name__ == "__main__":
    main()
