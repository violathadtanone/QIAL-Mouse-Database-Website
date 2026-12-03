from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.config import get_settings
from backend.app.schemas import ChatRequest, ChatResponse
from backend.app.services.agent import AgentUnavailable, ResearchAssistant
from qial_pipeline.graph_ingest import load_graph_connection
from qial_pipeline.config import load_settings as load_pipeline_settings


settings = get_settings()

app = FastAPI(
    title="QIAL-DB Research Assistant",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url=None,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.allowed_origins),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.state.assistant = ResearchAssistant(settings)


@app.middleware("http")
async def limit_request_body(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > 65_536:
                return JSONResponse(
                    status_code=413,
                    content={"detail": "Request body exceeds the 64 KiB limit."},
                )
        except ValueError:
            return JSONResponse(
                status_code=400,
                content={"detail": "Invalid Content-Length header."},
            )
    return await call_next(request)


@app.get("/api/health")
def health() -> dict[str, object]:
    try:
        load_graph_connection()
        graph_configured = True
    except RuntimeError:
        graph_configured = False
    try:
        load_pipeline_settings()
        relational_configured = True
    except RuntimeError:
        relational_configured = False
    return {
        "status": "ok",
        "service": "qial-research-assistant",
        "model": settings.model,
        "providers": {
            "openai_configured": bool(settings.openai_api_key),
            "neo4j_configured": graph_configured,
            "supabase_publishable_key_configured": relational_configured,
        },
        "neo4j_access_mode": "application-enforced read-only session",
    }


@app.post("/api/research/chat", response_model=ChatResponse)
def research_chat(request: ChatRequest) -> ChatResponse:
    try:
        return app.state.assistant.answer(request)
    except AgentUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
