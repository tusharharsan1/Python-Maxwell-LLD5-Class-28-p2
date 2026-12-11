"""Tests for app/signals.py (standard library only). Run them from the folder that holds `app/` and `tests/`:

    python -m unittest -v          (pytest works too)

The tests check what the README says: every log line carries the id of its own request, also when two requests run at
the same time; the id comes from the header X-Request-ID or is new, goes back in the answer, goes on to the next service,
and is gone after the request; a meaning search that fails with HTTPError falls back to the plain search and adds one to
the counter, and only then.

The requests, the services and the log catcher live here, in the tests, so the tests use nothing of the starter except
app/web.py."""
import asyncio
import logging
import unittest
from unittest import mock

from app import signals
from app.signals import (FALLBACKS, REQUEST_ID, add_request_id, log, pass_request_id, request_id_middleware,
                         search)
from app.web import ConnectError, HTTPError, Request, Response, TimeoutException


class CatchLines(logging.Handler):
    """Keeps every log line of the logger "shopnest" as text, with the id in front: "[id] message"."""

    def __init__(self):
        super().__init__()
        self.setFormatter(logging.Formatter("[%(request_id)s] %(message)s"))
        self.addFilter(add_request_id)
        self.lines = []
        self.levels = []

    def emit(self, record):
        self.lines.append(self.format(record))
        self.levels.append(record.levelno)


def run(coroutine):
    return asyncio.run(asyncio.wait_for(coroutine, timeout=10))


class WithLines(unittest.TestCase):
    def setUp(self):
        self.catch = CatchLines()
        log.addHandler(self.catch)
        self.old_level, self.old_propagate = log.level, log.propagate
        log.setLevel(logging.INFO)
        log.propagate = False
        self.addCleanup(log.removeHandler, self.catch)
        self.addCleanup(log.setLevel, self.old_level)
        self.addCleanup(setattr, log, "propagate", self.old_propagate)


class AddRequestIdTest(WithLines):
    """Task 1: add_request_id."""

    def test_the_line_gets_the_id_of_the_current_request(self):
        token = REQUEST_ID.set("asha0001")
        try:
            log.info("Asha opens the offers page")
        finally:
            REQUEST_ID.reset(token)
        self.assertEqual(self.catch.lines, ["[asha0001] Asha opens the offers page"])

    def test_a_line_outside_a_request_gets_the_dash(self):
        log.info("the catalog starts")
        self.assertEqual(self.catch.lines, ["[-] the catalog starts"])

    def test_it_keeps_the_line(self):
        record = logging.LogRecord("shopnest", logging.INFO, __file__, 1, "hello", None, None)
        self.assertTrue(add_request_id(record), "a filter that gives back False throws the line away")
        self.assertEqual(record.request_id, "-")


class MiddlewareTest(WithLines):
    """Task 2: request_id_middleware."""

    def test_an_id_from_the_header_is_used_inside_and_sent_back(self):
        seen = []

        async def call_next(request):
            seen.append(REQUEST_ID.get())
            log.info("reading the products")
            return Response(200, "products")

        response = run(request_id_middleware(Request("GET", "/api/v1/products", {"X-Request-ID": "kabir042"}), call_next))
        self.assertEqual(seen, ["kabir042"], "inside the request, REQUEST_ID must hold the id of the header")
        self.assertEqual(self.catch.lines, ["[kabir042] reading the products"])
        self.assertEqual((response.status, response.body), (200, "products"), "the answer of call_next comes back as it is")
        self.assertEqual(response.headers.get("X-Request-ID"), "kabir042")

    def test_a_request_without_an_id_gets_a_new_one_from_new_id(self):
        seen = []

        async def call_next(request):
            seen.append(REQUEST_ID.get())
            return Response(200)

        with mock.patch.object(signals, "new_id", return_value="new00001"):
            response = run(request_id_middleware(Request("GET", "/api/v1/products"), call_next))
            empty = run(request_id_middleware(Request("GET", "/api/v1/products", {"X-Request-ID": ""}), call_next))
        self.assertEqual(seen, ["new00001", "new00001"], "a missing or empty header means: make a new id with new_id()")
        self.assertEqual(response.headers.get("X-Request-ID"), "new00001")
        self.assertEqual(empty.headers.get("X-Request-ID"), "new00001")

    def test_two_requests_without_an_id_get_different_ids(self):
        async def call_next(request):
            return Response(200)

        first = run(request_id_middleware(Request("GET", "/a"), call_next)).headers.get("X-Request-ID")
        second = run(request_id_middleware(Request("GET", "/b"), call_next)).headers.get("X-Request-ID")
        self.assertRegex(first or "", r"^[0-9a-f]{8}$")
        self.assertNotEqual(first, second)

    def test_the_id_is_gone_after_the_request(self):
        seen = []

        async def call_next(request):
            seen.append(REQUEST_ID.get())
            return Response(200)

        async def one_request_then_look():
            await request_id_middleware(Request("GET", "/a", {"X-Request-ID": "ravi0007"}), call_next)
            return REQUEST_ID.get()

        self.assertEqual(run(one_request_then_look()), "-", "after the request, REQUEST_ID must be back to the dash")
        self.assertEqual(seen, ["ravi0007"], "during the request, REQUEST_ID holds the id")

    def test_the_id_is_gone_also_after_an_error(self):
        async def call_next(request):
            raise RuntimeError("the database is down")

        async def one_request_then_look():
            with self.assertRaises(RuntimeError, msg="do not catch the error: it must go up"):
                await request_id_middleware(Request("GET", "/a", {"X-Request-ID": "meera009"}), call_next)
            return REQUEST_ID.get()

        self.assertEqual(run(one_request_then_look()), "-", "reset the id in finally, so an error cannot leave it behind")

    def test_two_requests_at_the_same_time_keep_their_own_ids(self):
        lines = self.catch.lines

        async def both():
            first_in, second_in = asyncio.Event(), asyncio.Event()

            async def call_next(request):
                me = request.path.rsplit("/", 1)[-1]
                log.info("%s puts the item in the cart", me)
                if me == "asha":
                    first_in.set()
                    await second_in.wait()  # kabir starts while asha is still in the middle
                else:
                    await first_in.wait()
                    second_in.set()
                await asyncio.sleep(0)
                log.info("%s places the order", me)
                return Response(201)

            return await asyncio.gather(
                request_id_middleware(Request("POST", "/orders/asha", {"X-Request-ID": "asha0001"}), call_next),
                request_id_middleware(Request("POST", "/orders/kabir", {"X-Request-ID": "kabi0002"}), call_next))

        answers = run(both())
        self.assertEqual([a.headers.get("X-Request-ID") for a in answers], ["asha0001", "kabi0002"])
        self.assertEqual(sorted(lines), sorted([
            "[asha0001] asha puts the item in the cart", "[kabi0002] kabir puts the item in the cart",
            "[asha0001] asha places the order", "[kabi0002] kabir places the order"]),
            "each line must carry the id of its own request, even when the two requests mix")


