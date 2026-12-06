import httpx
import pytest
import respx

from f2b_cloudflare_sync.client import CloudflareClient, CloudflareError

OP_URL = "https://api.cloudflare.com/client/v4/accounts/acc123/rules/lists/bulk_operations/op2"


def status(state: str, error: str = "") -> httpx.Response:
    result = {"id": "op2", "status": state, "error": error}
    return httpx.Response(
        200, json={"success": True, "errors": [], "messages": [], "result": result}
    )


@respx.mock
def test_wait_for_operation_asks_until_completed() -> None:
    route = respx.get(OP_URL).mock(
        side_effect=[status("pending"), status("running"), status("completed")]
    )
    client = CloudflareClient(token="test-token", account_id="acc123")

    client.wait_for_operation("op2", interval=0)

    assert route.call_count == 3


@respx.mock
def test_wait_for_operation_raises_when_failed() -> None:
    respx.get(OP_URL).mock(return_value=status("failed", error="list is full"))
    client = CloudflareClient(token="test-token", account_id="acc123")

    with pytest.raises(CloudflareError, match="list is full"):
        client.wait_for_operation("op2", interval=0)
