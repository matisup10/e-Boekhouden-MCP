# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and releases use
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Unreleased

### Added

- `get_ledger_balances` tool and bundled `LedgerService.get_balances()` for
  single-call ledger balance retrieval (`GET /v1/ledger/balances`).
- Filter operator objects (`eq`, `not_eq`, `like`, `not_like`, `gt`, `gte`,
  `lt`, `lte`, `range`) on list tools and `singular`/`plural` filters on
  `list_units`.
- `max_fetches` detail-hydration budget on `search_mutations` and
  `get_ledger_transactions`.
- Strict MCP input validation for pagination, dates, ranges, enums, invoice
  lines, mutation rows, and batch requests.
- Rate-limit metadata and one-time expired-session recovery.
- Coverage, type checking, security scanning, CodeQL, OSV-Scanner, and release artifact checks.

### Changed

- Bump runtime and development dependency minimums to OSV-clean releases
  (`mcp>=1.30.0,<2`, `python-dotenv>=1.2.2,<2`, `pytest>=9.0.3`, `httpx>=0.29.0,<1`,
  `pydantic>=2.14.0,<3`, `pydantic-settings>=2.15.0,<3`, and updated dev tools).

- Trial balance, profit & loss, and balance sheet reports now use bulk
  `/v1/ledger/balances` with `Decimal` aggregation instead of N+1 per-ledger
  calls.
- Power tools and archive delivery run blocking HTTP calls off the asyncio
  event loop.

### Fixed

- Stop double URL-encoding `StringFilter.like` / `not_like` patterns when
  passed through `httpx`.
- Preserve the active API session across 4xx API errors instead of revoking it.
- Propagate tool-returned error payloads as MCP `isError=True` results and
  inject `MCPConfig.archive_root` directly into the archive tool.
- Preserve explicitly supplied VAT amounts on mutation rows.
- Avoid mutable defaults on invoice and mutation response collections.

## 0.2.0 - 2026-07-21

### Added

- Standalone MCP distribution with its bundled e-Boekhouden API client.
- Read-only default tool surface and operator-controlled write tools.
- Explicit write confirmation, tool annotations, API host guarding, and archive
  path allowlisting.
- Setup instructions for common local MCP clients.
