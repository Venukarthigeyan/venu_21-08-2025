
from sqlalchemy import (
    Column, Integer, String, DateTime, Time, Enum, Text
)
from sqlalchemy.ext.declarative import declarative_base
import enum
from sqlalchemy import DateTime
timestamp_utc = Column(DateTime(timezone=True))

Base = declarative_base()

class ReportStatus(enum.Enum):
    Running = "Running"
    Complete = "Complete"
    Failed = "Failed"

class StoreTimezone(Base):
    __tablename__ = "stores_timezones"
    store_id = Column(String, primary_key=True)
    timezone_str = Column(String, nullable=False)

class BusinessHours(Base):
    __tablename__ = "business_hours"
    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String, index=True)
    day_of_week = Column(Integer)  # 0=Mon .. 6=Sun
    start_time_local = Column(Time)
    end_time_local = Column(Time)

class StoreStatus(Base):
    __tablename__ = "store_status"
    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String, index=True)
    timestamp_utc = Column(DateTime)  # stored as naive UTC or tz-aware
    status = Column(String)  # 'active'|'inactive'

class Report(Base):
    __tablename__ = "reports"
    report_id = Column(String, primary_key=True)
    status = Column(Enum(ReportStatus), default=ReportStatus.Running)
    created_at = Column(DateTime)
    completed_at = Column(DateTime, nullable=True)
    file_path = Column(Text, nullable=True)
    error = Column(Text, nullable=True)
