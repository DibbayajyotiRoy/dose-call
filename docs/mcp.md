# Use Dose Call from your AI agent

**Easiest:** follow the [guide on the site](https://preview-5tqt--dose-call.amplify.app/connect). It fills in your key and address.

## Set up by hand

Make a key on that page. `<address>` is shown there too.

**Claude Code**

```bash
claude mcp add --transport http dose-call <address> --header "Authorization: Bearer <key>"
```

**Codex**

```bash
export DOSE_CALL_KEY="<key>"   # keep this line in your shell profile
codex mcp add dose-call --url <address> --bearer-token-env-var DOSE_CALL_KEY
```

**Others:** any agent that supports MCP over Streamable HTTP with a custom header.

Tested with Claude Code. Codex is untested. Claude's website and phone app do not work yet (they need OAuth).

## What it can do

| Tool | Job |
|---|---|
| `get_people` | List who you look after |
| `get_schedule` | Show medicines and times |
| `get_today` | Show today's calls and answers |
| `get_week` | Show the last 7 days |
| `set_medicine_times` | Change one medicine's times |
| `leave_note` | Pass on a message in the next call |
| `call_parent_now` | Ring them, for real |

Each tool but `get_people` takes `person` (name or id). With several people, the `get_` tools answer for all; the others need it.

## Safety

- Keep the key private. It works like a password.
- It cannot see or change the phone number, or delete your account.
- The daily call limits still apply.
- A new key stops the old one.
- Your agent's provider sees names, medicines and call messages.
