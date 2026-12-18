import os, datetime as dt
from dotenv import load_dotenv
from sqlalchemy import (create_engine, Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey, JSON, CheckConstraint)
from sqlalchemy.orm import declarative_base, sessionmaker
load_dotenv()
DB = os.getenv("DATABASE_URL", "sqlite:///./ashraya.db")  # SQLite fallback for quick local demo only
engine = create_engine(DB, connect_args={"check_same_thread": False} if DB.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()
utcnow = lambda: dt.datetime.utcnow()

class Stamp:
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

class User(Stamp, Base):
    __tablename__ = "users"
    email = Column(String(200), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    phone = Column(String(30))
    role = Column(String(20), nullable=False)  # affected|field_worker|coordinator|inventory|admin
    pw_hash = Column(String(300), nullable=False)
    is_active = Column(Boolean, default=True)

class DisasterEvent(Stamp, Base):
    __tablename__ = "disaster_events"
    name = Column(String(160), nullable=False); kind = Column(String(40)); status = Column(String(20), default="active")
    simulated = Column(Boolean, default=False)

class Location(Stamp, Base):
    __tablename__ = "affected_locations"
    event_id = Column(Integer, ForeignKey("disaster_events.id")); name = Column(String(120), nullable=False, index=True)
    lat = Column(Float); lng = Column(Float); comm_status = Column(String(20), default="active")
    last_report_at = Column(DateTime); assigned_worker_id = Column(Integer, ForeignKey("users.id"))
    road_blocked = Column(Boolean, default=False)

class Centre(Stamp, Base):
    __tablename__ = "relief_centres"
    name = Column(String(120), nullable=False); lat = Column(Float); lng = Column(Float)

class ReliefRequest(Stamp, Base):
    __tablename__ = "relief_requests"
    request_uid = Column(String(64), unique=True, nullable=False, index=True)
    requester_name = Column(String(120), nullable=False); phone = Column(String(30))
    location_id = Column(Integer, ForeignKey("affected_locations.id"), index=True); village_text = Column(String(120))
    lat = Column(Float); lng = Column(Float)
    category = Column(String(20), nullable=False, index=True)  # water|food|medicine|rescue|shelter|medical|other
    people = Column(Integer, nullable=False); quantity = Column(Integer, default=0)
    urgency = Column(String(10), nullable=False)  # low|medium|high|critical
    life_threat = Column(Boolean, default=False); description = Column(Text); evidence_path = Column(String(300))
    status = Column(String(20), default="Received", index=True); verified = Column(Boolean, default=False)
    user_id = Column(Integer, ForeignKey("users.id")); simulated = Column(Boolean, default=False)
    __table_args__ = (CheckConstraint("people > 0"),)

class FieldReport(Stamp, Base):
    __tablename__ = "field_reports"
    kind = Column(String(10), default="stock")  # stock|update
    location_id = Column(Integer, ForeignKey("affected_locations.id")); centre_id = Column(Integer, ForeignKey("relief_centres.id"))
    resource = Column(String(20)); reported_qty = Column(Integer); note = Column(Text)
    reporter_id = Column(Integer, ForeignKey("users.id")); source = Column(String(60)); verified = Column(Boolean, default=False)
    reported_at = Column(DateTime, default=utcnow)

class Inventory(Stamp, Base):
    __tablename__ = "inventory"
    resource = Column(String(20), nullable=False, index=True); name = Column(String(120), nullable=False); category = Column(String(40))
    available = Column(Integer, default=0, nullable=False); reserved = Column(Integer, default=0, nullable=False)
    unit = Column(String(20), default="units"); reorder_level = Column(Integer, default=20)
    centre_id = Column(Integer, ForeignKey("relief_centres.id")); updated_by = Column(Integer, ForeignKey("users.id"))
    __table_args__ = (CheckConstraint("available >= 0"), CheckConstraint("reserved >= 0"), CheckConstraint("reserved <= available"))

class AllocationPlan(Stamp, Base):
    __tablename__ = "allocation_plans"
    strategy = Column(String(20)); resource = Column(String(20)); is_simulation = Column(Boolean, default=True)
    status = Column(String(20), default="simulated")  # simulated|approved
    scenario = Column(JSON); result = Column(JSON); created_by = Column(Integer, ForeignKey("users.id"))
    approved_by = Column(Integer, ForeignKey("users.id")); source_plan_id = Column(Integer)

class AllocationItem(Stamp, Base):
    __tablename__ = "allocation_items"
    plan_id = Column(Integer, ForeignKey("allocation_plans.id"), index=True); location_id = Column(Integer, ForeignKey("affected_locations.id"))
    resource = Column(String(20)); qty = Column(Integer, nullable=False)

class Delivery(Stamp, Base):
    __tablename__ = "deliveries"
    plan_id = Column(Integer, ForeignKey("allocation_plans.id")); location_id = Column(Integer, ForeignKey("affected_locations.id"), index=True)
    centre_id = Column(Integer, ForeignKey("relief_centres.id")); inventory_id = Column(Integer, ForeignKey("inventory.id"))
    resource = Column(String(20)); qty = Column(Integer, nullable=False); delivered_qty = Column(Integer, default=0)
    status = Column(String(20), default="Approved", index=True); worker_id = Column(Integer, ForeignKey("users.id"))
    note = Column(Text); confirmed_at = Column(DateTime)

class NeedHistory(Stamp, Base):  # append-only ledger
    __tablename__ = "need_history"
    location_id = Column(Integer, ForeignKey("affected_locations.id"), index=True); resource = Column(String(20), index=True)
    requirement = Column(Integer, nullable=False); confirmed = Column(Integer, nullable=False); remaining = Column(Integer, nullable=False)
    reason = Column(String(200)); source = Column(String(60)); first_requested_at = Column(DateTime)

class SyncQueue(Stamp, Base):
    __tablename__ = "sync_queue"
    idem_key = Column(String(80), unique=True, nullable=False); payload = Column(JSON); status = Column(String(20), default="acknowledged")
    request_id = Column(Integer, ForeignKey("relief_requests.id")); user_id = Column(Integer, ForeignKey("users.id")); ack_at = Column(DateTime, default=utcnow)

class FollowUp(Stamp, Base):
    __tablename__ = "follow_up_records"
    location_id = Column(Integer, ForeignKey("affected_locations.id"), index=True); reason = Column(Text)
    status = Column(String(30), default="Needs reassessment")
    worker_id = Column(Integer, ForeignKey("users.id")); notes = Column(Text)

class AuditLog(Stamp, Base):
    __tablename__ = "audit_logs"
    user_id = Column(Integer); action = Column(String(60), index=True); detail = Column(JSON)
