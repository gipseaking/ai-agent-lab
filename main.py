from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from agent_gemini import run_agent

app = FastAPI(
    title="AI Agent Lab API",
    description="Async AI store assistant powered by Gemini and PostgreSQL.",
    version="1.0.0",
)


class ChatRequest(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="User message to the store assistant.",
        examples=["What Nike items do you have?"],
    )


class ChatResponse(BaseModel):
    reply: str = Field(..., description="Final response from the AI agent.")


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Simple health check endpoint for monitoring."""
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Sends a user message to the async AI agent and returns its reply."""
    try:
        reply = await run_agent(request.message)
        return ChatResponse(reply=reply)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Agent execution failed: {type(e).__name__}: {e}",
        )