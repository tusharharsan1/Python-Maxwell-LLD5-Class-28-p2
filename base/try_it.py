"""Run this file to see what your code does:   python try_it.py
It plays two shoppers who place their orders at the same time, and a meaning search whose service is down.
Nothing needs the internet. Do not change this file."""
import asyncio

try:
    from app.signals import FALLBACKS, log, pass_request_id, request_id_middleware, search, setup_logs
    from app.web import ConnectError, Request, Response
except Exception as exc:  # a mistake in the file above would stop the import
    raise SystemExit(f"a file has a problem -> {type(exc).__name__}: {exc}")


async def users_service(request):
    """The next service. It runs the same middleware, so its lines carry the id it was given."""
    async def work(request):
        log.info("users: this token belongs to the shopper")
        return Response(200)
    return await request_id_middleware(request, work)


def place_order_of(name):
    """The catalog. It writes a line, asks the users service who the shopper is, and writes a line again."""
    async def place_order(request):
        log.info("catalog: %s puts the item in the cart", name)
        await asyncio.sleep(0.01)  # the other shopper runs in the meantime
        outgoing = Request("GET", "/users/me")
        await pass_request_id(outgoing)
        await users_service(outgoing)
        log.info("catalog: the order of %s is placed", name)
        return Response(201, "order placed")
    return place_order


async def shopper(name, request_id):
    request = Request("POST", "/api/v1/orders", {"X-Request-ID": request_id} if request_id else {})
    response = await request_id_middleware(request, place_order_of(name))
    if not isinstance(response, Response):
        return f"{name} got no Response, got {response!r}"
    return f"{name} got {response.status}, and the id {response.headers.get('X-Request-ID')} in the answer"


async def meaning_down(text):
    raise ConnectError("the embedding service refused the connection")


async def plain(text):
    return [f"plain search for '{text}'"]


async def main():
    setup_logs()
    print("Asha (the gateway gave her the id asha0001) and Kabir (no id yet) order at the same time")
    for line in await asyncio.gather(shopper("Asha", "asha0001"), shopper("Kabir", None)):
        print("  ", line)
    print("A line outside any request")
    log.info("the catalog is still running")
    print("Asha searches three times, and the meaning search service is down")
    for number, text in enumerate(("gift for my mother", "mouse", "lipstick"), 1):
        async def run_search(request, text=text):
            print("  ", await search(text, meaning_down, plain))
            return Response(200)
        try:
            await request_id_middleware(Request("POST", "/api/v1/search", {"X-Request-ID": f"asha000{number + 1}"}), run_search)
        except Exception as exc:
            print(f"   stopped -> {type(exc).__name__}: {exc}")
    print("What /metrics would show:", FALLBACKS.text())


asyncio.run(main())
