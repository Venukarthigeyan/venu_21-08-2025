import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
from datetime import datetime
from app.db import SessionLocal, init_db
from app.models import StoreTimezone, BusinessHours, StoreStatus
from dateutil import parser
from dateutil import parser
from datetime import timezone

import os

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data"))

def load_timezones(csv_path=None):
    csv_path = csv_path or os.path.join(DATA_DIR, "timezones.csv")
    df = pd.read_csv(csv_path)
    db = SessionLocal()
    for _, r in df.iterrows():
        tz = StoreTimezone(store_id=str(r['store_id']), timezone_str=r['timezone_str'])
        db.merge(tz)
    db.commit()
    db.close()

def load_business_hours(csv_path=None):
    csv_path = csv_path or os.path.join(DATA_DIR, "menu_hours.csv")
    df = pd.read_csv(csv_path)
    db = SessionLocal()
    for _, r in df.iterrows():
        # Expect start_time_local & end_time_local string like "09:00:00"
        bh = BusinessHours(
            store_id=str(r['store_id']),
            day_of_week=int(r['dayOfWeek']),
            start_time_local=parser.parse(r['start_time_local']).time(),
            end_time_local=parser.parse(r['end_time_local']).time()
        )
        db.add(bh)
    db.commit()
    db.close()

def load_store_status(csv_path=None):
    csv_path = csv_path or os.path.join(DATA_DIR, "store_status.csv")
    df = pd.read_csv(csv_path)
    db = SessionLocal()
    for _, r in df.iterrows():
        ts = parser.parse(r['timestamp_utc'])
        # make UTC-aware:
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        else:
            ts = ts.astimezone(timezone.utc)
        ss = StoreStatus(store_id=str(r['store_id']), timestamp_utc=ts, status=r['status'])
        db.add(ss)
    db.commit()
    db.close()

if __name__ == "__main__":
    init_db()
    load_timezones()
    load_business_hours()
    load_store_status()
    print("CSV load complete")
