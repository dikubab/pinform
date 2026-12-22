import json
import logging
import os
import shutil
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .cad import build
from .design import Issue, interpret
from .knowledge import ingest

app = FastAPI(title="Pinform engineering API", version="1.0")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
scope = "lab" if os.getenv("PINFORM_SCOPE") == "lab" else "public"
root = Path(os.getenv("PINFORM_DATA", ".pinform")) / scope
docs = list(ingest(scope=scope))
lock = threading.RLock()
demo = "Design a 16-pin shrouded PCB header with two rows, 2.54 mm pitch, and a centered keyway."


class Brief(BaseModel):
    prompt: str = Field(min_length=3, max_length=1600)
    mode: Literal["local", "openai", "ollama", "claude"] = "local"
    overrides: dict[str, int | float | bool] = Field(default_factory=dict)
    parent: int | None = None


class Review(BaseModel):
    decision: Literal["Ready for prototype", "Changes requested", "In review"]
    note: str = Field(max_length=1500)


def claude_enabled():
    # Off by default: this sends briefs to Anthropic and spends API credit.
    return scope == "public" and os.getenv("PINFORM_CLAUDE") == "1"


def now():
    return datetime.now(timezone.utc).isoformat()


def revisions():
    return sorted(
        [int(p.name) for p in root.glob("[0-9]*") if p.name.isdecimal()], reverse=True
    )


def read(rev):
    path = root / str(rev)
    if not (path / "trace.json").exists():
        raise HTTPException(404, "Revision not found")
    data = json.loads((path / "trace.json").read_text())
    data["reviews"] = [
        json.loads(f.read_text()) for f in sorted(path.glob("review-*.json"))
    ]
    return data


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST" and (
        request.headers.get("sec-fetch-site") == "cross-site"
        or request.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        return JSONResponse({"detail": "Use same-origin JSON."}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Issue)
async def on_issue(request, exc):
    return JSONResponse(dict(detail=str(exc), stage=exc.stage), status_code=422)


@app.post("/api/designs")
def generate(brief: Brief):
    if brief.mode == "ollama" and scope != "public":
        raise HTTPException(403, "Model access disabled for lab scope.")
    if brief.mode == "claude" and not claude_enabled():
        raise HTTPException(403, "Claude is off. Start with PINFORM_CLAUDE=1.")
    if brief.mode == "openai" and (
        scope != "public" or os.getenv("PINFORM_REMOTE") != "1"
    ):
        raise HTTPException(403, "Remote extraction disabled.")
    if brief.parent is not None:
        read(brief.parent)
    result = interpret(brief.prompt, docs, brief.overrides, brief.mode)
    with lock:
        root.mkdir(parents=True, exist_ok=True)
        rev = max(revisions(), default=0) + 1
        folder = Path(tempfile.mkdtemp(dir=root, prefix=".pending-"))
        try:
            model = build(result, folder)
            mesh = model.pop("geometry")
            data = dict(**brief.model_dump(), **result, **model, rev=rev, created=now())
            (folder / "trace.json").write_text(json.dumps(data, indent=2))
            (folder / "mesh.json").write_text(json.dumps(mesh))
            folder.rename(root / str(rev))
        except Exception as exc:
            shutil.rmtree(folder, ignore_errors=True)
            if isinstance(exc, Issue):
                raise
            logging.error("CAD transaction failed (%s)", type(exc).__name__)
            raise Issue(
                "CAD build failed. Previous revision preserved.", "cad"
            ) from exc
        return dict(data, geometry=mesh, reviews=[])


@app.get("/api/start")
def start():
    with lock:
        ids = revisions()
        return dict(
            design=get(ids[0]) if ids else generate(Brief(prompt=demo)),
            ollama=scope == "public",
            claude=claude_enabled(),
            remote=bool(
                scope == "public"
                and os.getenv("PINFORM_REMOTE") == "1"
                and os.getenv("OPENAI_API_KEY")
            ),
        )


@app.get("/api/designs")
def history():
    return [
        {
            k: v
            for k, v in read(i).items()
            if k in ("spec", "created", "rev", "parent", "reviews", "prompt", "mode")
        }
        for i in revisions()
    ]


@app.get("/api/designs/{rev}")
def get(rev: int):
    return dict(
        read(rev), geometry=json.loads((root / str(rev) / "mesh.json").read_text())
    )


@app.post("/api/designs/{rev}/review")
def review(rev: int, review: Review):
    read(rev)
    data = dict(**review.model_dump(), created=now())
    path = root / str(rev) / f'review-{now().replace(":","-")}-{uuid4().hex}.json'
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data))
    temp.rename(path)
    return read(rev)["reviews"]


@app.get("/api/designs/{rev}/export/{kind}")
def export(rev: int, kind: Literal["step", "stl", "json"]):
    data = read(rev)
    filename = f'PF-{data["spec"]["pins"]:02}-R{rev:02}.{kind}'
    if kind == "json":
        return JSONResponse(
            data, headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    return FileResponse(root / str(rev) / ("header." + kind), filename=filename)


dist = Path(__file__).resolve().parents[1] / "web" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
