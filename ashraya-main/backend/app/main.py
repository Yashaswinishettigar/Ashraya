import os, uuid, hashlib, hmac, secrets, datetime as dt, jwt
from typing import Optional, Any
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy.orm import Session
from sqlalchemy import func
from .models import *
from . import engine as E

SECRET = os.getenv("SECRET_KEY") or secrets.token_hex(32)  # random per-process if unset (sessions reset on restart)
SILENT_HOURS = float(os.getenv("SILENT_HOURS", "6"))
app = FastAPI(title="ASHRAYA API", description="Make Every Relief Decision Count.", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","), allow_methods=["*"], allow_headers=["*"])
Base.metadata.create_all(engine)
bearer = HTTPBearer(auto_error=False)
STAFF = ("field_worker", "coordinator", "inventory", "admin")

def db_dep():
    d = SessionLocal()
    try: yield d
    finally: d.close()

def hash_pw(p, salt=None):
    salt = salt or secrets.token_hex(16)
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', p.encode(), salt.encode(), 240000).hex()}"
def check_pw(p, h):
    salt = h.split("$")[0]; return hmac.compare_digest(hash_pw(p, salt), h)

def current_user(cred=Depends(bearer), db: Session = Depends(db_dep)) -> Optional[User]:
    if not cred: return None
    try: uid = jwt.decode(cred.credentials, SECRET, algorithms=["HS256"])["sub"]
    except Exception: raise HTTPException(401, "Invalid or expired session")
    u = db.get(User, int(uid))
    if not u or not u.is_active: raise HTTPException(401, "Unknown user")
    return u
def need(*roles):
    def dep(u=Depends(current_user)):
        if not u: raise HTTPException(401, "Login required")
        if roles and u.role not in roles and u.role != "admin": raise HTTPException(403, "Your role cannot do this")
        return u
    return dep
def audit(db, u, action, detail): db.add(AuditLog(user_id=u.id if u else None, action=action, detail=detail))

# ---------- Auth ----------
class Reg(BaseModel):
    email: EmailStr; name: str = Field(min_length=2, max_length=120); password: str = Field(min_length=8, max_length=100)
    phone: Optional[str] = None
class Login(BaseModel): email: EmailStr; password: str
def udict(u): return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "phone": u.phone}

@app.post("/api/auth/register")
def register(b: Reg, db: Session = Depends(db_dep)):
    if db.query(User).filter_by(email=b.email.lower()).first(): raise HTTPException(409, "Email already registered")
    u = User(email=b.email.lower(), name=b.name, role="affected", phone=b.phone, pw_hash=hash_pw(b.password)); db.add(u); audit(db, u, "register", {"role": "affected"}); db.commit()
    return udict(u)
@app.post("/api/auth/login")
def login(b: Login, db: Session = Depends(db_dep)):
    u = db.query(User).filter_by(email=b.email.lower()).first()
    if not u or not check_pw(b.password, u.pw_hash): raise HTTPException(401, "Wrong email or password")
    tok = jwt.encode({"sub": str(u.id), "exp": dt.datetime.utcnow() + dt.timedelta(hours=12)}, SECRET, algorithm="HS256")
    audit(db, u, "login", {}); db.commit(); return {"token": tok, "user": udict(u)}
@app.post("/api/auth/logout")
def logout(u=Depends(need())): return {"ok": True}  # stateless JWT: client discards token
@app.get("/api/auth/me")
def me(u=Depends(need())): return udict(u)

# ---------- Needs ledger helpers ----------
def latest_needs(db):
    last = {}
    for r in db.query(NeedHistory).order_by(NeedHistory.id): last[(r.location_id, r.resource)] = r
    return last
def add_need(db, loc_id, res, requirement=None, delta_confirmed=0, reason="", source=""):
    prev = latest_needs(db).get((loc_id, res))
    req = requirement if requirement is not None else (prev.requirement if prev else 0)
    conf = (prev.confirmed if prev else 0) + delta_confirmed
    row = NeedHistory(location_id=loc_id, resource=res, requirement=req, confirmed=conf, remaining=max(0, req - conf), reason=reason, source=source,
                      first_requested_at=prev.first_requested_at if prev else utcnow())
    db.add(row); return row
