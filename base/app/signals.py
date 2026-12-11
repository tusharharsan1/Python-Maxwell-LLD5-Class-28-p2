"""The signals of the catalog: one id for each request in every log line, and a counter for the fallbacks.
You change only this file, at the four TODOs."""
import logging
import sys
import uuid
from contextvars import ContextVar
from typing import Awaitable, Callable, List

from app.web import Counter, HTTPError, Request, Response

REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="-")  # one value for each request, even when many run at once
log = logging.getLogger("shopnest")
FALLBACKS = Counter("search_fallback", "Meaning searches that used the plain search instead")


def new_id() -> str:
    """Already finished. A new id of 8 letters, for a request that came without one."""
    return uuid.uuid4().hex[:8]


def setup_logs() -> None:
    """Already finished. Every log line shows the id of its request, like this: [3f9a1c2e] the message."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("  [%(request_id)s] %(message)s"))
    handler.addFilter(add_request_id)
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    log.propagate = False


def add_request_id(record: logging.LogRecord) -> bool:
    """Writes the id of the current request into the log line."""
    # TODO 1 (Task 1): every log line shows the id of its own request. The README has the rules.


async def request_id_middleware(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
    """Takes the id from the header X-Request-ID, or makes a new one, and keeps it for this request only."""
    # TODO 2 (Task 2): one id for each request. The README has the rules.


async def pass_request_id(outgoing: Request) -> None:
    """The hook that runs before every call to another service: the next service sees the same id."""
    # TODO 3 (Task 3): the next service must see the same id.


async def search(text: str, meaning_search: Callable[[str], Awaitable[List[str]]],
                 plain_search: Callable[[str], Awaitable[List[str]]]) -> List[str]:
    """The meaning search, or the plain search when the meaning search cannot reach its service."""
    # TODO 4 (Task 4): the customer still gets results when the meaning search fails. The README has the rules.
