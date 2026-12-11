"""Already finished. Do not change this file.

Small stand-ins for what we used in class, so there is nothing to install: a request and a response like in FastAPI,
the errors of `httpx`, and a counter like `Counter` of `prometheus_client`."""
from dataclasses import dataclass, field
from typing import Dict


@dataclass
class Request:
    """One request: the method, the path and the headers."""

    method: str
    path: str
    headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class Response:
    """One answer: the status, the body and the headers."""

    status: int
    body: str = ""
    headers: Dict[str, str] = field(default_factory=dict)


class HTTPError(Exception):
    """Any problem while talking to another service, like `httpx.HTTPError`."""


class ConnectError(HTTPError):
    """The other service refused the connection."""


class TimeoutException(HTTPError):
    """The other service gave no answer in time."""


class Counter:
    """A number that only goes up, like `prometheus_client.Counter`. /metrics shows it as `<name>_total`."""

    def __init__(self, name: str, help_text: str):
        self.name = name
        self.help_text = help_text
        self.value = 0.0

    def inc(self, amount: float = 1.0) -> None:
        self.value += amount

    def text(self) -> str:
        """The line that /metrics would show for this counter."""
        return f"{self.name}_total {self.value}"