def supply_of(db, res): return sum(i.available - i.reserved for i in db.query(Inventory).filter_by(resource=res))
def engine_needs(db, res):
    out = []
    for (lid, r), n in latest_needs(db).items():
        if r != res or n.remaining <= 0: continue
        loc = db.get(Location, lid)
        reqs = db.query(ReliefRequest).filter_by(location_id=lid, category=res, verified=True).all()
        out.append({"loc": lid, "name": loc.name, "remaining": n.remaining, "urgency": max([E.URG[q.urgency] for q in reqs] + [1]),
                    "life": any(q.life_threat for q in reqs), "wait_h": round((utcnow() - (n.first_requested_at or n.created_at)).total_seconds() / 3600, 1)})
    return out

# ---------- Requests ----------
class ReqIn(BaseModel):
    request_uid: Optional[str] = None; requester_name: str = Field(min_length=2, max_length=120); phone: Optional[str] = None
    location_id: Optional[int] = None; village_text: Optional[str] = None; lat: Optional[float] = None; lng: Optional[float] = None
    category: str; people: int = Field(gt=0, le=100000); quantity: int = Field(default=0, ge=0); urgency: str; life_threat: bool = False; description: Optional[str] = Field(None, max_length=2000)
def create_request(db, b: ReqIn, user, status="Received"):
    if b.category not in ("water", "food", "medicine", "rescue", "shelter", "medical", "other"): raise HTTPException(422, "Bad category")
    if b.urgency not in E.URG: raise HTTPException(422, "Bad urgency")
    if not (b.location_id or b.village_text): raise HTTPException(422, "Location or village required")
    uid = b.request_uid or "REQ-" + uuid.uuid4().hex[:10].upper()
    ex = db.query(ReliefRequest).filter_by(request_uid=uid).first()
    if ex: return ex, True
    r = ReliefRequest(request_uid=uid, status=status, user_id=user.id if user else None, **b.model_dump(exclude={"request_uid"})); db.add(r); db.flush(); return r, False
def rdict(r, full=False):
    d = {"id": r.id, "request_uid": r.request_uid, "category": r.category, "urgency": r.urgency, "status": r.status, "verified": r.verified,
         "location_id": r.location_id, "village": r.village_text, "people": r.people, "quantity": r.quantity, "life_threat": r.life_threat,
         "created_at": r.created_at.isoformat(), "lat": r.lat, "lng": r.lng, "simulated": r.simulated}
    if full: d.update(requester_name=r.requester_name, phone=r.phone, description=r.description)
    return d
@app.post("/api/requests")
def post_request(b: ReqIn, db: Session = Depends(db_dep), u=Depends(current_user)):
    r, dup = create_request(db, b, u)
    if not dup: audit(db, u, "request.create", {"uid": r.request_uid})
    db.commit(); return {**rdict(r), "duplicate": dup, "message": "Received by relief team server" if not dup else "Already received earlier (duplicate ignored)"}
@app.post("/api/requests/{rid}/evidence")
async def evidence(rid: int, file: UploadFile = File(...), db: Session = Depends(db_dep)):
    r = db.get(ReliefRequest, rid)
    if not r: raise HTTPException(404)
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"): raise HTTPException(415, "Only JPEG/PNG/WebP")
    data = await file.read()
    if len(data) > 3_000_000: raise HTTPException(413, "Max 3 MB")
    os.makedirs("uploads", exist_ok=True); p = f"uploads/{uuid.uuid4().hex}.{file.content_type.split('/')[1]}"; open(p, "wb").write(data); r.evidence_path = p; db.commit(); return {"ok": True}
@app.get("/api/requests")
def list_requests(db: Session = Depends(db_dep), u=Depends(need(*STAFF)), status: Optional[str] = None, category: Optional[str] = None):
    q = db.query(ReliefRequest)
    if status: q = q.filter_by(status=status)
    if category: q = q.filter_by(category=category)
    return [rdict(r, True) for r in q.order_by(ReliefRequest.id.desc())]
@app.get("/api/requests/{ref}")
def get_request(ref: str, db: Session = Depends(db_dep), u=Depends(current_user)):
    r = db.query(ReliefRequest).filter_by(request_uid=ref).first() or (db.get(ReliefRequest, int(ref)) if ref.isdigit() and u and u.role in STAFF else None)
    if not r: raise HTTPException(404, "Request not found")
    return rdict(r, bool(u and u.role in STAFF))
