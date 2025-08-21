# app/utils/time_utils.py

from datetime import datetime, date, time, timedelta
from zoneinfo import ZoneInfo
from typing import List, Tuple

UTC = ZoneInfo("UTC")


def local_time_to_utc_intervals(tz_name: str, d: date, start_time: time, end_time: time) -> List[Tuple[datetime, datetime]]:
    """
    Given a date (local), start_time and end_time (local times) and timezone string,
    return a list of UTC-aware (start_dt_utc, end_dt_utc). If start <= end => one interval,
    if start > end => split interval across midnight into two intervals.
    """
    tz = ZoneInfo(tz_name)
    if start_time <= end_time:
        local_start = datetime(d.year, d.month, d.day, start_time.hour, start_time.minute, tzinfo=tz)
        local_end = datetime(d.year, d.month, d.day, end_time.hour, end_time.minute, tzinfo=tz)
        return [(local_start.astimezone(UTC), local_end.astimezone(UTC))]
    else:
        # spans midnight: [start on d .. 23:59:59], [00:00 next day .. end_time]
        local_start = datetime(d.year, d.month, d.day, start_time.hour, start_time.minute, tzinfo=tz)
        # end next day
        next_day = d + timedelta(days=1)
        local_end = datetime(next_day.year, next_day.month, next_day.day, end_time.hour, end_time.minute, tzinfo=tz)
        return [(local_start.astimezone(UTC), local_end.astimezone(UTC))]

def expand_business_hours_to_utc(bh_rows, tz_name: str, start_date: date, end_date: date):
    """
    bh_rows: iterable of rows for store for each day_of_week -> (day_of_week, start_time, end_time)
    returns list of (start_utc, end_utc) for each date in [start_date..end_date] inclusive
    """
    intervals = []
    cur = start_date
    delta = timedelta(days=1)
    # map day_of_week -> (start_time, end_time)
    bh_map = {r.day_of_week: (r.start_time_local, r.end_time_local) for r in bh_rows}
    while cur <= end_date:
        dow = cur.weekday()  # 0=Mon..6=Sun
        if dow in bh_map:
            s_time, e_time = bh_map[dow]
            ints = local_time_to_utc_intervals(tz_name, cur, s_time, e_time)
            intervals.extend(ints)
        else:
            # missing -> assume 24x7? We'll handle missing at higher level; if missing means 24x7, return full day
            pass
        cur += delta
    return intervals
