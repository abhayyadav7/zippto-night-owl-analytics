"""Optional private snapshot API. Does not access browser session memory."""

import os, json, secrets
from pathlib import Path
from fastapi import FastAPI, Depends, HTTPException, Response
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field
from src.analysis import Scenario
from src.report import pdf

app = FastAPI(
    title="Zippto Night Owl",
    version="8.0",
    docs_url="/docs" if os.getenv("API_DOCS") == "1" else None,
    redoc_url=None,
    openapi_url="/openapi.json" if os.getenv("API_DOCS") == "1" else None,
)
scheme = HTTPBearer(auto_error=False)


def authorize(token: HTTPAuthorizationCredentials | None = Depends(scheme)):
    key = os.getenv("ZIP_PTO_API_TOKEN", "")
    if (
        len(key) < 32
        or token is None
        or not secrets.compare_digest(token.credentials.encode(), key.encode())
    ):
        raise HTTPException(401, "Authorization required")


class Snapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metadata: dict
    pipeline: dict
    metrics: dict
    queries: dict[str, str]
    forecasts: dict
    quality: dict


def read():
    try:
        return Snapshot.model_validate_json(
            Path(os.getenv("SNAPSHOT_PATH", "private/snapshot.json")).read_bytes()
        )
    except (OSError, ValueError):
        raise HTTPException(503, "Missing or invalid analyst snapshot") from None


@app.get("/health")
def health():
    return {"status": "ok", "version": "8.0"}


def endpoint(section):
    def get():
        return getattr(read(), section)

    return get


for section in Snapshot.model_fields:
    app.add_api_route(
        "/v1/" + section,
        endpoint(section),
        methods=["GET"],
        dependencies=[Depends(authorize)],
        name=section,
    )


@app.post("/v1/simulation", dependencies=[Depends(authorize)])
def simulate(inputs: Scenario):
    return inputs.compute()


class Report(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    reviewed: bool


@app.post("/v1/report", dependencies=[Depends(authorize)])
def report(request: Report):
    if not request.reviewed:
        raise HTTPException(422, "Review required")
    snap = read()
    return Response(
        pdf(
            "# "
            + request.title
            + "\n## Approved metrics\n"
            + json.dumps(snap.metrics, indent=2)
            + "\n## Quality\n"
            + json.dumps(snap.quality),
            [],
        ),
        media_type="application/pdf",
    )
