# app/jobs.py
import csv
from datetime import timedelta, date
from app.db import SessionLocal
from app.models import StoreStatus, StoreTimezone, BusinessHours, Report, ReportStatus
from app.utils.time_utils import expand_business_hours_to_utc
from app.utils.interp import compute_midpoint_intervals, intersect_interval
from sqlalchemy import func
import uuid
from datetime import datetime, timezone
from app.utils.interp import ensure_utc
from datetime import datetime
import os

OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "outputs"))
os.makedirs(OUTPUT_DIR, exist_ok=True)

def generate_report(report_id: str):
    db = SessionLocal()
    try:
        # Find ref_ts = max timestamp in store_status
        ref_ts = db.query(func.max(StoreStatus.timestamp_utc)).scalar()
        if not ref_ts:
            raise Exception("No store_status data")
        # windows (UTC)
        last_hour = (ref_ts - timedelta(hours=1), ref_ts)
        last_day  = (ref_ts - timedelta(hours=24), ref_ts)
        last_week = (ref_ts - timedelta(days=7), ref_ts)

        # get all stores
        stores = db.query(StoreStatus.store_id).distinct().all()
        store_ids = [s[0] for s in stores]

        out_rows = []
        for sid in store_ids:
            # timezone
            tz_row = db.query(StoreTimezone).filter(StoreTimezone.store_id == sid).first()
            tz_name = tz_row.timezone_str if tz_row else "America/Chicago"

            # business hours rows for this store
            bh_rows = db.query(BusinessHours).filter(BusinessHours.store_id == sid).all()
            # decide date range to expand BH: from last_week.start.date to ref_ts.date()
            start_date = (last_week[0].date())
            end_date = ref_ts.date()
            if not bh_rows:
                # treat as 24x7 -> generate full-day intervals
                # build an artificial bh_rows where every day is 00:00 -> 23:59
                from types import SimpleNamespace
                bh_rows = []
                for dow in range(7):
                    bh_rows.append(SimpleNamespace(day_of_week=dow, start_time_local=(datetime.min + timedelta(hours=0)).time(), end_time_local=(datetime.min + timedelta(hours=23, minutes=59)).time()))
            bh_utc_intervals = expand_business_hours_to_utc(bh_rows, tz_name, start_date, end_date)

            # fetch observations for store for safety window: last_week +/- 1 day to get neighbors
            obs_start = last_week[0] - timedelta(days=1)
            obs_end = last_week[1] + timedelta(days=1)
            obs_q = db.query(StoreStatus).filter(StoreStatus.store_id == sid, StoreStatus.timestamp_utc >= obs_start, StoreStatus.timestamp_utc <= obs_end).order_by(StoreStatus.timestamp_utc).all()
            obs_list = [(o.timestamp_utc, o.status) for o in obs_q]

            intervals = compute_midpoint_intervals(obs_list)

            # aggregator initialised
            totals = {
                'hour': {'active': 0.0, 'inactive': 0.0},
                'day' : {'active': 0.0, 'inactive': 0.0},
                'week': {'active': 0.0, 'inactive': 0.0},
            }

            # for every status interval, clip into business-hours, then into windows
            for (sstart, send, st) in intervals:
                for bh_start, bh_end in bh_utc_intervals:
                    inter = intersect_interval(sstart, send, bh_start, bh_end)
                    if not inter:
                        continue
                    # now per window
                    for key, win in (('hour', last_hour), ('day', last_day), ('week', last_week)):
                        win_inter = intersect_interval(inter[0], inter[1], win[0], win[1])
                        if win_inter:
                            duration_secs = (win_inter[1] - win_inter[0]).total_seconds()
                            totals[key][st] += duration_secs

            # convert to requested units
            uptime_last_hour_mins = round(totals['hour']['active'] / 60.0, 2)
            downtime_last_hour_mins = round(totals['hour']['inactive'] / 60.0, 2)
            uptime_last_day_hours = round(totals['day']['active'] / 3600.0, 3)
            downtime_last_day_hours = round(totals['day']['inactive'] / 3600.0, 3)
            uptime_last_week_hours = round(totals['week']['active'] / 3600.0, 3)
            downtime_last_week_hours = round(totals['week']['inactive'] / 3600.0, 3)

            out_rows.append({
                'store_id': sid,
                'uptime_last_hour_minutes': uptime_last_hour_mins,
                'uptime_last_day_hours': uptime_last_day_hours,
                'uptime_last_week_hours': uptime_last_week_hours,
                'downtime_last_hour_minutes': downtime_last_hour_mins,
                'downtime_last_day_hours': downtime_last_day_hours,
                'downtime_last_week_hours': downtime_last_week_hours
            })

        # write CSV
        fname = os.path.join(OUTPUT_DIR, f"report_{report_id}.csv")
        with open(fname, "w", newline="") as f:
            fieldnames = [
                'store_id',
                'uptime_last_hour_minutes',
                'uptime_last_day_hours',
                'uptime_last_week_hours',
                'downtime_last_hour_minutes',
                'downtime_last_day_hours',
                'downtime_last_week_hours'
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in out_rows:
                writer.writerow(r)

        # update report status
        rep = db.query(Report).get(report_id)
        rep.status = ReportStatus.Complete
        rep.completed_at = datetime.utcnow()
        rep.file_path = fname
        db.commit()
    except Exception as e:
        db.rollback()
        rep = db.query(Report).get(report_id)
        if rep:
            rep.status = ReportStatus.Failed
            rep.error = str(e)
            rep.completed_at = datetime.utcnow()
            db.commit()
        raise
    finally:
        db.close()
