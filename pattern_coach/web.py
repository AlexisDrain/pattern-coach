"""Pattern Coach's page: ask, see the memory behind the answer, record an attempt.

The page holds no advice and no history. Everything it shows comes from memory.py.
It listens on this computer only, because there is no sign-in and each question costs money.
"""

import asyncio
import json
import logging
from dataclasses import asdict
from pathlib import Path

import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

from pattern_coach import RESULTS
from pattern_coach.leetcode import link, tidy
from pattern_coach.skills import skill_map

HOST = "127.0.0.1"
PAGE = Path(__file__).resolve().parent / "page"
MAX_BODY = 24_000  # bytes
LIMITS = {
    "question": 500,
    "problem": 120,
    "topic": 60,
    "mistake": 300,
    "help_that_worked": 300,
    "feedback": 300,
    "solution": 5_000,
}
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'; "
    "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}
log = logging.getLogger("pattern_coach.web")


class BadInput(Exception):
    """Something in the request is wrong. The message is shown on the page."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


async def read_json(request: Request) -> dict:
    # Another website can't send this content type here without the browser asking us first,
    # so it can't spend the learner's model credit or write to their memory.
    if request.headers.get("content-type", "").split(";")[0].strip() != "application/json":
        raise BadInput("Send the request as JSON.", 415)
    body = b""
    async for part in request.stream():
        body += part
        if len(body) > MAX_BODY:
            raise BadInput("That is too long.", 413)
    try:
        data = json.loads(body)
    except ValueError:
        raise BadInput("The request could not be read.") from None
    if not isinstance(data, dict):
        raise BadInput("The request could not be read.")
    return data


def clean(data: dict, field: str, name: str, required: bool = True) -> str | None:
    """One text field on a single line, within its limit."""
    value = data.get(field)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise BadInput(f"{name} must be text.")
    value = "".join(c for c in " ".join(value.split()) if c.isprintable())
    if required and not value:
        raise BadInput(f"{name} is empty.")
    if len(value) > LIMITS[field]:
        raise BadInput(f"{name} is too long. The limit is {LIMITS[field]} characters.")
    return value or None


def clean_code(data: dict) -> str | None:
    """The pasted solution with its lines and indentation. It is stored and shown, never run."""
    code = data.get("solution")
    if code is None:
        return None
    if not isinstance(code, str):
        raise BadInput("Your solution must be text.")
    code = code.replace("\r\n", "\n").replace("\r", "\n")
    code = "".join(c for c in code if c.isprintable() or c in "\n\t").strip("\n").rstrip()
    if len(code) > LIMITS["solution"]:
        raise BadInput(f"Your solution is too long. The limit is {LIMITS['solution']} characters.")
    return code or None


def clean_attempt(data: dict) -> dict:
    if data.get("result") not in RESULTS:
        raise BadInput("Choose how it went.")
    attempt = {
        "problem": clean(data, "problem", "Problem"),
        "topic": (clean(data, "topic", "Topic", required=False) or "").lower() or None,
        "solution": clean_code(data),
        "result": data["result"],
        "mistake": clean(data, "mistake", "What went wrong", required=False),
        "help_that_worked": clean(data, "help_that_worked", "What helped", required=False),
    }
    for field in ("mistake", "help_that_worked"):  # memory.py ends the sentence itself
        attempt[field] = (attempt[field] or "").rstrip(" .") or None
    return attempt


def with_link(passage) -> dict:
    """The LeetCode number and link, for passages that are about a problem."""
    if passage.kind == "attempt_history":
        return link(passage.title)
    return {"label": passage.title, "url": None}


def create_app(memory) -> Starlette:
    """memory is the memory module, or a stand-in with the same functions in the tests."""
    busy = asyncio.Lock()

    async def respond(request: Request, work) -> JSONResponse:
        """The result of work, or a plain message when it fails."""
        try:
            return JSONResponse(await work, headers=HEADERS)
        except BadInput as error:
            message, status = str(error), error.status
        except Exception as error:
            # Only the type is logged: the message of a model error can hold settings.
            log.error("%s failed: %s", request.url.path, type(error).__name__)
            message, status = "Something went wrong while using memory. Try again.", 500
            if isinstance(error, memory.MemoryProblem) and not isinstance(
                error, memory.CogneeProblem
            ):
                message, status = str(error), 503
        return JSONResponse({"error": message}, status, headers=HEADERS)

    async def one_at_a_time(request: Request, work) -> dict:
        data = await read_json(request)
        if busy.locked():
            raise BadInput("Still working on the last request. Try again in a moment.", 409)
        async with busy:
            return await work(data)

    async def answer_question(data: dict) -> dict:
        answer = await memory.ask(clean(data, "question", "Your question"))
        return {
            "answer": answer.text,
            "passages": [
                {
                    **asdict(passage),
                    **with_link(passage),
                    "named": memory.is_named(passage, answer.text),
                }
                for passage in answer.passages
            ],
        }

    async def name_topic(data: dict) -> dict:
        problem = clean(data, "problem", "Problem")
        return {"topic": await memory.guess_topic(problem, clean_code(data))}

    async def save_attempt(data: dict) -> dict:
        return {"remembered": await memory.record_attempt(clean_attempt(data))}

    async def save_feedback(data: dict) -> dict:
        return {"remembered": await memory.record_feedback(clean(data, "feedback", "Feedback"))}

    async def read_map() -> dict:
        passages = [p for p in await memory.stored() if p.kind == "attempt_history"]
        return skill_map(await memory.graph(), [memory.read_attempt(p.text) for p in passages])

    async def read_memory() -> dict:
        passages = await memory.stored()
        attempts = [
            {**memory.read_attempt(p.text), "solution": p.solution}
            for p in passages
            if p.kind == "attempt_history"
        ]
        return {
            "learner": memory.learner_name(),
            "attempts": [
                {**attempt, **link(attempt["problem"])}
                for attempt in sorted(attempts, key=lambda a: a["date"], reverse=True)
            ],
            "topics": [p.title for p in passages if p.kind == "topic_notes"],
            "results": RESULTS,
            "limits": LIMITS,
        }

    async def ask(request: Request) -> JSONResponse:
        return await respond(request, one_at_a_time(request, answer_question))

    async def record(request: Request) -> JSONResponse:
        return await respond(request, one_at_a_time(request, save_attempt))

    async def topic(request: Request) -> JSONResponse:
        return await respond(request, one_at_a_time(request, name_topic))

    async def feedback(request: Request) -> JSONResponse:
        return await respond(request, one_at_a_time(request, save_feedback))

    async def skills(request: Request) -> JSONResponse:
        return await respond(request, read_map())

    async def look_up(request: Request) -> JSONResponse:
        async def find() -> dict:
            typed = clean(dict(request.query_params), "problem", "Problem")
            return link(tidy(typed))

        return await respond(request, find())

    async def overview(request: Request) -> JSONResponse:
        return await respond(request, read_memory())

    def page_file(name: str, kind: str):
        # Read once, so a page that was updated later never meets this older program.
        text = (PAGE / name).read_text(encoding="utf-8")

        async def send(request: Request) -> Response:
            return Response(text, media_type=kind, headers=HEADERS)

        return send

    return Starlette(
        routes=[
            Route("/", page_file("index.html", "text/html")),
            Route("/style.css", page_file("style.css", "text/css")),
            Route("/app.js", page_file("app.js", "text/javascript")),
            Route("/api/memory", overview),
            Route("/api/ask", ask, methods=["POST"]),
            Route("/api/attempts", record, methods=["POST"]),
            Route("/api/feedback", feedback, methods=["POST"]),
            Route("/api/topic", topic, methods=["POST"]),
            Route("/api/skills", skills),
            Route("/api/problem", look_up),
        ],
        # Refuses other host names, so a website can't point its own name at this page.
        middleware=[Middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])],
    )


async def serve(memory, port: int) -> None:
    print(f"Pattern Coach is at http://{HOST}:{port} (Ctrl+C stops it)", flush=True)
    config = uvicorn.Config(
        create_app(memory), host=HOST, port=port, log_level="warning", server_header=False
    )
    await uvicorn.Server(config).serve()
