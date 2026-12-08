"""HTTP client for the Cloudflare account Lists API."""

import time

import httpx

from f2b_cloudflare_sync.models import (
    ApiMessage,
    BulkOperation,
    Envelope,
    IPList,
    ListItem,
    Operation,
)

API_BASE = "https://api.cloudflare.com/client/v4"


class CloudflareError(Exception):
    """The API returned an error, or a response we could not use."""

    errors: list[ApiMessage]

    def __init__(self, message: str, errors: list[ApiMessage] | None = None) -> None:
        super().__init__(message)

        self.errors = errors or []


class AuthError(CloudflareError):
    """The token is missing, invalid, or lacks permission (HTTP 401/403)."""


class ListNotFoundError(CloudflareError):
    """No list with the given name exists on the account."""


class CloudflareClient:
    """Talks to /accounts/{account_id}/rules/lists."""

    def __init__(
        self,
        token: str,
        account_id: str,
        *,
        base_url: str = API_BASE,
        timeout: float = 10.0,
        retries: int = 3,
        retry_delay: float = 1.0,
    ) -> None:
        self._account_id = account_id
        self._retries = retries
        self._retry_delay = retry_delay
        self._http = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=timeout,
        )

    def close(self) -> None:
        self._http.close()

    def _request(
        self, method: str, url: str, *, params: dict[str, str] | None = None, json: object = None
    ) -> httpx.Response:
        """Send a request. On 429 or 5xx, wait and try again, up to `retries` tries in all."""
        attempt = 1

        while True:
            response = self._http.request(method, url, params=params, json=json)
            busy = response.status_code == 429 or response.status_code >= 500
            if not busy or attempt >= self._retries:
                return response
            time.sleep(self._retry_delay * 2 ** (attempt - 1))
            attempt += 1

    def find_list(self, name: str) -> IPList:
        """Return the IP list called 'name', or raise ListNotFoundError."""
        response = self._request("GET", f"/accounts/{self._account_id}/rules/lists")
        envelope = Envelope[list[IPList]].model_validate_json(response.text)
        lists = _unwrap(response, envelope)

        for ip_list in lists:
            if ip_list.name == name:
                if ip_list.kind != "ip":
                    raise CloudflareError(f"list {name!r} is a {ip_list.kind} list, not ip")
                return ip_list

        raise ListNotFoundError(f"no list named {name!r} on this account")

    def list_items(self, list_id: str) -> list[ListItem]:
        """Return every item on the list, following the page cursors."""
        items: list[ListItem] = []
        cursor: str | None = None

        while True:
            params = {"cursor": cursor} if cursor else {}
            response = self._request(
                "GET", f"/accounts/{self._account_id}/rules/lists/{list_id}/items", params=params
            )
            envelope = Envelope[list[ListItem]].model_validate_json(response.text)
            page = _unwrap(response, envelope)
            items.extend(page)

            info = envelope.result_info
            cursor = info.cursors.after if info is not None and info.cursors is not None else None
            if cursor is None:
                return items

    def add_items(self, list_id: str, ips: list[str], comment: str = "") -> str:
        """Add IPs to the list. Returns the operation id to poll."""
        body = [{"ip": ip, "comment": comment} for ip in ips]
        response = self._request(
            "POST", f"/accounts/{self._account_id}/rules/lists/{list_id}/items", json=body
        )
        envelope = Envelope[Operation].model_validate_json(response.text)
        return _unwrap(response, envelope).operation_id

    def delete_items(self, list_id: str, item_ids: list[str]) -> str:
        """Remove items by id. Returns the operation id to poll."""
        body = {"items": [{"id": item_id} for item_id in item_ids]}
        response = self._request(
            "DELETE", f"/accounts/{self._account_id}/rules/lists/{list_id}/items", json=body
        )
        envelope = Envelope[Operation].model_validate_json(response.text)
        return _unwrap(response, envelope).operation_id

    def get_operation(self, operation_id: str) -> BulkOperation:
        """Return the current status of an add/delete job."""
        response = self._request(
            "GET", f"/accounts/{self._account_id}/rules/lists/bulk_operations/{operation_id}"
        )
        envelope = Envelope[BulkOperation].model_validate_json(response.text)
        return _unwrap(response, envelope)

    def wait_for_operation(
        self, operation_id: str, *, interval: float = 1.0, timeout: float = 60.0
    ) -> None:
        """Ask about the job until it is done. Raise if it fails or takes too long."""
        deadline = time.monotonic() + timeout

        while True:
            operation = self.get_operation(operation_id)
            if operation.status == "completed":
                return
            if operation.status == "failed":
                raise CloudflareError(f"operation {operation_id} failed: {operation.error}")
            if time.monotonic() > deadline:
                raise CloudflareError(f"operation {operation_id} not done after {timeout}s")
            time.sleep(interval)


def _unwrap[T](response: httpx.Response, envelope: Envelope[T]) -> T:
    """Return envelope.result, or raise the right error for a failed call."""
    if response.status_code in (401, 403):
        raise AuthError(f"authentication failed (HTTP {response.status_code})", envelope.errors)
    if not envelope.success or envelope.result is None:
        raise CloudflareError(
            f"Cloudflare API call failed (HTTP {response.status_code})", envelope.errors
        )
    return envelope.result
