import json

import httpx
import respx

from f2b_cloudflare_sync.client import CloudflareClient

ITEMS_URL = "https://api.cloudflare.com/client/v4/accounts/acc123/rules/lists/list1/items"


def item(n: int) -> dict[str, str]:
    return {
        "id": f"id{n}",
        "ip": f"203.0.113.{n}",
        "comment": "",
        "created_on": "2026-12-01T10:00:00Z",
        "modified_on": "2026-12-01T10:00:00Z",
    }


def page(items: list[dict[str, str]], after: str | None) -> dict[str, object]:
    return {
        "success": True,
        "errors": [],
        "messages": [],
        "result": items,
        "result_info": {"cursors": {"after": after}},
    }


@respx.mock
def test_list_items_follow_cursor_to_second_page() -> None:
    respx.get(ITEMS_URL, params={"cursor": "p2"}).mock(
        return_value=httpx.Response(200, json=page([item(2)], after=None))
    )
    respx.get(ITEMS_URL).mock(return_value=httpx.Response(200, json=page([item(1)], after="p2")))
    client = CloudflareClient(token="test-token", account_id="acc123")

    items = client.list_items("list1")

    assert [i.ip for i in items] == ["203.0.113.1", "203.0.113.2"]


@respx.mock
def test_add_items_sends_and_returns_operation_id() -> None:
    route = respx.post(ITEMS_URL).mock(
        return_value=httpx.Response(
            200,
            json={"success": True, "errors": [], "messages": [], "result": {"operation_id": "op1"}},
        )
    )
    client = CloudflareClient(token="test-token", account_id="acc123")

    op_id = client.add_items("list1", ["203.0.113.1"], comment="forge:sshd")

    assert op_id == "op1"
    sent = json.loads(route.calls.last.request.content)
    assert sent == [{"ip": "203.0.113.1", "comment": "forge:sshd"}]


@respx.mock
def test_delete_items_sends_ids_and_returns_operation_id() -> None:
    route = respx.delete(ITEMS_URL).mock(
        return_value=httpx.Response(
            200,
            json={"success": True, "errors": [], "messages": [], "result": {"operation_id": "op2"}},
        )
    )
    client = CloudflareClient(token="test-token", account_id="acc123")

    op_id = client.delete_items("list1", ["id1", "id2"])

    assert op_id == "op2"
    sent = json.loads(route.calls.last.request.content)
    assert sent == {"items": [{"id": "id1"}, {"id": "id2"}]}
