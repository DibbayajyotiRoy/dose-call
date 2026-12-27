# Use Dose Call from your AI agent

Dose Call has an [MCP](https://modelcontextprotocol.io) server, so your AI agent can use your account. You can ask things like:

- "Did Ma take her medicines today?"
- "How did this week's calls go?"
- "What is on the schedule?"
- "Move the blood-pressure tablet to 9 in the evening."
- "Call Ma now." (this places a real call)

## 1. Make a key

The same guide is on the site, with your key filled in: <https://preview-5tqt--dose-call.amplify.app/connect>.

Sign in, choose **Connect your AI agent** on the home page and make a key to copy. It is shown once. The same page gives you the finished command to paste. Below, `<address>` is the address shown there; it already ends in `/mcp`.

## 2. Add it to your agent

**Claude Code**

```bash
claude mcp add --transport http dose-call <address> --header "Authorization: Bearer <key>"
```

**Codex** ([Codex docs](https://developers.openai.com/codex/mcp))

```bash
export DOSE_CALL_KEY="<key>"
codex mcp add dose-call --url <address> --bearer-token-env-var DOSE_CALL_KEY
```

Codex reads the key from `DOSE_CALL_KEY` each time it starts, so keep the first line in your shell profile.

**Other agents** need to support MCP over Streamable HTTP with a custom header:

| Setting | Value |
|---|---|
| Address | `<address>` |
| Header | `Authorization: Bearer <key>` |

Claude's website and phone app are not supported yet: they need OAuth sign-in.

Tested with Claude Code and the official MCP Python client. Codex and other agents have not been tested.

## What the agent can do

| Tool | What it does |
|---|---|
| `get_schedule` | Parent's name, language, medicines and times, phone calls left today |
| `get_today` | Today's doses and calls, and what came of each |
| `get_week` | The last 7 days of calls |
| `set_medicine_times` | Changes the times of one medicine |
| `call_parent_now` | Rings your parent now |

## Safety

- The key works like a password for these five things. Anyone who has it can use them.
- It cannot see or change the phone number, change names or language, read what was said word for word, or delete your account.
- The usual call limits apply.
- Making a new key stops the old one. You can also remove the key in the same menu.
- Your agent's provider sees what the tools return: names, medicines and messages from calls.