class PassRequestIdTest(unittest.TestCase):
    """Task 3: pass_request_id."""

    def test_the_call_to_the_next_service_carries_the_id(self):
        async def inside_a_request():
            token = REQUEST_ID.set("tara0003")
            try:
                outgoing = Request("GET", "http://localhost:8001/users/me", {"Authorization": "Bearer t"})
                await pass_request_id(outgoing)
                return outgoing
            finally:
                REQUEST_ID.reset(token)

        outgoing = run(inside_a_request())
        self.assertEqual(outgoing.headers, {"Authorization": "Bearer t", "X-Request-ID": "tara0003"},
                         "add the id, and keep the headers that were already there")

    def test_the_next_service_logs_the_same_id(self):
        catch = CatchLines()
        log.addHandler(catch)
        self.addCleanup(log.removeHandler, catch)
        old_level = log.level
        log.setLevel(logging.INFO)
        self.addCleanup(log.setLevel, old_level)

        async def users_service(request):  # the next service runs the same middleware
            async def work(request):
                log.info("users: who is this?")
                return Response(200, "asha")
            return await request_id_middleware(request, work)

        async def catalog_work(request):
            log.info("catalog: place the order")
            outgoing = Request("GET", "/users/me")
            await pass_request_id(outgoing)
            await users_service(outgoing)
            return Response(201)

        run(request_id_middleware(Request("POST", "/api/v1/orders", {"X-Request-ID": "asha0001"}), catalog_work))
        self.assertEqual(catch.lines, ["[asha0001] catalog: place the order", "[asha0001] users: who is this?"],
                         "one id from the gateway to the last service")


class SearchTest(WithLines):
    """Task 4: search."""

    def setUp(self):
        super().setUp()
        self.plain_calls = []

    async def plain(self, text):
        self.plain_calls.append(text)
        return [f"plain: {text}"]

    def search_with(self, meaning):
        before = FALLBACKS.value
        result = run(search("gift for my mother", meaning, self.plain))
        return result, FALLBACKS.value - before

    def test_a_working_meaning_search_is_used_and_not_counted(self):
        async def meaning(text):
            return [f"meaning: {text}"]

        result, counted = self.search_with(meaning)
        self.assertEqual(result, ["meaning: gift for my mother"])
        self.assertEqual(counted, 0)
        self.assertEqual(self.plain_calls, [], "the plain search runs only when the meaning search failed")

    def test_a_failed_meaning_search_falls_back_and_is_counted(self):
        for error in (ConnectError("Gemini refused"), TimeoutException("Gemini is slow"), HTTPError("Gemini said 503")):
            async def meaning(text):
                raise error

            result, counted = self.search_with(meaning)
            self.assertEqual(result, ["plain: gift for my mother"], f"{type(error).__name__}: the customer still gets an answer")
            self.assertEqual(counted, 1, f"{type(error).__name__}: one fallback adds one to FALLBACKS")
        self.assertEqual(self.plain_calls, ["gift for my mother"] * 3)

    def test_each_fallback_counts_once(self):
        async def meaning(text):
            raise ConnectError("Gemini refused")

        before = FALLBACKS.value
        for _ in range(5):
            run(search("lipstick", meaning, self.plain))
        self.assertEqual(FALLBACKS.value - before, 5)

    def test_the_fallback_writes_a_warning_with_the_id(self):
        async def meaning(text):
            raise ConnectError("Gemini refused")

        async def in_a_request():
            token = REQUEST_ID.set("asha0001")
            try:
                await search("mouse", meaning, self.plain)
            finally:
                REQUEST_ID.reset(token)

        run(in_a_request())
        self.assertEqual(len(self.catch.lines), 1, "write one warning line for each fallback")
        self.assertEqual(self.catch.levels, [logging.WARNING], "the fallback line is a warning")
        self.assertIn("Gemini refused", self.catch.lines[0], "the line says what went wrong")
        self.assertTrue(self.catch.lines[0].startswith("[asha0001] "), "the line carries the id of the request")

    def test_an_error_that_is_not_http_is_not_hidden(self):
        async def meaning(text):
            raise ValueError("a bug in our own code")

        before = FALLBACKS.value
        with self.assertRaises(ValueError, msg="catch only HTTPError: a bug must not hide behind the fallback"):
            run(search("mouse", meaning, self.plain))
        self.assertEqual(FALLBACKS.value, before)
        self.assertEqual(self.plain_calls, [])


if __name__ == "__main__":
    unittest.main()
