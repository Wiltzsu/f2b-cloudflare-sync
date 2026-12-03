import httpx
import pytest
import respx

from f2b_cloudflare_sync.client import AuthError, CloudflareClient, ListNotFoundError

LISTS_URL = "https://api.cloudflare.com/client/v4/accounts/acc123/rules/lists"

F2B_LIST = {
    "id": "0277fa77981a44adb4c05626e4b81336",
    "name": "f2b_banned",
    "description": "Managed by f2b-cloudflare-sync.",
    "kind": "ip",
    "num_items": 0,
    "num_referencing_filters": 0,
    "created_on": "2026-11-28T13:01:51Z",
    "modified_on": "2026-11-28T13:01:51Z",
}


def ok(result: object) -> dict[str, object]:
    return {"success": True, "errors": [], "messages": [], "result": result}


@pytest.fixture
def client() -> CloudflareClient:
    return CloudflareClient(token="test-token", account_id="acc123")


@respx.mock
def test_find_list_returns_matching_list(client: CloudflareClient) -> None:
    respx.get(LISTS_URL).mock(return_value=httpx.Response(200, json=ok([F2B_LIST])))

    ip_list = client.find_list("f2b_banned")

    assert ip_list.id == "0277fa77981a44adb4c05626e4b81336"


@respx.mock
def test_find_list_sends_bearer_token(client: CloudflareClient) -> None:
    route = respx.get(LISTS_URL).mock(return_value=httpx.Response(200, json=ok([F2B_LIST])))

    client.find_list("f2b_banned")

    assert route.calls.last.request.headers["Authorization"] == "Bearer test-token"


@respx.mock
def test_find_list_missing_name_raises(client: CloudflareClient) -> None:
    respx.get(LISTS_URL).mock(return_value=httpx.Response(200, json=ok([F2B_LIST])))

    with pytest.raises(ListNotFoundError):
        client.find_list("other_list")


@respx.mock
def test_find_list_bad_token_raises_auth_error(client: CloudflareClient) -> None:
    body = {
        "success": False,
        "errors": [{"code": 10000, "message": "Authentication error"}],
        "messages": [],
        "result": None,
    }
    respx.get(LISTS_URL).mock(return_value=httpx.Response(403, json=body))

    with pytest.raises(AuthError):
        client.find_list("f2b_banned")
