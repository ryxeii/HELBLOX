# SPDX-License-Identifier: GPL-3.0-only
"""Strict, versioned interchange for appearance only, never the engine settings."""
import json

DEFAULTS = {"hb_theme": 0, "hb_fast": False, "hb_opacity": 100, "hb_effects": 0}
LIMITS = {"hb_theme": (0, 7), "hb_opacity": (60, 100), "hb_effects": (0, 2)}


def valid(key, value):
    if key == "hb_fast":
        return type(value) is bool
    low, high = LIMITS[key]
    return type(value) is int and low <= value <= high


def local(values):
    return {k: values[k] if k in values and valid(k, values[k]) else default
            for k, default in DEFAULTS.items()}


def encode(values):
    return json.dumps({"format": "helblox-appearance-1", **local(values)}, indent=2)


def decode(raw):
    if len(raw) > 2048:
        raise ValueError("size")
    obj = json.loads(raw)
    if (type(obj) is not dict or obj.pop("format", None) != "helblox-appearance-1"
            or obj.keys() != DEFAULTS.keys() or not all(valid(k,v) for k,v in obj.items())):
        raise ValueError("format")
    return obj
