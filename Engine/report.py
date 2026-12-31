# SPDX-License-Identifier: GPL-3.0-only
"""Anonymous numeric data only; never import the manager or read profiles."""
import json
from pathlib import Path
import math
import time

FIELDS = {"utc","profiles","visible","peak","monitors","working_mib","cpu","theme","fast"}


def parse(raw):
    if len(raw)>1024:
        raise ValueError()
    val=json.loads(raw)
    if type(val) is not dict or val.keys()!=FIELDS:
        raise ValueError()
    for key,n in val.items():
        if key=="cpu" and n is None:
            continue
        if key in ("cpu","working_mib"):
            if type(n) not in (int,float) or not 0<=n<=100000000 or not math.isfinite(n):
                raise ValueError()
        elif type(n) is not int or not 0<=n<=4102444800:
            raise ValueError()
    if val["theme"]>7 or val["fast"]>1 or (val["cpu"] or 0)>100 or val["visible"]>val["peak"]:
        raise ValueError()
    return val


def snapshot(profile, **values):
    path=Path(profile)/"status.json"
    values["utc"]=int(time.time())
    raw=json.dumps(values)
    parse(raw)
    temp=path.with_suffix(".tmp")
    temp.write_text(raw,encoding="utf-8")
    temp.replace(path)

