<!-- 🤖🤖🤖🤖🤖🤖 -->
# One hosted MCP address for Kigumi in the browser

Status: not started. A follow-up from listing Kigumi in MCP registries (`promotion` skill).

## Why

A registry entry is strongest when it has a public address an agent can connect to. Kigumi has none:

- The desktop app serves MCP on `127.0.0.1`, with a token it makes.
- The browser version has a relay on `kigumi-backend`, but each tab gets its own address and bearer
  token, which end after 24 hours or when MCP is turned off (`kigumi/hosts/pyodide/README.md`,
  "Remote MCP").

So the registry entry is metadata only, and points at setup instructions. With one fixed address,
such as `https://mcp.kumiki.build/mcp`, it could be listed as a remote server that agents add once.

## The idea

One address for everyone. The server works out who is calling and passes the call to that person's
open Kigumi tab, over the relay the browser version already has.

## Telling users apart

The suggestion was cookies. An agent is not a browser, so it has no cookies to send: MCP clients
sign in to a remote server with OAuth, and then send a bearer token with each call. The two halves:

- **The agent**: OAuth against the account Kigumi already signs in with. The first connection opens
  a browser window to sign in; the server needs the OAuth metadata and client registration that MCP
  clients expect.
- **The tab**: already signed in, so it joins the relay as that account, as it does today.

## To decide

- More than one tab open for an account: the most recent, or a tool to choose.
- No tab open: an error that says to open kumiki.build/try, or a small set of tools that work without
  one.
- Whether the per-tab address and token stay as a second way in.
- What the account plan allows: is hosted MCP free or part of a subscription?
- Limits on calls, and on the size of what a call returns.

## Steps

1. Read the MCP authorization spec as it stands, and what Cloudflare offers for it.
2. `kigumi-backend`: the fixed address, OAuth, and a table from account to connected tabs.
3. Kigumi in the browser: join the relay by account; show connected agents in the MCP section.
4. Tests beside the existing `mcp-smoke.cjs`.
5. Add `remotes` to the registry's `server.json` and publish again.
