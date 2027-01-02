<!-- 🤖🤖🤖🤖🤖🤖 -->
# One hosted MCP address for Kigumi in the browser

Status: in progress. Steps 1 to 3 and part of 4 are in pull requests (kigumi-backend #13 and its kumiki counterpart). A follow-up from listing Kigumi in MCP registries (`promotion` skill).

## Why

A registry entry is strongest when it has a public address an agent can connect to. Kigumi has none:

- The desktop app serves MCP on `127.0.0.1`, with a token it makes.
- The browser version has a relay on `kigumi-backend`, but each tab gets its own address and bearer
  token (`kigumi/hosts/pyodide/README.md`, "Remote MCP").

With one fixed address, such as `https://mcp.kumiki.build/mcp`, Kigumi can be listed as a remote server
that agents add once.

## Design

One address for everyone, on the Worker that runs the relay now. An agent signs in with OAuth, its token
says whose account it is, and each call goes to that account's open Kigumi tab.

### Signing in

There are two separate steps, and a different system does each:

- **Who the person is: Supabase Auth**, as now. It holds the Kigumi accounts and the GitHub and Google
  sign-in.
- **What an agent may do: Cloudflare's `workers-oauth-provider`**, a library in our Worker. It registers
  the agent, and issues, refreshes and revokes the agent's tokens. It has no accounts of its own.

They meet at the approval page: the person is signed in to Supabase there, the Worker checks that token
and records the approval under the Supabase user ID. The agent never gets a Supabase token, so it can't
call the model or credit routes.

Supabase's own OAuth server is not used. As of January 2027 it has these open issues in `supabase/auth`:
#2703 (refuses changing loopback ports, which Claude Code uses), #2610 (tokens not bound to one server,
which the MCP spec requires) and #2850 (no Client ID Metadata Documents).

### Decided

- **Several tabs open:** the most recently used one gets the call. A tool lists the tabs, and a call can
  name one.
- **Turning it on:** MCP stays off by default. Once on, it is on for every tab of that browser.
- **Price:** free, with rate limits.
- **Per-tab addresses:** kept, for agents that can't use OAuth. They are routes to the same relay, not
  separate servers.
- **Tool list:** Kigumi's web build publishes it as `mcp-tools.json`, which the backend reads, so the two
  don't drift apart.
- **No tab open:** tools are still listed; a call returns an error that says to open kumiki.build/try.

## Steps

1. `kigumi-backend`: the OAuth library (needs a KV namespace and the `global_fetch_strictly_public`
   flag), the approval page, and the fixed address.
2. `kigumi-backend`: find an account's connected tabs through its session registry, and pass calls on.
3. Kigumi: a `title` on every tool, and a tool list the backend can serve with no tab open.
4. Kigumi in the browser: turning MCP on or off reaches tabs already open; report the tab last used.
   Still to do: offer the shared address in the agent panel, and show connected agents with a way to
   disconnect one (`GET` and `DELETE /mcp-agents`).
5. Reword the MCP instructions: Claude's directory rejects tools that send the agent elsewhere for
   instructions.
6. Privacy policy: what passes through the relay, including the open project's name.
7. Tests beside the existing `mcp-smoke.cjs`, and by hand in Claude and Codex.
8. Add `remotes` to the registry's `server.json` and publish; submit to Claude's connector directory.
