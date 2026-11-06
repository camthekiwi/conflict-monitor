"""Shared geo helpers for the ingestion workers."""

from __future__ import annotations

import math

_EARTH_RADIUS_KM = 6371.0


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Equirectangular approximation — accurate enough for a <300 km match radius."""
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2.0))
    y = math.radians(lat2 - lat1)
    return math.sqrt(x * x + y * y) * _EARTH_RADIUS_KM
