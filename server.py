"""Loopback-only report viewer. MySQL persists runs, and duplicate keys share the same run."""

import json
import os
import re
from contextlib import closing
from pathlib import Path
from threading import BoundedSemaphore
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, ConfigDict, Field

from engine import VERSIONS, build

ROOT = Path(__file__).resolve().parent
HISTORY = ROOT / "evidence" / "report.json"
app = FastAPI(title="Rotation Check", version="1.0")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
CAPACITY = BoundedSemaphore(2)


def connect():
    import mysql.connector

    return mysql.connector.connect(
        user=os.environ["RC_USER"],
        password=os.environ["RC_PASSWORD"],
        host="127.0.0.1",
        port=int(os.getenv("RC_PORT", "3306")),
        database=os.environ["RC_DATABASE"],
        connection_timeout=5,
        charset="utf8mb4",
        use_pure=True,
    )


def execute(sql, params=(), one=False, all_rows=False):
    with closing(connect()) as cn, closing(cn.cursor(dictionary=True)) as cur:
        cur.execute(sql, params)
        result = cur.fetchone() if one else cur.fetchall() if all_rows else cur.rowcount
        cn.commit()
        return result


def init():
    execute("""CREATE TABLE IF NOT EXISTS rotation_runs (
        id CHAR(32) CHARACTER SET ascii PRIMARY KEY,
        idem VARCHAR(80) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
        version VARCHAR(16) NOT NULL,
        repeats TINYINT NOT NULL,
        state ENUM('running','done','error') NOT NULL,
        created_at TIMESTAMP(6) DEFAULT CURRENT_TIMESTAMP(6),
        finished_at TIMESTAMP(6) NULL,
        failed SMALLINT NULL,
        result JSON NULL,
        error_text VARCHAR(140) NULL,
        INDEX by_time (created_at, id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")


def render(offline=False):
    data = HISTORY.read_text(encoding="utf8").replace("<", "\\u003c")
    return (
        (ROOT / "viewer.html")
        .read_text(encoding="utf8")
        .replace("__STYLE__", (ROOT / "web/style.css").read_text(encoding="utf8"))
        .replace("__TEXT__", (ROOT / "web/labels.js").read_text(encoding="utf8"))
        .replace("__SCRIPT__", (ROOT / "web/viewer.js").read_text(encoding="utf8"))
        .replace("__MATRIX__", data)
        .replace("__OFFLINE__", str(offline).lower())
    )


@app.get("/", response_class=HTMLResponse)
def index():
    return render(not os.environ.get("RC_DATABASE"))


class RequestRun(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str
    repeats: int = Field(default=1, ge=1, le=3, strict=True)


def run_job(job, version, repeats):
    try:
        result = build(version, repeats)
        execute(
            """UPDATE rotation_runs SET state='done', result=%s, failed=%s, finished_at=NOW(6)
            WHERE id=%s AND state='running'""",
            (json.dumps(result, ensure_ascii=False), result["failed"], job),
        )
    except Exception as exc:  # noqa: BLE001 - mark background task failures for clients
        execute(
            "UPDATE rotation_runs SET state='error', error_text=%s,finished_at=NOW(6) WHERE id=%s",
            (type(exc).__name__, job),
        )
    finally:
        CAPACITY.release()


def check_db():
    if not os.environ.get("RC_DATABASE"):
        raise HTTPException(
            503, "Run history is disabled. Configure a local MySQL schema first."
        )


def existing(key, req):
    hit = execute(
        "SELECT id,version,repeats,state FROM rotation_runs WHERE idem=%s",
        (key,),
        one=True,
    )
    if hit and (hit["version"] != req.version or hit["repeats"] != req.repeats):
        raise HTTPException(409, "Idempotency key belongs to another request")
    return hit


@app.post("/api/runs", status_code=202)
def submit(
    req: RequestRun,
    tasks: BackgroundTasks,
    idempotency_key: str = Header(min_length=8, max_length=80),
):
    if req.version not in VERSIONS or not re.fullmatch(
        r"[A-Za-z0-9_-]+", idempotency_key
    ):
        raise HTTPException(422, "Unsupported version or key")
    check_db()
    import mysql.connector

    hit = existing(idempotency_key, req)
    if hit:
        return hit
    if not CAPACITY.acquire(blocking=False):
        raise HTTPException(429, "Two local replays are in progress")
    job = uuid4().hex
    try:
        execute(
            "INSERT INTO rotation_runs (id,idem,version,repeats,state) VALUES(%s,%s,%s,%s,'running')",
            (job, idempotency_key, req.version, req.repeats),
        )
    except mysql.connector.IntegrityError:
        CAPACITY.release()
        hit = existing(idempotency_key, req)
        if not hit:
            raise
        return hit
    except Exception:
        CAPACITY.release()
        raise
    tasks.add_task(run_job, job, req.version, req.repeats)
    return {
        "id": job,
        "state": "running",
        "version": req.version,
        "repeats": req.repeats,
    }


@app.get("/api/runs")
def history():
    check_db()
    return execute(
        "SELECT id,version,repeats,state,failed,created_at FROM rotation_runs ORDER BY created_at DESC,id DESC LIMIT 20",
        all_rows=True,
    )


@app.get("/api/runs/{job}")
def details(job: str):
    check_db()
    if not re.fullmatch("[0-9a-f]{32}", job):
        raise HTTPException(404)
    row = execute(
        "SELECT id,version,state,repeats,failed,result,error_text FROM rotation_runs WHERE id=%s",
        (job,),
        one=True,
    )
    if not row:
        raise HTTPException(404)
    if row["result"]:
        row["result"] = json.loads(row["result"])
    return row


if __name__ == "__main__":
    import sys

    if "--export" in sys.argv:
        page = render(True)
        for file in (ROOT / "report.html", ROOT / "docs/index.html"):
            file.parent.mkdir(exist_ok=True)
            file.write_text(page, encoding="utf8", newline="\n")
    else:
        import uvicorn

        if os.getenv("RC_DATABASE"):
            init()
        uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("RC_HTTP", "8150")))
