import time
from datetime import datetime
import httpx
from .state import fake_services, checks

def run_check_loop():
    while True:
        for service in fake_services:
            url = service["url"]
            name = service["name"]
            started = datetime.utcnow()
            result = {
                "service": name,
                "url": url,
                "timestamp": started.isoformat() + "Z",
            }
            try:
                resp = httpx.get(url, timeout=5.0)
                latency = (datetime.utcnow() - started).total_seconds() * 1000
                result["status_code"] = resp.status_code
                result["latency_ms"] = latency
                result["up"] = (resp.status_code == 200)
            except Exception as e:
                result["status_code"] = None
                result["latency_ms"] = None
                result["up"] = False
                result["error"] = str(e)

            checks.append(result)

        time.sleep(10)

