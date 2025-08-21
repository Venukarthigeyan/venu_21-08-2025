# app/utils/interp.py
from datetime import datetime, timedelta, timezone
from typing import List, Tuple
import statistics

UTC = timezone.utc

def ensure_utc(dt: datetime) -> datetime:
    """Return a timezone-aware datetime in UTC.
       If dt is naive, treat it as UTC and attach tzinfo=UTC.
       If dt is aware, convert to UTC.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)

def compute_midpoint_intervals(obs: List[Tuple[datetime, str]], default_half_gap_seconds: int = 1800):
    """
    obs: list of (timestamp_utc, status) sorted ascending by timestamp
    returns list of (start_utc, end_utc, status) intervals according to midpoint rule
    All returned datetimes are UTC-aware.
    """
    intervals = []
    n = len(obs)
    if n == 0:
        return intervals

    # normalize times to UTC-aware
    times = [ensure_utc(o[0]) for o in obs]
    statuses = [o[1] for o in obs]

    # compute gaps
    gaps = []
    for i in range(1, n):
        gaps.append((times[i] - times[i-1]).total_seconds())
    if gaps:
        median_gap = statistics.median(gaps)
        half_gap = median_gap / 2.0
    else:
        half_gap = default_half_gap_seconds

    for i in range(n):
        t = times[i]
        prev_t = times[i-1] if i-1 >= 0 else None
        next_t = times[i+1] if i+1 < n else None

        if prev_t and next_t:
            start = prev_t + (t - prev_t) / 2
            end = t + (next_t - t) / 2
        elif prev_t and not next_t:
            start = prev_t + (t - prev_t) / 2
            end = t + timedelta(seconds=half_gap)
        elif not prev_t and next_t:
            start = t - (next_t - t) / 2
            end = t + (next_t - t) / 2
        else:
            start = t - timedelta(seconds=half_gap)
            end = t + timedelta(seconds=half_gap)

        intervals.append((ensure_utc(start), ensure_utc(end), statuses[i]))

    return intervals

def intersect_interval(a_start, a_end, b_start, b_end):
    """
    Intersect two intervals. Inputs may be naive or aware datetimes;
    function will normalize them to UTC-aware before comparison.
    Returns (start, end) (UTC-aware) or None.
    """
    a_start = ensure_utc(a_start)
    a_end = ensure_utc(a_end)
    b_start = ensure_utc(b_start)
    b_end = ensure_utc(b_end)

    s = max(a_start, b_start)
    e = min(a_end, b_end)
    if s >= e:
        return None
    return (s, e)
