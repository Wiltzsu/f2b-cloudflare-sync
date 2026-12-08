import httpx
import pytest
import respx

from f2b_cloudflare_sync.client import CloudflareClient, CloudflareError

OP_URL = "https://api.cloudflare.com/client/v4/accounts/acc123/rules/lists/bulk_operations/op2"

DONE = {
    "success": True,
    "errors": [],
    "messages": [],
    "result": {"id": "op2", "status": "completed"},
}
BUSY = {
    "success": False,
    "errors": [{"code": 10000, "message": "try again later"}],
    "messages": [],
    "result": None,
}


@respx.mock
def test_retries_after_429_then_succeeds() -> None:
    route = respx.get(OP_URL).mock(
        side_effect=[httpx.Response(429, json=BUSY), httpx.Response(200, json=DONE)]
    )
    client = CloudflareClient(token="test-token", account_id="acc123", retry_delay=0)

    operation = client.get_operation("op2")

    assert operation.status == "completed"
    assert route.call_count == 2


@respx.mock
def test_gives_up_after_three_tries() -> None:
    route = respx.get(OP_URL).mock(return_value=httpx.Response(503, json=BUSY))
    client = CloudflareClient(token="test-token", account_id="acc123", retry_delay=0)

    with pytest.raises(CloudflareError):
        client.get_operation("op2")

    assert route.call_count == 3
