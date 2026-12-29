"""Asks the AI, and keeps count of what it costs.

Without `AI=gemini`, nothing here goes to the internet, and the answers come from samples/. With it,
each call first sets aside the most that it could cost, so that calls at the same time can't pass
the monthly limit together.
"""

import os
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from .models import AiCall

ADDRESS = "https://generativelanguage.googleapis.com/v1beta/interactions"
REVISION = "2026-05-20"
MODEL = "gemini-helium"
# Dollars for a token. Look at https://ai.google.dev/gemini-api/docs/pricing before changing MODEL.
INPUT = Decimal("1.50") / 1_000_000
OUTPUT = Decimal("7.50") / 1_000_000  # with what the model thinks before it answers
MOST_OUTPUT = 16_000  # tokens
MOST_PAID_TRIES = 3  # for one step that gives no usable answer
PATIENCE = timedelta(minutes=4)  # for a whole call; the workflow gives a step 10 minutes
CONNECTING = 30  # seconds
LEASE = timedelta(minutes=9)  # Then a call that never ended is given up. Its cost still counts.


def is_live() -> bool:
    return os.environ.get("AI", "saved") == "gemini"


def monthly_limit() -> Decimal:
    return Decimal(os.environ.get("AI_MONTHLY_LIMIT") or "5")  # dollars


class Stopped(Exception):
    """Trying again won't help. The reason is one of the keys of WHY in suggestions.py."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class Busy(Exception):
    """Trying again later may help."""


def spent_this_month(db: Session, now: datetime | None = None) -> Decimal:
    now = now or datetime.now(UTC)
    month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    spent = db.scalar(select(func.sum(AiCall.cost)).where(AiCall.created_at >= month))
    return spent or Decimal(0)


def find_reply(db: Session, suggestion: UUID, step: str) -> dict[str, Any] | None:
    return db.scalar(
        select(AiCall.reply)
        .where(AiCall.suggestion_id == suggestion, AiCall.step == step, AiCall.reply.is_not(None))
        .limit(1)
    )


def set_aside(db: Session, suggestion: UUID, step: str, size: int) -> UUID:
    """Counts the most that a call can cost, before it is made. A text never has more tokens than
    bytes, so its size stands in for them."""
    most = size * INPUT + MOST_OUTPUT * OUTPUT
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('ai_calls'))"))  # One at a time.
    now = datetime.now(UTC)  # After the wait, which may have crossed into another month.
    earlier = db.scalars(
        select(AiCall).where(AiCall.suggestion_id == suggestion, AiCall.step == step)
    ).all()
    if any(call.reply or (call.is_open and call.created_at > now - LEASE) for call in earlier):
        raise Busy  # Another try has the answer, or still waits for it. The next one finds it.
    if sum(call.cost > 0 for call in earlier) >= MOST_PAID_TRIES:
        raise Stopped("bad_answer")
    if spent_this_month(db, now) + most > monthly_limit():
        raise Stopped("budget")
    call = AiCall(suggestion_id=suggestion, step=step, cost=most, created_at=now, is_open=True)
    db.add(call)
    db.commit()
    return call.id


def settle(db: Session, call: UUID, cost: Decimal | None) -> None:
    """The call is over. None if nobody knows what it cost, and then the most stays counted."""
    values = {"is_open": False} if cost is None else {"is_open": False, "cost": cost}
    db.execute(update(AiCall).where(AiCall.id == call).values(values))
    db.commit()


def ask[Answer: BaseModel](
    db: Session, suggestion: UUID, step: str, rules: str, question: str, shape: type[Answer]
) -> Answer:
    if not is_live():  # Switched off since the editor asked. Then nothing may be sent.
        raise Stopped("off")
    body = {
        "model": MODEL,
        "system_instruction": rules,
        "input": question,
        "response_format": {
            "type": "text",
            "mime_type": "application/json",
            "schema": without_references(shape.model_json_schema()),
        },
        "generation_config": {"max_output_tokens": MOST_OUTPUT, "thinking_level": "low"},
        "store": False,  # Google would otherwise keep the source for up to 55 days.
    }
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise Stopped("key")
    request = httpx.Request(
        "POST", ADDRESS, json=body, headers={"x-goog-api-key": key, "Api-Revision": REVISION}
    )
    call = set_aside(db, suggestion, step, len(request.content))
    try:
        response = send(request)
    except httpx.ConnectError:
        settle(db, call, Decimal(0))
        raise Busy from None
    except httpx.HTTPError:
        settle(db, call, None)
        raise Busy from None
    if response.is_error:
        settle(db, call, Decimal(0))
        raise explain(response.status_code)
    try:
        answer = response.json()
    except ValueError:
        answer = {}
    settle(db, call, price(answer.get("usage") or {}))
    if not answer:
        raise Busy
    if answer.get("status") not in ("completed", "incomplete"):
        raise Stopped("refused")
    written = "".join(
        part.get("text") or ""
        for output in answer.get("steps") or []
        if output.get("type") == "model_output"
        for part in output.get("content") or []
    )
    try:
        found = shape.model_validate_json(written)
    except ValidationError:
        raise Busy from None  # Without the details, because they quote the text.
    # Not if the suggestion was deleted meanwhile, because its text has to go with it.
    still_there = (AiCall.id == call, AiCall.suggestion_id.is_not(None))
    db.execute(update(AiCall).where(*still_there).values(reply=found.model_dump()))
    db.commit()
    return found


def send(request: httpx.Request) -> httpx.Response:
    """Gives up after PATIENCE in all. httpx itself only limits the wait for each part."""
    deadline = datetime.now(UTC) + PATIENCE
    with httpx.Client(timeout=httpx.Timeout(CONNECTING, read=PATIENCE.total_seconds())) as client:
        response = client.send(request, stream=True)
        try:
            content = b""
            for part in response.iter_bytes():
                content += part
                if datetime.now(UTC) > deadline:
                    raise httpx.ReadTimeout("The answer took too long")
            return httpx.Response(response.status_code, content=content)
        finally:
            response.close()


def explain(status: int) -> Exception:
    match status:
        case 400:
            return Stopped("refused")
        case 401 | 403:
            return Stopped("key")
        case 402:
            return Stopped("budget")
        case _:
            return Busy()


def price(usage: dict[str, int]) -> Decimal | None:
    """None if the answer doesn't say. Everything that isn't input is paid as output. Input that
    Google had cached costs less, but counts in full here, so the limit comes sooner and not later.
    """
    if "total_input_tokens" not in usage or "total_tokens" not in usage:
        return None
    read = usage["total_input_tokens"]
    return read * INPUT + max(usage["total_tokens"] - read, 0) * OUTPUT


def without_references(schema: dict[str, Any]) -> dict[str, Any]:
    """The same schema with each "$ref" filled in, because Gemini only documents them for loops."""
    parts = schema.pop("$defs", {})

    def fill(node: Any) -> Any:
        if isinstance(node, list):
            return [fill(item) for item in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return fill(parts[node["$ref"].rpartition("/")[2]])
        return {key: fill(value) for key, value in node.items()}

    return fill(schema)
