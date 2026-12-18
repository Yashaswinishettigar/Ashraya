"""Seeds a clearly SIMULATED fictional three-village flood scenario. Run: python -m app.seed  (needs DEMO_PASSWORD in .env)"""
import os, sys, datetime as dt
from .main import *
pw = os.getenv("DEMO_PASSWORD")
if not pw: sys.exit("Set DEMO_PASSWORD in .env first")
db = SessionLocal()
if db.query(User).count(): sys.exit("Database already seeded")
h = lambda x: utcnow() - dt.timedelta(hours=x)
users = {r: User(email=f"{r}@ashraya.demo", name=n, role=r, pw_hash=hash_pw(pw)) for r, n in
         [("affected", "Demo Resident"), ("field_worker", "Field Worker Asha"), ("coordinator", "Coordinator Ravi"), ("inventory", "Inventory Officer Meena"), ("admin", "Admin")]}
w2 = User(email="worker2@ashraya.demo", name="Field Worker Kiran", role="field_worker", pw_hash=hash_pw(pw)); db.add_all(list(users.values()) + [w2]); db.flush()
ev = DisasterEvent(name="SIMULATED: Riverbank Flood (fictional)", kind="flood", simulated=True); db.add(ev); db.flush()
A, B, C = [Location(event_id=ev.id, name=n, lat=la, lng=ln, last_report_at=h(x), assigned_worker_id=users["field_worker"].id) for n, la, ln, x in
           [("Village A (fictional)", 12.30, 76.60, 1), ("Village B (fictional)", 12.34, 76.68, 2), ("Village C (fictional)", 12.26, 76.72, 8)]]
db.add_all([A, B, C]); db.flush(); C.comm_status = "silent"
c1, c2 = Centre(name="Relief Centre North (fictional)", lat=12.32, lng=76.64), Centre(name="Relief Centre South (fictional)", lat=12.28, lng=76.66); db.add_all([c1, c2]); db.flush()
i1 = Inventory(resource="water", name="Drinking water", category="Water", available=100, unit="units", reorder_level=30, centre_id=c1.id, updated_by=users["inventory"].id)
i2 = Inventory(resource="water", name="Drinking water", category="Water", available=40, unit="units", reorder_level=30, centre_id=c2.id, updated_by=users["inventory"].id)
i3 = Inventory(resource="food", name="Food packets", category="Food", available=15, unit="packets", reorder_level=30, centre_id=c1.id, updated_by=users["inventory"].id); db.add_all([i1, i2, i3])
# Conflicting stock reports (100 vs 70) for Centre North
db.add_all([FieldReport(kind="stock", centre_id=c1.id, resource="water", reported_qty=100, reporter_id=users["field_worker"].id, source="visual count", reported_at=h(3)),
            FieldReport(kind="stock", centre_id=c1.id, resource="water", reported_qty=70, reporter_id=w2.id, source="phone call from centre staff", reported_at=h(1))])
# Ledger: requirement then confirmed deliveries over days (A: 100-40=60, B: 80-30=50, C: 120-20=100)
for L, req, conf, urg, life, d0 in [(A, 100, 40, "high", False, 72), (B, 80, 30, "medium", False, 60), (C, 120, 20, "critical", True, 48)]:
    q = ReliefRequest(request_uid=f"DEMO-{L.name[8]}", requester_name=f"Village {L.name[8]} headman", location_id=L.id, village_text=L.name, lat=L.lat, lng=L.lng, category="water", people=req * 3, quantity=req, urgency=urg,
                      life_threat=life, status="Allocated", verified=True, simulated=True, created_at=h(d0)); db.add(q)
    db.add(NeedHistory(location_id=L.id, resource="water", requirement=req, confirmed=0, remaining=req, reason="Verified request", source="verification", first_requested_at=h(d0), created_at=h(d0)))
    db.add(NeedHistory(location_id=L.id, resource="water", requirement=req, confirmed=conf // 2, remaining=req - conf // 2, reason="Delivery confirmed (part 1)", source="delivery", first_requested_at=h(d0), created_at=h(d0 - 20)))
    db.add(NeedHistory(location_id=L.id, resource="water", requirement=req, confirmed=conf, remaining=req - conf, reason="Delivery confirmed (part 2)", source="delivery", first_requested_at=h(d0), created_at=h(d0 - 40)))
db.add(Delivery(location_id=A.id, centre_id=c1.id, resource="water", qty=40, delivered_qty=40, status="Confirmed", confirmed_at=h(30)))
db.add(Delivery(location_id=B.id, centre_id=c2.id, resource="water", qty=40, delivered_qty=30, status="Partially Delivered", note="Truck stuck; 10 units not delivered", confirmed_at=h(20)))
db.add(Delivery(location_id=C.id, centre_id=c1.id, resource="water", qty=20, delivered_qty=20, status="Confirmed", confirmed_at=h(10)))
db.add(ReliefRequest(request_uid="DEMO-NEW-1", requester_name="Demo Resident", location_id=A.id, village_text=A.name, lat=A.lat, lng=A.lng, category="food", people=60, quantity=60, urgency="high", status="Received", simulated=True, description="SIMULATED new emergency request, awaiting verification"))
db.commit()
# Pre-saved sample simulations (labelled SIMULATED): 20% supply cut and blocked road to Village B
import app.main as M
coord = users["coordinator"]
for body in (M.SimIn(type="supply_cut", pct=20), M.SimIn(type="road_block", location_id=B.id)): M.sim_run(body, db, coord)
print("Seeded. Demo logins: <role>@ashraya.demo (affected, field_worker, coordinator, inventory, admin) with your DEMO_PASSWORD")
