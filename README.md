## f2b-cloudflare-sync

Mirror [fail2ban](https://github.com/fail2ban/fail2ban) bans into a Cloudflare **account-level IP list**, so one WAF custom rule (`ip.src in $f2b_banned`) blocks banned IPs at the edge, before they reach the origin.

> **Status:** work in progress. Nothing to run yet.

## Why

When a site sits behind Cloudflare, the origin only sees Cloudflare's IPs at the TCP level, so fail2ban can't block attackers in the host firewall. Bans enforced in the web server (e.g. nginx `deny`) still let the request reach Cloudflare and open a connection to the origin. Pushing bans to Cloudflare stops them at the edge.

### How this differs from fail2ban's built-in `cloudflare.conf`

fail2ban ships `cloudflare.conf` / `cloudflare-token.conf` actions. They call the older per-zone IP Access Rules API with curl, one request per ban. This tool instead:

- uses a single **account-level list**, so one list covers every zone on the account
- **reconciles** fail2ban's state with the list, fixing drift in both directions (missed unbans, API outages)
- supports **several hosts** sharing one list, where each host only removes the items it added
- retries on rate limits and server errors, and is tested against a mocked API

## Cloudflare setup

### Plan limits

On the **Free** plan (checked 2026-11):

| Limit | Free |
|---|---|
| Custom lists per account | 1 |
| List items, total across all lists | 10,000 |

The single list slot goes to the ban list. 10,000 items is far more than fail2ban holds at once for a few hosts. Paid plans allow more lists; see [Cloudflare's lists docs](https://developers.cloudflare.com/waf/tools/lists/).

### 1. Create the list

Dashboard: `https://dash.cloudflare.com/?to=/:account/configurations/lists` (or search for "lists"). Click **Create list**.

- Name: `f2b_banned` (lowercase letters, digits and underscores only)
- Type: **IP**
- Leave it empty. The tool fills it.

### 2. Create the API token

**My Profile → API Tokens → Create token → Start with an Account policy**

- Scope: Include → your account
- Permission: **Account Filter Lists → Edit**, and nothing else
- Client IP address filtering: your servers' public IPs (recommended once deployed)

Store the token in a password manager. On servers, keep it in an env file readable only by root (`chmod 600`), never in git. See `.env.example`.

Verify:

```sh
curl -s -H "Authorization: Bearer $(read -rsp 'token: ' t; echo $t)" \
  https://api.cloudflare.com/client/v4/user/tokens/verify
```

### 3. Create the WAF rule (per zone)

The list belongs to the account, but the blocking rule is set per zone: **your zone → Security → WAF → Custom rules**.

- Expression: `ip.src in $f2b_banned`
- Action: **Block**

Start with one zone and widen once bans look right.

## Development

```sh
uv sync
uv run ruff check && uv run ruff format --check
uv run mypy
uv run pytest
```

Tests mock the Cloudflare API with [respx](https://lundberg.github.io/respx/). No real token is used in CI.

## License

MIT
