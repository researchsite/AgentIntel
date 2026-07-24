"""AgentIntel — FastAPI server with SSE streaming and self-evolution loop."""
import asyncio
import json
import time
import uuid
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from typing import AsyncGenerator

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from swarm.loop import EvolutionLoop
from sponsors.band import get_bus
from sponsors.guild import get_monitor
from sponsors.actian import get_actian
from config import OLLAMA_BASE_URL, OLLAMA_ANALYSIS_MODEL, EVOLUTION_INTERVAL_SECONDS

# ── Global state ──────────────────────────────────────────────────────────────
_loop: EvolutionLoop | None = None
_loop_task: asyncio.Task | None = None
_sse_clients: list[asyncio.Queue] = []
_step_history: list[dict] = []
_main_loop: asyncio.AbstractEventLoop | None = None   # captured at startup for thread-safe broadcast
_executor = ThreadPoolExecutor(max_workers=4)


def _broadcast(event: dict):
    """Thread-safe: push an agent step to all SSE clients from any thread."""
    _step_history.append(event)
    if _main_loop and not _main_loop.is_closed():
        def _put():
            for q in _sse_clients:
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    pass
        _main_loop.call_soon_threadsafe(_put)
    else:
        for q in _sse_clients:
            try:
                q.put_nowait(event)
            except Exception:
                pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _main_loop
    _main_loop = asyncio.get_event_loop()
    yield
    global _loop_task, _loop
    if _loop_task and not _loop_task.done():
        _loop_task.cancel()
    if _loop:
        _loop.stop()
    _executor.shutdown(wait=False)


app = FastAPI(
    title="AgentIntel — Website Intelligence Swarm",
    description="Autonomous swarm that analyzes documentation, finds gaps, and self-evolves.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Request models ────────────────────────────────────────────────────────────
class AnalyzeRequest(BaseModel):
    query: str
    continuous: bool = False


# ── Background runners ────────────────────────────────────────────────────────

def _run_once_in_thread(loop_instance: EvolutionLoop):
    """Synchronous wrapper executed in the thread pool."""
    new_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(new_loop)
    try:
        return new_loop.run_until_complete(loop_instance.run_once())
    finally:
        new_loop.close()


async def _analyze_task(loop_instance: EvolutionLoop, continuous: bool):
    """Background task: runs swarm in thread pool so event loop stays free for SSE."""
    global _loop
    if continuous:
        # Continuous: loop forever, each iteration in thread pool
        while loop_instance._running:
            try:
                await asyncio.get_event_loop().run_in_executor(
                    _executor, _run_once_in_thread, loop_instance
                )
                if not loop_instance._running:
                    break
                await asyncio.sleep(EVOLUTION_INTERVAL_SECONDS)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[loop] Error: {e}")
                await asyncio.sleep(10)
    else:
        try:
            await asyncio.get_event_loop().run_in_executor(
                _executor, _run_once_in_thread, loop_instance
            )
        except asyncio.CancelledError:
            pass
        except Exception as e:
            _broadcast({
                "agent": "orchestrator", "status": "error",
                "summary": f"Error: {e}", "ts": time.time(),
            })
    loop_instance._running = False
    _broadcast({
        "agent": "orchestrator", "status": "done",
        "summary": "Swarm complete — check Results tabs",
        "ts": time.time(),
    })


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {
        "name": "AgentIntel",
        "tagline": "Website Intelligence Swarm for AEO/GEO and Competitive Intelligence",
        "sponsors": ["Guild.ai", "Band", "Actian"],
        "agents": [
            "planner", "website_agent", "competitor_agent",
            "knowledge_agent", "geo_agent", "gap_agent", "recommendation_agent"
        ],
        "model": OLLAMA_ANALYSIS_MODEL,
    }


@app.get("/health")
async def health():
    import httpx
    ollama_ok = False
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            ollama_ok = r.status_code == 200
    except Exception:
        pass

    band = get_bus()
    guild = get_monitor()
    actian = get_actian()

    return {
        "status": "ok",
        "ollama": ollama_ok,
        "band_connected": band.is_connected,
        "guild_connected": guild.is_connected,
        "actian_connected": actian.is_connected,
        "loop_running": _loop is not None and _loop._running,
        "iteration": _loop.iteration if _loop else 0,
    }


@app.post("/analyze")
async def analyze(req: AnalyzeRequest):
    """Start a swarm run. Returns immediately — follow progress via /stream SSE."""
    global _loop, _loop_task

    if _loop and _loop._running:
        raise HTTPException(status_code=409, detail="A swarm run is already in progress. POST /stop first.")

    _step_history.clear()   # fresh trace for new run
    _loop = EvolutionLoop(query=req.query, on_step=_broadcast)
    _loop._running = True

    _loop_task = asyncio.create_task(_analyze_task(_loop, req.continuous))

    return {
        "status": "started",
        "query": req.query,
        "mode": "continuous" if req.continuous else "single",
        "stream": "GET /stream for live updates",
        "result": "GET /result when done",
    }


@app.post("/stop")
def stop():
    global _loop, _loop_task
    if _loop:
        _loop.stop()
    if _loop_task and not _loop_task.done():
        _loop_task.cancel()
    return {"status": "stopped"}


@app.get("/status")
def status():
    if not _loop:
        return {"running": False, "iteration": 0}
    return _loop.status


@app.get("/result")
def latest_result():
    if not _loop or not _loop.latest_result:
        raise HTTPException(status_code=404, detail="No result yet.")
    result = _loop.latest_result
    # Strip large raw scraped content from the response
    safe = {k: v for k, v in result.items() if k not in ("website_analysis", "competitor_analysis")}
    return safe


@app.get("/stream")
async def stream():
    """SSE endpoint — streams agent step events in real-time."""
    queue: asyncio.Queue = asyncio.Queue(maxsize=200)
    _sse_clients.append(queue)

    # Replay recent history for late-joining clients
    for event in _step_history[-30:]:
        await queue.put(event)

    async def generator() -> AsyncGenerator[str, None]:
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=25)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield f"data: {json.dumps({'type': 'ping', 'ts': time.time()})}\n\n"
        finally:
            if queue in _sse_clients:
                _sse_clients.remove(queue)

    return StreamingResponse(generator(), media_type="text/event-stream")


@app.get("/learnings")
def get_learnings():
    if not _loop:
        tmp = EvolutionLoop(query="")
        return {"learnings": tmp.learnings, "quality_scores": tmp.quality_scores}
    return {"learnings": _loop.learnings, "quality_scores": _loop.quality_scores}


@app.get("/history")
def get_history():
    actian = get_actian()
    return {"runs": actian.get_recent_results(10)}


@app.get("/band/messages")
def band_messages():
    band = get_bus()
    return {"messages": band.message_log[-50:], "connected": band.is_connected}


@app.get("/guild/runs")
def guild_runs():
    guild = get_monitor()
    return {"runs": guild.get_run_history(10), "connected": guild.is_connected}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
