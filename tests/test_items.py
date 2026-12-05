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
