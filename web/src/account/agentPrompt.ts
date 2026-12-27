import { MCP_URL } from '../api'

export const claudeCommand = (key: string) => `claude mcp add --transport http --scope user dose-call ${MCP_URL} --header "Authorization: Bearer ${key}"`

export const codexCommands = (key: string) => `export DOSE_CALL_KEY="${key}"\ncodex mcp add dose-call --url ${MCP_URL} --bearer-token-env-var DOSE_CALL_KEY`

/** One block a person pastes into their agent, which then sets itself up. */
export const agentPrompt = (key: string) => `Set up Dose Call for me.

Dose Call phones my family at each medicine time, in their language, and tells me what they said. Its tools let you read that and manage the schedule.

Add a remote MCP server:
- name: dose-call
- transport: Streamable HTTP
- address: ${MCP_URL}
- header: Authorization: Bearer ${key}

If a server called dose-call is already set up, replace it (in Claude Code, first run: claude mcp remove --scope user dose-call).

If you are Claude Code, run this:
${claudeCommand(key)}

If you are Codex, run these, and add the export line to my shell profile so the key is there next time:
${codexCommands(key)}

Any other agent: add it in your own MCP configuration.

Rules:
- Do not repeat the key back to me, commit it, or save it in a project file.
- If the dose-call tools do not appear, tell me to restart you.
- Then check it works: call get_schedule and tell me what you found.
- During set-up, never call call_parent_now and never change anything.
`
