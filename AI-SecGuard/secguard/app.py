import os
import ipaddress
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from . import db
from .schema import AssetCreate, Evidence, DemoScan, FindingState
from .fixtures import sample
from .ai import analyze

STATIC=Path(__file__).resolve().parents[1]/"static"
@asynccontextmanager
async def lifespan(app):
    db.init()
    yield
app=FastAPI(title="AI-SecGuard",version="0.1.0",lifespan=lifespan,docs_url=None,redoc_url=None)

@app.middleware("http")
async def local_guard(request:Request,call_next):
    # Loopback-only prototype, not an authentication substitute for multi-user deployments.
    try:client_ok=request.client is not None and ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:client_ok=False
    host=request.headers.get("host","")
    host_ok=host.split(":")[0] in {"localhost","127.0.0.1"} and (":" not in host or host.split(":",1)[1].isdigit())
    if not client_ok or not host_ok:
        return JSONResponse({"detail":"로컬 접속만 허용합니다."},status_code=403)
    if request.method not in ("GET","HEAD","OPTIONS"):
        origin=request.headers.get("origin")
        if (origin is not None and origin!=f"http://{host}") or request.headers.get("x-secguard")!="local":
            return JSONResponse({"detail":"허용되지 않은 요청입니다."},status_code=403)
        length=request.headers.get("content-length")
        if length is None or not length.isdigit() or int(length)>65536:
            return JSONResponse({"detail":"요청 크기 제한은 64KB입니다."},status_code=413)
    response=await call_next(request)
    response.headers["Content-Security-Policy"]="default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["Cache-Control"]="no-store"
    return response

@app.exception_handler(RequestValidationError)
async def invalid(request,exc):
    return JSONResponse({"detail":"입력 형식이 올바르지 않습니다. 입력 필드와 evidence JSON 스키마를 확인하세요."},status_code=422)

@app.get("/")
def index():return FileResponse(STATIC/"index.html")
@app.get("/app.js")
def js():return FileResponse(STATIC/"app.js",media_type="text/javascript")
@app.get("/style.css")
def css():return FileResponse(STATIC/"style.css",media_type="text/css")
@app.get("/api/health")
def health():return {"status":"ok","ai_configured":bool(os.environ.get("SECGUARD_OLLAMA_MODEL"))}
@app.get("/api/dashboard")
def dashboard():
    with db.connect() as conn:
        assets=db.get_assets(conn)
        scans=db.get_scans(conn)
        current=[db.get_detail(conn,a["scan_id"]) for a in assets if a["scan_id"] is not None]
    return {"assets":assets,"scans":scans,"latest":current,"ai_configured":bool(os.environ.get("SECGUARD_OLLAMA_MODEL"))}

@app.post("/api/assets",status_code=201)
def create_asset(asset:AssetCreate):
    name=asset.name.strip()
    if not name:raise HTTPException(422,"자산 이름을 입력하세요.")
    with db.connect() as conn:
        aid=conn.execute("INSERT INTO assets(name,address,kind,created_at) VALUES(?,?,?,?)",(name,asset.address.strip(),asset.kind,db.now())).lastrowid
    return {"id":aid}
@app.delete("/api/assets/{aid}")
def delete_asset(aid:int):
    with db.connect() as conn:
        if not conn.execute("DELETE FROM assets WHERE id=?",(aid,)).rowcount:raise HTTPException(404,"자산을 찾을 수 없습니다.")
    return {"deleted":aid}
def asset_kind(conn,aid,expected):
    row=conn.execute("SELECT kind FROM assets WHERE id=?",(aid,)).fetchone()
    if not row:raise HTTPException(404,"자산을 찾을 수 없습니다.")
    if row["kind"]!=expected:raise HTTPException(400,"시연/실제 수집 자산의 유형이 일치하지 않습니다.")
@app.post("/api/assets/{aid}/demo-scan",status_code=201)
def demo_scan(aid:int,body:DemoScan):
    with db.connect() as conn:
        asset_kind(conn,aid,"demo")
        sid=db.scan_insert(conn,aid,"demo:"+body.scenario,sample(body.scenario))
    return {"id":sid}
@app.post("/api/assets/{aid}/import",status_code=201)
def import_scan(aid:int,evidence:Evidence):
    with db.connect() as conn:
        asset_kind(conn,aid,"linux")
        sid=db.scan_insert(conn,aid,"collected",evidence.model_dump())
    return {"id":sid}
@app.get("/api/scans/{sid}")
def detail(sid:int):
    with db.connect() as conn:report=db.get_detail(conn,sid)
    if not report:raise HTTPException(404,"점검을 찾을 수 없습니다.")
    return report
@app.patch("/api/scans/{sid}/findings/{rid}")
def update_state(sid:int,rid:str,body:FindingState):
    with db.connect() as conn:
        changed=conn.execute("UPDATE findings SET state=? WHERE scan_id=? AND rule_id=? AND status='fail'",(body.state,sid,rid)).rowcount
    if not changed:raise HTTPException(404,"취약 판정 항목을 찾을 수 없습니다.")
    return {"state":body.state}
@app.post("/api/scans/{sid}/ai")
def ai(sid:int):
    report=detail(sid)
    try:return analyze(report)
    except ValueError as exc:raise HTTPException(400,str(exc))
    except RuntimeError as exc:raise HTTPException(502,str(exc))
