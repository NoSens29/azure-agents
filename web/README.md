# Web chat (Node)

A small web page to chat with your Azure AI Foundry **agents** (for example `test-model`) and **deployed models** (for example `gpt-oss-120b`). It is the browser version of `agent_chat.py` in the repository root and uses the same `.env`.

```
Browser  ──>  Node server (Express)  ──>  Azure AI Foundry
              holds the Azure credentials
```

The browser never sees your Azure credentials: they only live in the server (from `.env` in Docker, or your `az login` session when run locally).

## Files

| File | Purpose |
|---|---|
| `server.js` | Express server. Creates a chat per browser tab and forwards messages to Azure. |
| `public/index.html` | The chat page (plain HTML + JavaScript, no build step). |
| `package.json` / `package-lock.json` | Node dependencies: `@azure/ai-projects`, `@azure/identity`, `openai`, `express`. |
| `Dockerfile` | Builds the web image. |

## How it talks to Azure

Same logic as the Python CLI:

| Target | Call |
|---|---|
| Agent | `project.getOpenAIClient({ azureConfig: { agentName, allowPreview: true } })`, then `conversations.create()` once per chat and `responses.create({ conversation, input })` per message. Azure keeps the memory. |
| Model | An OpenAI client pointed at `AZURE_OPENAI_ENDPOINT`, calling `chat.completions.create`. The server keeps the message history in memory. |

Chats live in the server's memory: restarting the server (or leaving a chat idle for `CHAT_TTL_MINUTES`, 120 by default) starts you from scratch. Use the **New chat** button to start over with the same agent or model.

## Run with Docker Compose (recommended)

From the repository root, with the same `.env` you already use for the CLI (see the main README for the service principal and the **Foundry User** role):

```bash
docker compose up --build web
```

Open <http://localhost:3000>. Stop it with `Ctrl+C` (or `docker compose down`).

Pick another agent or model from the top bar: choose **Agent** or **Model**, type the name, and press **Connect**. The default comes from `CHAT_TARGET` in `.env`.

## Run with plain Docker

```bash
cd web
docker build -t my-agent-web .
docker run --rm -p 127.0.0.1:3000:3000 --env-file ../.env my-agent-web
```

## Run without Docker

Needs Node 20 or newer.

```bash
cd web
npm install
az login
npm start
```

Here `DefaultAzureCredential` uses your `az login` session. You still need to export `AZURE_AI_PROJECT_ENDPOINT` and `AZURE_OPENAI_ENDPOINT` (or load them from `.env`, for example with `node --env-file=../.env server.js`).

## Settings

Set in `.env`. `AZURE_AI_PROJECT_ENDPOINT` and `AZURE_OPENAI_ENDPOINT` are required, same as the CLI; the rest are optional:

| Variable | Default | What it does |
|---|---|---|
| `CHAT_TARGET` | `agent:test-model` | Agent or model the page starts with (`agent:<name>` or `model:<name>`). |
| `APP_PASSWORD` | (empty) | If set, the browser asks for a password (any username). |
| `PORT` | `3000` | Port the server listens on inside the container. |
| `CHAT_TTL_MINUTES` | `120` | Idle chats are forgotten after this many minutes. |

## Sharing it with other people

By default Compose publishes the port only on `127.0.0.1`, so only your machine can open the page. Anyone who can open it can spend your Azure credits, so before sharing it:

1. Set `APP_PASSWORD` in `.env`.
2. Change the port line in `docker-compose.yml` to `"3000:3000"` to accept connections from your network.
3. If it goes on the internet, put it behind HTTPS (for example Azure Container Apps, which gives you HTTPS and lets you use a **Managed Identity** instead of the client secret).

## Troubleshooting

- **The page shows "Could not connect" with 401 / 403 / PermissionDenied**: the service principal is missing the **Foundry User** role, or it hasn't applied yet (see the main README).
- **DefaultAzureCredential failed to retrieve a token**: `.env` wasn't loaded or has a mistyped value.
- **"Chat not found"**: the server restarted or the chat expired. Press **New chat**.
- **Agent not found** / **DeploymentNotFound**: the name must match Foundry exactly (for models, use the *deployment* name).
