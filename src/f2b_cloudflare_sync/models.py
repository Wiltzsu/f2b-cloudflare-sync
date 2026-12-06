"""Typed models for the Cloudflare Lists API responses."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class CloudflareModel(BaseModel):
    """Base for all API models: immutable, ignores fields we don't use."""

    model_config = ConfigDict(frozen=True, extra="ignore")


class ApiMessage(CloudflareModel):
    """One entry in envelope's `errors` or `messages` array."""

    code: int
    message: str


class Cursors(CloudflareModel):
    """Page markers. `after` is missing on the last page."""

    before: str | None = None
    after: str | None = None


class ResultInfo(CloudflareModel):
    """Paging info that some endpoints add next to `result`."""

    cursors: Cursors | None = None


class Envelope[T](CloudflareModel):
    """The wrapper around every Cloudflare API response."""

    success: bool
    errors: list[ApiMessage]
    messages: list[ApiMessage]
    result: T | None = None
    result_info: ResultInfo | None = None


class IPList(CloudflareModel):
    """One custom list on the account."""

    id: str
    name: str
    description: str = ""
    kind: Literal["ip", "redirect", "hostname", "asn"]
    num_items: int
    num_referencing_filters: int
    created_on: datetime
    modified_on: datetime


class ListItem(CloudflareModel):
    """One IP address on a list."""

    id: str
    ip: str
    comment: str = ""
    created_on: datetime
    modified_on: datetime


class Operation(CloudflareModel):
    """Job id returned by add/delete. Poll it to see when the change is done."""

    operation_id: str


class BulkOperation(CloudflareModel):
    """Status of an add/delete job. `error` is set only when it failed."""

    id: str
    status: Literal["pending", "running", "completed", "failed"]
    error: str = ""