@app.put("/api/requests/{rid}")
def edit_request(rid: int, body: dict, db: Session = Depends(db_dep), u=Depends(need("field_worker", "coordinator"))):
    r = db.get(ReliefRequest, rid)
    if not r: raise HTTPException(404)
    for k in ("status", "urgency", "people", "quantity", "life_threat", "description", "location_id"):
        if k in body: setattr(r, k, body[k])
    audit(db, u, "request.update", {"id": rid, "fields": list(body)}); db.commit(); return rdict(r, True)
@app.post("/api/requests/{rid}/verify")
def verify(rid: int, body: dict = {}, db: Session = Depends(db_dep), u=Depends(need("field_worker", "coordinator"))):
    r = db.get(ReliefRequest, rid)
    if not r: raise HTTPException(404)
    if r.verified: return rdict(r)
    qty = int(body.get("verified_quantity", r.quantity or 0)); dupe = None
    if r.location_id:
        dupe = db.query(ReliefRequest).filter(ReliefRequest.id != r.id, ReliefRequest.verified == True, ReliefRequest.location_id == r.location_id,
                ReliefRequest.category == r.category, ReliefRequest.requester_name == r.requester_name).first()
    if dupe: r.status = "Duplicate"; audit(db, u, "request.duplicate", {"id": rid, "of": dupe.id}); db.commit(); return {**rdict(r), "message": f"Duplicate of request {dupe.request_uid}; not counted"}
    r.verified = True; r.status = "Verified"
    if r.location_id and qty > 0:
        add_need(db, r.location_id, r.category, requirement=(latest_needs(db).get((r.location_id, r.category)).requirement if latest_needs(db).get((r.location_id, r.category)) else 0) + qty,
                 reason=f"Verified request {r.request_uid}", source="verification")
        loc = db.get(Location, r.location_id); loc.last_report_at = utcnow()
    audit(db, u, "request.verify", {"id": rid, "qty": qty}); db.commit(); return rdict(r)

# ---------- Inventory ----------
class InvIn(BaseModel):
    resource: str; name: str; category: Optional[str] = None; available: int = Field(ge=0); unit: str = "units"; reorder_level: int = Field(default=20, ge=0); centre_id: Optional[int] = None
def idict(i, c): return {"id": i.id, "resource": i.resource, "name": i.name, "category": i.category, "available": i.available, "reserved": i.reserved, "unit": i.unit,
                         "reorder_level": i.reorder_level, "centre_id": i.centre_id, "centre": c.name if c else None, "updated_at": i.updated_at.isoformat(), "updated_by": i.updated_by}
