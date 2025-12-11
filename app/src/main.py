from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, HttpUrl
from typing import Optional, List
from datetime import datetime
from threading import Thread
from .worker import run_check_loop
from .state import fake_services, checks, save_services
from urllib.parse import quote_plus

app = FastAPI()

# Temporary in-memory storage
SERVICES = {}
CHECKS = []

class ServiceCreate(BaseModel):
    name: str
    url: HttpUrl
    expected_status_code: int = 200
    check_interval_seconds: int = 60
    enabled: bool = True

class Service(ServiceCreate):
    id: str
    created_at: datetime

class CheckResult(BaseModel):
    service_id: str
    timestamp: datetime
    status: str
    http_status_code: Optional[int] = None
    latency_ms: Optional[float] = None
    error_message: Optional[str] = None

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/services")
def list_services():
    return fake_services



class Service(BaseModel):
    name: str
    url: str

@app.post("/services")
def create_service(service: Service):
    fake_services.append(service.dict())
    save_services(fake_services)
    return service

@app.delete("/services/{service_name}")
def delete_service(service_name: str):
    global fake_services
    filtered = [s for s in fake_services if s.get("name") != service_name]
    if len(filtered) == len(fake_services):
        raise HTTPException(status_code=404, detail="Service not found")
    fake_services = filtered
    save_services(fake_services)
    return {"detail": f"Service '{service_name}' deleted"}


@app.post("/services", response_model=Service)
def create_service(service: ServiceCreate):
    new_id = str(len(SERVICES) + 1)
    svc = Service(id=new_id, created_at=datetime.utcnow(), **service.dict())
    SERVICES[new_id] = svc
    return svc

@app.get("/services", response_model=List[Service])
def list_services():
    return list(SERVICES.values())

@app.get("/services/{service_id}", response_model=Service)
def get_service(service_id: str):
    svc = SERVICES.get(service_id)
    if not svc:
        raise HTTPException(status_code=404, detail="Service not found")
    return svc

@app.on_event("startup")
def start_worker():
    t = Thread(target=run_check_loop, daemon=True)
    t.start()

@app.get("/checks")
def list_checks(limit: int = 50):
    return checks[-limit:]

@app.get("/services/{service_name}/checks")
def list_checks_for_service(service_name: str, limit: int = 50):
    service_checks = [c for c in checks if c.get("service") == service_name]
    return service_checks[-limit:]

@app.get("/status", response_class=HTMLResponse)
def status_page():
    # latest check + stats per service
    latest_by_service = {}
    stats = {}  # service -> {"total": int, "up": int}

    for c in checks:
        svc = c.get("service")
        ts = c.get("timestamp")
        if not svc or not ts:
            continue

        # track latest check
        if svc not in latest_by_service or ts > latest_by_service[svc]["timestamp"]:
            latest_by_service[svc] = c

        # track stats
        if svc not in stats:
            stats[svc] = {"total": 0, "up": 0}
        stats[svc]["total"] += 1
        if c.get("up"):
            stats[svc]["up"] += 1

    # build rows, sorted by service name
    rows = ""
    HISTORY_LEN = 10  # how many recent checks to show in the "chart"

    for name in sorted(latest_by_service.keys()):
        c = latest_by_service[name]
        s = stats.get(name, {"total": 0, "up": 0})

        total = s["total"]
        up_count = s["up"]
        uptime_percent = (up_count / total * 100) if total > 0 else 0.0

        is_up = c.get("up")
        status_text = "UP" if is_up else "DOWN"
        row_style = 'style="background-color:#e8f5e9;"' if is_up else 'style="background-color:#ffebee;"'
        latency = c.get("latency_ms")
        latency_text = f"{round(latency, 2)}" if latency is not None else "-"

        # tiny history "chart" using last N checks for this service
        service_checks = [ck for ck in checks if ck.get("service") == name][-HISTORY_LEN:]
        history_blocks = []
        for ck in service_checks:
            if ck.get("up"):
                history_blocks.append("🟩")
            else:
                history_blocks.append("🟥")
        history_text = "".join(history_blocks) if history_blocks else "-"

        # link to JSON details
        svc_encoded = quote_plus(name)
        details_url = f"/services/{svc_encoded}/checks?limit=50"

        rows += f"""
        <tr {row_style}>
            <td>{name}</td>
            <td><a href="{c.get('url')}" target="_blank">{c.get('url')}</a></td>
            <td>{c.get('status_code')}</td>
            <td>{latency_text}</td>
            <td>{status_text}</td>
            <td>{uptime_percent:.1f}%</td>
            <td>{c.get('timestamp')}</td>
            <td>{history_text}</td>
            <td><a href="{details_url}" target="_blank">Details</a></td>
        </tr>
        """

    html = f"""
    <!DOCTYPE html>
    <html>
      <head>
        <meta charset="utf-8" />
        <title>Uptime Monitor Status</title>
        <meta http-equiv="refresh" content="10" />
        <link rel="stylesheet" href="https://unpkg.com/@picocss/pico@2/css/pico.min.css">
        <style>
          body {{
            padding: 1.5rem;
          }}
          table {{
            width: 100%;
          }}
          td, th {{
            white-space: nowrap;
          }}
        </style>
      </head>
      <body>
        <main class="container">
          <h1>Service Status</h1>
          <p>Auto-refreshes every 10 seconds.</p>
          <table role="grid">
            <thead>
              <tr>
                <th>Name</th>
                <th>URL</th>
                <th>Status Code</th>
                <th>Latency (ms)</th>
                <th>Status</th>
                <th>Uptime</th>
                <th>Last Check</th>
                <th>History (last {HISTORY_LEN})</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {rows}
            </tbody>
          </table>
        </main>
      </body>
    </html>
    """

    return html

