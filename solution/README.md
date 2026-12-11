# Follow One Request Through the Logs, and Count the Fallbacks

> **Read this first:** https://docs.python.org/3/library/contextvars.html
> It shows how a `ContextVar` keeps one value for each running task. You will use it in Task 2.

---

## The Story

During the Diwali festive offers, Asha's order failed, and support asks us why. Hundreds of orders ran at the same time, so the log lines are mixed. We can only find Asha's lines if every line carries the id of its own request. The search team also wants to know how often the meaning search fell back to the plain search, so we count it.

---

## How This Is Different From Class

In class this code lived in FastAPI. The middleware got a real request, the hook was an `httpx` event hook, and the counter came from `prometheus_client`.

Here there is no server. `app/web.py` gives small stand-ins with the same ideas: `Request`, `Response`, the errors `HTTPError`, `ConnectError` and `TimeoutException`, and a `Counter` with `inc()`.

---

## What You Need To Do

All your code goes in the file `app/signals.py`, at the four places marked `TODO`. The rules below say **what** must happen. **How** you write it is up to you.

1. **Put the id on every log line in `add_request_id(record)`.** The format of a line uses `%(request_id)s`, so every record needs that value: the id of the request the line belongs to, or `-` outside any request. The line must still be printed. A logging filter that gives back a false value throws the line away.

2. **Keep one id for each request in `request_id_middleware(request, call_next)`.**
   - The id comes from the header `X-Request-ID`. A request without one, or with an empty one, gets a new id from `new_id()`.
   - While `call_next(request)` runs, `REQUEST_ID` holds that id. The response that comes back carries it in its header `X-Request-ID`.
   - After the request, `REQUEST_ID` is back to what it was before, **also when `call_next` raises an error**. Do not catch that error: it must go up.
   - Many requests run at the same time on one worker, and each one must see only its own id.

3. **Pass the id on in `pass_request_id(outgoing)`.** This hook runs before every call to another service. The next service must see the same id, and the other headers of `outgoing` must stay.

4. **Fall back and count in `search(text, meaning_search, plain_search)`.**
   - When the meaning search works, its result comes back, and nothing is counted.
   - When it cannot reach its service (it raises `HTTPError`), the customer still gets the result of the plain search. Write one warning line that names the error, and make `FALLBACKS` one higher.
   - Any other error is a bug in our code, and it must not hide behind the fallback.

---

## Good To Know

- **The only file you change and submit:** `app/signals.py`.
- **Do not change** `app/web.py` or `try_it.py`. They are already finished.
- `new_id()` and `setup_logs()` in `app/signals.py` are already finished too.
- You do **not** need to install anything.
- Run `python try_it.py` to see what your code does.
- If you run the tests before writing your solution, all of them will fail. That is expected.