@app.get("/api/inventory")
def inv_list(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    cs = {c.id: c for c in db.query(Centre)}; return [idict(i, cs.get(i.centre_id)) for i in db.query(Inventory).order_by(Inventory.id)]
@app.get("/api/inventory/low-stock")
def low_stock(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    cs = {c.id: c for c in db.query(Centre)}; return [idict(i, cs.get(i.centre_id)) for i in db.query(Inventory) if i.available - i.reserved <= i.reorder_level]
@app.post("/api/inventory")
def inv_add(b: InvIn, db: Session = Depends(db_dep), u=Depends(need("inventory"))):
    i = Inventory(**b.model_dump(), updated_by=u.id); db.add(i); audit(db, u, "inventory.create", b.model_dump()); db.commit(); return {"id": i.id}
@app.put("/api/inventory/{iid}")
def inv_update(iid: int, body: dict, db: Session = Depends(db_dep), u=Depends(need("inventory"))):
    i = db.get(Inventory, iid)
    if not i: raise HTTPException(404)
    before = i.available
    if "delta" in body: i.available += int(body["delta"])  # +incoming / -outgoing
    for k in ("name", "category", "available", "unit", "reorder_level"):
        if k in body: setattr(i, k, body[k])
    if i.available < i.reserved: raise HTTPException(409, "Stock cannot fall below quantity already reserved for approved allocations")
    if i.available < 0: raise HTTPException(409, "Stock cannot be negative")
    i.updated_by = u.id; audit(db, u, "inventory.update", {"id": iid, "before": before, "after": i.available}); db.commit(); return {"ok": True}
@app.delete("/api/inventory/{iid}")
def inv_del(iid: int, db: Session = Depends(db_dep), u=Depends(need("admin"))):
    i = db.get(Inventory, iid)
    if not i: raise HTTPException(404)
    if i.reserved: raise HTTPException(409, "Has reserved stock")
    audit(db, u, "inventory.delete", {"id": iid}); db.delete(i); db.commit(); return {"ok": True}

# ---------- Continuity ----------
@app.get("/api/continuity/needs")
def c_needs(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    out = []
    for (lid, res), n in latest_needs(db).items():
        loc = db.get(Location, lid); rounds = db.query(NeedHistory).filter(NeedHistory.location_id == lid, NeedHistory.resource == res, NeedHistory.remaining > 0).count()
        wait = round((utcnow() - (n.first_requested_at or n.created_at)).total_seconds() / 3600, 1)
        out.append({"location_id": lid, "village": loc.name, "resource": res, "requirement": n.requirement, "confirmed": n.confirmed, "remaining": n.remaining,
                    "wait_hours": wait, "last_updated": n.created_at.isoformat(), "repeatedly_underserved": n.remaining > 0 and rounds >= 3, "status": "Verified" if n.requirement else "Unknown"})
    out.sort(key=lambda x: -x["remaining"]); [x.update(rank=i + 1) for i, x in enumerate(out)]; return out
@app.get("/api/continuity/history")
def c_hist(location_id: Optional[int] = None, db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    q = db.query(NeedHistory)
    if location_id: q = q.filter_by(location_id=location_id)
    names = {l.id: l.name for l in db.query(Location)}
    return [{"id": h.id, "village": names.get(h.location_id), "resource": h.resource, "requirement": h.requirement, "confirmed": h.confirmed, "remaining": h.remaining,
             "reason": h.reason, "at": h.created_at.isoformat()} for h in q.order_by(NeedHistory.id)]
@app.get("/api/continuity/locations")
def c_locs(db: Session = Depends(db_dep), u=Depends(current_user)):
    return [{"id": l.id, "name": l.name, "lat": l.lat, "lng": l.lng, "comm_status": l.comm_status, "road_blocked": l.road_blocked,
             "last_report_at": l.last_report_at.isoformat() if l.last_report_at else None} for l in db.query(Location)]

# ---------- Conflicts ----------
def analyze_conflict(db, centre_id, res):
    reps = db.query(FieldReport).filter_by(kind="stock", centre_id=centre_id, resource=res).order_by(FieldReport.id).all()
    byrep = {}; [byrep.__setitem__(r.reporter_id, r) for r in reps]; reps = list(byrep.values())
    if len({r.reported_qty for r in reps}) < 2: return None
    qs = sorted({r.reported_qty for r in reps}); inv = db.query(Inventory).filter_by(centre_id=centre_id, resource=res).first(); recorded = inv.available if inv else 0
    base_supply = supply_of(db, res) - (recorded - (inv.reserved if inv else 0)) ; needs = engine_needs(db, res); results = {}
    for q in qs: results[q] = E.run("balanced", needs, max(0, base_supply + q - (inv.reserved if inv else 0)))
    lo, hi = results[qs[0]], results[qs[-1]]; dep = E.diff(lo, hi); names = {u.id: u.name for u in db.query(User)}
    return {"centre_id": centre_id, "resource": res, "difference": qs[-1] - qs[0], "recorded_stock": recorded,
            "reports": [{"id": r.id, "qty": r.reported_qty, "reporter": names.get(r.reporter_id), "source": r.source, "verified": r.verified, "at": r.reported_at.isoformat()} for r in reps],
            "allocation_if_low": lo, "allocation_if_high": hi, "decisions_depending_on_dispute": dep,
            "priority": "HIGH" if dep else "LOW",
            "recommendation": "Verify physically before approving any plan." + (" Allocation to " + ", ".join(d["name"] for d in dep) + " depends on this disputed quantity." if dep else " Allocation is unchanged under either figure, but verify when possible."),
            "note": "ASHRAYA does not decide which report is correct."}
@app.get("/api/conflicts")
def conflicts(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    pairs = {(r.centre_id, r.resource) for r in db.query(FieldReport).filter_by(kind="stock")}
    return [a for a in (analyze_conflict(db, c, r) for c, r in pairs) if a]
class ConfIn(BaseModel): centre_id: int; resource: str
@app.post("/api/conflicts/analyze")
def conflicts_analyze(b: ConfIn, db: Session = Depends(db_dep), u=Depends(need(*STAFF))): return analyze_conflict(db, b.centre_id, b.resource) or {"message": "No conflicting reports for this centre/resource"}
@app.post("/api/field-reports")
def field_report(body: dict, db: Session = Depends(db_dep), u=Depends(need("field_worker"))):
    f = FieldReport(kind=body.get("kind", "stock"), centre_id=body.get("centre_id"), location_id=body.get("location_id"), resource=body.get("resource"), reported_qty=body.get("reported_qty"),
                    note=body.get("note"), source=body.get("source", "field visit"), reporter_id=u.id)
    db.add(f)
    if f.location_id: db.get(Location, f.location_id).last_report_at = utcnow()
    audit(db, u, "field_report", body); db.commit(); return {"id": f.id}

# ---------- Silent villages / follow-ups ----------
@app.get("/api/follow-ups")
def followups(hours: Optional[float] = None, db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    th = hours or SILENT_HOURS; needs = latest_needs(db); silent = []
    for l in db.query(Location):
        rem = sum(n.remaining for (lid, _), n in needs.items() if lid == l.id)
        gap = (utcnow() - l.last_report_at).total_seconds() / 3600 if l.last_report_at else None
        if rem > 0 and (gap is None or gap > th):
            silent.append({"location_id": l.id, "village": l.name, "hours_silent": round(gap, 1) if gap else None, "outstanding": rem, "threshold_hours": th,
                           "reason": f"Outstanding needs ({rem} units) and no field update for {round(gap,1) if gap else 'unknown'}h (threshold {th}h). Silence is NOT proof of an emergency; reassess before acting."})
    recs = [{"id": f.id, "location_id": f.location_id, "village": db.get(Location, f.location_id).name, "status": f.status, "worker_id": f.worker_id, "notes": f.notes, "reason": f.reason} for f in db.query(FollowUp).order_by(FollowUp.id.desc())]
    return {"silent": silent, "records": recs, "threshold_hours": th}
@app.post("/api/follow-ups")
def fu_create(body: dict, db: Session = Depends(db_dep), u=Depends(need("coordinator"))):
    f = FollowUp(location_id=body["location_id"], reason=body.get("reason"), worker_id=body.get("worker_id"), status="Field worker assigned" if body.get("worker_id") else "Needs reassessment")
    db.add(f); audit(db, u, "followup.create", body); db.commit(); return {"id": f.id}
@app.put("/api/follow-ups/{fid}")
def fu_update(fid: int, body: dict, db: Session = Depends(db_dep), u=Depends(need("coordinator", "field_worker"))):
    f = db.get(FollowUp, fid)
    if not f: raise HTTPException(404)
    for k in ("status", "worker_id", "notes"):
        if k in body: setattr(f, k, body[k])
    if f.status == "Updated information received": db.get(Location, f.location_id).last_report_at = utcnow()
    audit(db, u, "followup.update", body); db.commit(); return {"ok": True}

# ---------- Simulation ----------
class SimIn(BaseModel): resource: str = "water"; strategy: str = "balanced"; type: str; location_id: Optional[int] = None; centre_id: Optional[int] = None; pct: float = 20; qty: Optional[int] = None
@app.post("/api/simulation/run")
def sim_run(b: SimIn, db: Session = Depends(db_dep), u=Depends(need("coordinator"))):
    needs = engine_needs(db, b.resource); supply = supply_of(db, b.resource); n2 = [dict(n) for n in needs]; s2, cap, blocked, held, why = supply, None, set(), set(), ""
    if b.type == "supply_cut": s2 = int(supply * (1 - b.pct / 100)); why = f"Available supply reduced by {b.pct:g}% ({supply} -> {s2})."
    elif b.type == "demand_up":
        for n in n2:
            if n["loc"] == b.location_id: n["remaining"] = int(n["remaining"] * (1 + b.pct / 100)); why = f"Demand in {n['name']} raised by {b.pct:g}%."
    elif b.type == "road_block": blocked = {b.location_id}; why = "Road to the selected village is blocked, so it cannot receive supplies in this plan."
    elif b.type == "capacity_cut": cap = int(supply * (1 - b.pct / 100)); why = f"Delivery capacity reduced by {b.pct:g}% (max {cap} units can move)."
    elif b.type == "delay": held = {b.location_id}; why = "Delivery to the selected village is delayed; it is not counted as received."
    elif b.type == "disputed_qty":
        inv = db.query(Inventory).filter_by(centre_id=b.centre_id, resource=b.resource).first()
        if not inv or b.qty is None: raise HTTPException(422, "centre_id and qty required")
        s2 = supply - inv.available + b.qty; why = f"Stock at the selected centre assumed to be {b.qty} instead of recorded {inv.available}."
    else: raise HTTPException(422, "Unknown scenario type")
    orig = E.run(b.strategy, needs, supply); mod = E.run(b.strategy, n2, s2, cap, blocked, held); ch = E.diff(orig, mod)
    res = {"label": "SIMULATED - not an actual disaster outcome", "original": orig, "modified": mod, "changes": ch,
           "explanation": why + (" Changes: " + "; ".join(f"{c['name']} {c['before']}->{c['after']}" for c in ch) if ch else " No allocation changed under this scenario."),
           "critical_unmet": [r for r in mod["rows"] if r["life"] and r["left"] > 0]}
    p = AllocationPlan(strategy=b.strategy, resource=b.resource, is_simulation=True, status="simulated", scenario=b.model_dump(), result=res, created_by=u.id); db.add(p); db.commit()
    return {"id": p.id, **res}
@app.get("/api/simulation/compare")
def sim_compare(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    return [{"id": p.id, "scenario": p.scenario, "unmet": p.result["modified"]["unmet"] if p.result and "modified" in p.result else None, "at": p.created_at.isoformat()}
            for p in db.query(AllocationPlan).filter(AllocationPlan.is_simulation == True, AllocationPlan.scenario != None).order_by(AllocationPlan.id.desc()).limit(10)]
@app.get("/api/simulation/{sid}")
def sim_get(sid: int, db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    p = db.get(AllocationPlan, sid)
    if not p: raise HTTPException(404)
    return {"id": p.id, **(p.result or {})}

# ---------- Allocation ----------
@app.post("/api/allocations/simulate")
def alloc_sim(body: dict = {}, db: Session = Depends(db_dep), u=Depends(need("coordinator"))):
    res = body.get("resource", "water"); needs = engine_needs(db, res); supply = supply_of(db, res); out = []
    for s in E.STRATS:
        r = E.run(s, needs, supply); p = AllocationPlan(strategy=s, resource=res, is_simulation=True, status="simulated", result=r, created_by=u.id); db.add(p); db.flush(); out.append({"plan_id": p.id, **r})
    db.commit(); return {"resource": res, "supply": supply, "plans": out}
@app.post("/api/allocations/{pid}/approve")
def alloc_approve(pid: int, db: Session = Depends(db_dep), u=Depends(need("coordinator"))):
    src = db.get(AllocationPlan, pid)
    if not src or not src.is_simulation or src.status != "simulated": raise HTTPException(409, "Only an unapproved simulated plan can be approved")
    res = src.resource; rows = [r for r in src.result["rows"] if r["alloc"] > 0]
    if sum(r["alloc"] for r in rows) > supply_of(db, res): raise HTTPException(409, "Plan exceeds currently available stock; re-run the comparison")
    plan = AllocationPlan(strategy=src.strategy, resource=res, is_simulation=False, status="approved", result=src.result, created_by=src.created_by, approved_by=u.id, source_plan_id=src.id); db.add(plan); db.flush()
    inv = db.query(Inventory).filter_by(resource=res).order_by(Inventory.available.desc()).all(); made = []
    for r in rows:
        left = r["alloc"]; db.add(AllocationItem(plan_id=plan.id, location_id=r["loc"], resource=res, qty=left))
        for i in inv:
            free = i.available - i.reserved
            if left <= 0: break
            take = min(free, left)
            if take <= 0: continue
            i.reserved += take; left -= take; d = Delivery(plan_id=plan.id, location_id=r["loc"], centre_id=i.centre_id, inventory_id=i.id, resource=res, qty=take, status="Approved"); db.add(d); made.append(d)
        if left > 0: raise HTTPException(409, "Insufficient stock while reserving")  # transaction rolls back
        for q in db.query(ReliefRequest).filter_by(location_id=r["loc"], category=res, verified=True, status="Verified"): q.status = "Allocated"
    src.status = "approved"; audit(db, u, "allocation.approve", {"plan": plan.id, "source": src.id, "strategy": src.strategy}); db.commit()
    return {"approved_plan_id": plan.id, "deliveries_created": len(made), "note": "Stock reserved. Needs are NOT reduced until deliveries are confirmed."}

# ---------- Deliveries ----------
def ddict(d, names, cn): return {"id": d.id, "plan_id": d.plan_id, "village": names.get(d.location_id), "location_id": d.location_id, "centre": cn.get(d.centre_id), "resource": d.resource, "qty": d.qty,
                                 "delivered_qty": d.delivered_qty, "status": d.status, "worker_id": d.worker_id, "note": d.note}
@app.get("/api/deliveries")
def deliveries(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    names = {l.id: l.name for l in db.query(Location)}; cn = {c.id: c.name for c in db.query(Centre)}; return [ddict(d, names, cn) for d in db.query(Delivery).order_by(Delivery.id.desc())]
@app.post("/api/deliveries")
def delivery_create(body: dict, db: Session = Depends(db_dep), u=Depends(need("coordinator", "inventory"))):
    i = db.get(Inventory, body["inventory_id"])
    if not i or i.available - i.reserved < int(body["qty"]): raise HTTPException(409, "Not enough unreserved stock")
    i.reserved += int(body["qty"]); d = Delivery(location_id=body["location_id"], centre_id=i.centre_id, inventory_id=i.id, resource=i.resource, qty=int(body["qty"]), status="Pending", worker_id=body.get("worker_id"))
    db.add(d); audit(db, u, "delivery.create", body); db.commit(); return {"id": d.id}
@app.post("/api/deliveries/{did}/status")
def delivery_status(did: int, body: dict, db: Session = Depends(db_dep), u=Depends(need("coordinator", "inventory", "field_worker"))):
    d = db.get(Delivery, did); st = body.get("status")
    if not d or st not in ("Approved", "Dispatched", "In Transit", "Failed"): raise HTTPException(422, "Bad request")
    if d.status in ("Confirmed", "Partially Delivered"): raise HTTPException(409, "Already completed")
    if st == "Failed" and d.inventory_id:  # release reservation; no need reduction
        i = db.get(Inventory, d.inventory_id); i.reserved = max(0, i.reserved - d.qty)
    d.status = st; d.note = body.get("note", d.note); d.worker_id = body.get("worker_id", d.worker_id)
    if st == "Dispatched":
        for q in db.query(ReliefRequest).filter_by(location_id=d.location_id, category=d.resource, status="Allocated"): q.status = "Dispatched"
    audit(db, u, "delivery.status", {"id": did, "status": st}); db.commit(); return {"ok": True}
@app.post("/api/deliveries/{did}/confirm")
def delivery_confirm(did: int, body: dict = {}, db: Session = Depends(db_dep), u=Depends(need("field_worker", "coordinator", "inventory"))):
    d = db.get(Delivery, did)
    if not d: raise HTTPException(404)
    if d.status in ("Confirmed", "Partially Delivered"): return {"ok": True, "message": "Already confirmed (no double counting)"}
    got = int(body.get("delivered_qty", d.qty))
    if got < 0 or got > d.qty: raise HTTPException(422, "Delivered quantity must be between 0 and the dispatched quantity")
    d.delivered_qty = got; d.status = "Confirmed" if got == d.qty else "Partially Delivered"; d.confirmed_at = utcnow()
    if d.inventory_id:
        i = db.get(Inventory, d.inventory_id); i.reserved = max(0, i.reserved - d.qty); i.available = max(i.reserved, i.available - got)
    n = add_need(db, d.location_id, d.resource, delta_confirmed=got, reason=f"Delivery #{d.id} confirmed ({got}/{d.qty})", source="delivery")
    db.get(Location, d.location_id).last_report_at = utcnow()
    for q in db.query(ReliefRequest).filter_by(location_id=d.location_id, category=d.resource, verified=True).filter(ReliefRequest.status.in_(("Dispatched", "Allocated", "Delivered"))):
        q.status = "Confirmed" if n.remaining == 0 else "Delivered"
    audit(db, u, "delivery.confirm", {"id": did, "got": got, "remaining": n.remaining}); db.commit(); return {"ok": True, "status": d.status, "remaining_need": n.remaining}

# ---------- Sync ----------
class SyncItem(BaseModel): idem_key: str = Field(min_length=8, max_length=80); payload: ReqIn
class SyncIn(BaseModel): items: list[SyncItem]
@app.post("/api/sync/requests")
def sync(b: SyncIn, db: Session = Depends(db_dep), u=Depends(current_user)):
    acks = []
    for it in b.items:
        prev = db.query(SyncQueue).filter_by(idem_key=it.idem_key).first()
        if prev: acks.append({"idem_key": it.idem_key, "status": "duplicate", "server_request_id": prev.request_id, "ack_at": prev.ack_at.isoformat()}); continue
        it.payload.request_uid = it.payload.request_uid or it.idem_key
        r, dup = create_request(db, it.payload, u); db.add(SyncQueue(idem_key=it.idem_key, payload=it.payload.model_dump(), request_id=r.id, user_id=u.id if u else None)); db.flush()
        acks.append({"idem_key": it.idem_key, "status": "duplicate" if dup else "acknowledged", "server_request_id": r.id, "request_uid": r.request_uid, "ack_at": utcnow().isoformat()})
    db.commit(); return {"acks": acks}
@app.get("/api/sync/status")
def sync_status(db: Session = Depends(db_dep)):
    last = db.query(func.max(SyncQueue.ack_at)).scalar(); return {"server_time": utcnow().isoformat(), "synced_total": db.query(SyncQueue).count(), "last_ack": last.isoformat() if last else None}

# ---------- Dashboard + analytics ----------
@app.get("/api/dashboard")
def dashboard(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    needs = latest_needs(db); reqs = db.query(ReliefRequest).all(); fu = followups(None, db, u)
    cat, urg = {}, {}
    for r in reqs: cat[r.category] = cat.get(r.category, 0) + 1; urg[r.urgency] = urg.get(r.urgency, 0) + 1
    names = {l.id: l.name for l in db.query(Location)}
    d = db.query(Delivery).all()
    return {"demo_data_notice": "Seeded fictional flood scenario (SIMULATED)", "cards": {"events": db.query(DisasterEvent).count(), "requests": len(reqs), "verified": sum(r.verified for r in reqs),
            "critical": sum(1 for r in reqs if r.urgency == "critical" or r.life_threat), "available_supply": sum(i.available - i.reserved for i in db.query(Inventory)),
            "outstanding_needs": sum(n.remaining for n in needs.values()), "pending_deliveries": sum(1 for x in d if x.status in ("Pending", "Approved", "Dispatched", "In Transit")),
            "villages_followup": len(fu["silent"])},
            "by_category": [{"name": k, "value": v} for k, v in cat.items()], "by_urgency": [{"name": k, "value": v} for k, v in urg.items()],
            "outstanding_by_village": [{"name": names[l], "remaining": n.remaining, "confirmed": n.confirmed} for (l, _), n in needs.items()],
            "supply": [{"name": f"{i.name}", "available": i.available - i.reserved, "reserved": i.reserved} for i in db.query(Inventory)],
            "delivery_status": [{"name": s, "value": sum(1 for x in d if x.status == s)} for s in sorted({x.status for x in d})],
            "need_trend": [{"at": h.created_at.strftime("%d %b %H:%M"), "village": names.get(h.location_id), "remaining": h.remaining} for h in db.query(NeedHistory).order_by(NeedHistory.id)],
            "conflict_stats": {"open_conflicts": len(conflicts(db, u)), "silent_villages": len(fu["silent"])}}
@app.get("/api/map")
def map_data(db: Session = Depends(db_dep), u=Depends(need(*STAFF))):
    needs = latest_needs(db)
    return {"villages": [{"id": l.id, "name": l.name, "lat": l.lat, "lng": l.lng, "blocked": l.road_blocked, "remaining": sum(n.remaining for (i, _), n in needs.items() if i == l.id)} for l in db.query(Location)],
            "centres": [{"id": c.id, "name": c.name, "lat": c.lat, "lng": c.lng} for c in db.query(Centre)],
            "requests": [rdict(r) for r in db.query(ReliefRequest) if r.lat]}
@app.get("/api/users")
def users(db: Session = Depends(db_dep), u=Depends(need("admin"))): return [udict(x) for x in db.query(User)]
@app.get("/api/audit")
def audit_list(db: Session = Depends(db_dep), u=Depends(need("admin"))): return [{"id": a.id, "action": a.action, "user": a.user_id, "detail": a.detail, "at": a.created_at.isoformat()} for a in db.query(AuditLog).order_by(AuditLog.id.desc()).limit(200)]
