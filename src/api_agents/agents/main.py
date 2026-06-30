""" See examples before writing your main method for this package. You may not need to have a specific entry point for
every package but it is a good debugging practice and containerization"""
"""
FastAPI entry point for containerization + debugging.

This file:
- exposes OpenWebUI/OpenAI compatible endpoints:
  - GET  /v1/models
  - POST /v1/chat/completions  (stream + non-stream)
- delegates all core logic to your_agent.py
"""

from typing import List, Optional
import logging
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

import agents
import tools
from agents import AgentService, AgentConfig, now_ts, sse
from fastapi import Body

# Configure logging based on AGENT_VERBOSE environment variable
log_level = logging.INFO if os.getenv("AGENT_VERBOSE", "0") == "1" else logging.WARNING
logging.basicConfig(
    level=log_level,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    force=True  # Force reconfiguration of root logger
)

# Set all relevant loggers
for logger_name in ["agents", "agents.agents", "agents.tools", "__main__"]:
    logging.getLogger(logger_name).setLevel(log_level)

logger = logging.getLogger(__name__)
logger.info(f"🚀 Starting API Agents with AGENT_VERBOSE={os.getenv('AGENT_VERBOSE', '0')}")
logger.info(f"📊 Log level: {logging.getLevelName(log_level)}")

app = FastAPI(title="OpenWebUI Gateway (LangChainClient -> Ollama)")
agent = AgentService(AgentConfig())
logger.info("✅ Agent service initialized")
CHAT_COMPLETION_CHUNK = "chat.completion.chunk"


class OAChatMessage(BaseModel):
    role: str
    content: str


class OAChatCompletionsRequest(BaseModel):
    model: Optional[str] = None
    messages: List[OAChatMessage]
    temperature: Optional[float] = None
    stream: Optional[bool] = False
    session_id: Optional[str] = None


class SearchRequest(BaseModel):
    prompt: str
    session_id: Optional[str] = "default"


@app.get("/v1/models")
async def v1_models():
    names = await agent.list_models()
    return {"object": "list", "data": [{"object": "model", "id": n} for n in names]}


@app.post("/v1/chat/completions")
async def v1_chat_completions(req: OAChatCompletionsRequest):
    model = req.model or agent.config.default_model
    stream = bool(req.stream)

    messages = [{"role": m.role, "content": m.content} for m in req.messages]

    if not stream:
        try:
            content = await agent.graph_agent.run(messages)
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Agent/Ollama error: {e}")

        return {
            "id": f"chatcmpl-{now_ts()}",
            "object": "chat.completion",
            "created": now_ts(),
            "model": model,
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }

    async def event_stream():
        # Initial chunk with assistant role
        yield sse({
            "id": f"chatcmpl-{now_ts()}",
            "object": CHAT_COMPLETION_CHUNK,
            "created": now_ts(),
            "model": model,
            "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
        })

        try:
            content = await agent.graph_agent.run(messages)
            for i in range(0, len(content), 200):
                token = content[i:i + 200]
                if not token:
                    continue
                yield sse({
                    "id": f"chatcmpl-{now_ts()}",
                    "object": CHAT_COMPLETION_CHUNK,
                    "created": now_ts(),
                    "model": model,
                    "choices": [{"index": 0, "delta": {"content": token}, "finish_reason": None}],
                })

            # Final chunk
            yield sse({
                "id": f"chatcmpl-{now_ts()}",
            "object": CHAT_COMPLETION_CHUNK,
                "created": now_ts(),
                "model": model,
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
            })
            yield "data: [DONE]\n\n"

        except Exception as e:
            # Show error in UI and end
            yield sse({
                "id": f"chatcmpl-{now_ts()}",
                "object": CHAT_COMPLETION_CHUNK,
                "created": now_ts(),
                "model": model,
                "choices": [{"index": 0, "delta": {"content": f"\n[Gateway error: {e}]"}, "finish_reason": "stop"}],
            })
            yield "data: [DONE]\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.post("/search")
async def search(req: SearchRequest):
    context = agent.search_context(prompt=req.prompt, session_id=req.session_id or "default")
    return context


@app.get("/health")
async def health():
    return {
        "ok": True,
        "agents_module": agents.__name__,
        "tools_module": tools.__name__,
        "ollama_host": agent.config.ollama_host,
        "default_model": agent.config.default_model,
        "auth_enabled": agent.config.auth_enabled,
    }


@app.post("/agent/chat")
async def agent_chat(
    prompt: str = Body(..., embed=True),
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    session_id: Optional[str] = None,
):
    """
    Simple debugging endpoint for Postman / curl.
    """
    model = model or agent.config.default_model
    temperature = temperature if temperature is not None else agent.config.default_temperature

    try:
        content = await agent.graph_agent.run([{"role": "user", "content": prompt}])
    except Exception as e:
        logger.exception("Agent chat failed")
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "model": model,
        "temperature": temperature,
        "prompt": prompt,
        "response": content,
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)
