# Store: Anytype

For teams that keep knowledge and tasks in Anytype.

- Access goes through Anytype's official MCP server (`@anyproto/anytype-mcp`). It talks to the local API of the Anytype desktop app, so the app must be running.
- The API key is created in the app's settings and belongs in the MCP server's configuration, never in workspace files.

## Mapping

| KB | Anytype |
|---|---|
| person, project, decision, topic | an object type of the same name in the team's space (create the types once, with the team's agreement); the body is the object's content |
| task | the built-in Task type, with status, due date and project as properties |
| links between pages | object links and relations |
| handoff | an object of type Handoff: from, to, status (open, taken, done), body, links |

## Setup checks

- List the MCP server's tools and record in capabilities.md which ones search, read, create and update objects. Tool names change between versions, so don't assume them.
- Confirm which space belongs to the team, and who else can see it. Everything written there is visible to them.
- After updating the app, restart the MCP server so it picks up the new API version.

## Handoffs between agents

Agents that share the space hand work over with Handoff objects:

1. The sender creates one: who it's for (an agent or a person), the body, links.
2. The receiver takes it (status: taken).
3. The receiver closes it (status: done) with a link to the result.

If the API also exposes the space's chats, record that at setup. Handoff objects remain the default either way: they have a status, and chat messages don't.

## What stays local

profile.md, capabilities.md, state.md, queue/, journal/ and briefs/ stay in the workspace folder. Only knowledge, tasks and handoffs go to Anytype.
