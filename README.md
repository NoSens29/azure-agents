# Azure Agents in Docker

A terminal chat (and a [web chat](web/README.md)) for your Azure AI Foundry **agents** (for example `test-model`) and **deployed models** (for example `gpt-oss-120b`), running inside a Docker container. One image works for all of them: pick who to talk to at startup or with a command inside the chat.

## Agent vs. model

| | Agent | Model |
|---|---|---|
| What it is | An agent created in Foundry, with its own instructions and tools | A plain model deployment (gpt-oss-120b, gpt-4o, etc.) |
| Endpoint | `.../api/projects/<project>` | `.../openai/v1` |
| API call | `responses.create` with a `conversation` | `chat.completions.create` |
| Memory | Stored by Azure in the conversation | Stored by the script (list of messages) |

## Files

| File | Purpose |
|---|---|
| `agent_chat.py` | The chat. Combines the two Azure samples (agent and model) in a loop that keeps the conversation going. |
| `requirements.txt` | Python packages (`azure-ai-projects`, `azure-identity`, `openai`). |
| `Dockerfile` | Builds the container image. |
| `docker-compose.yml` | Optional shortcut to build and run with one command. |
| `.env.example` | Template for the environment variables. Copy it to `.env`. |
| `.gitignore` / `.dockerignore` | Keep `.env` (your secrets) out of git and out of the image. |
| `web/` | Web chat in Node (Express). See [web/README.md](web/README.md). |

## 1. Create a service principal (one time)

Your `az login` session doesn't exist inside Docker, so the app needs its own identity. From your machine:

```bash
az login
az ad sp create-for-rbac --name agustin-agent-app
```

It returns `appId`, `password` and `tenant`. Save them: the `password` is only shown once.

## 2. Grant it access to your AI resource

In the Azure Portal:

1. Open your resource **agustin-master7-3287-resource**.
2. Go to **Access control (IAM)**, then **Add role assignment**.
3. Choose the **Foundry User** role (formerly called *Azure AI User*). Don't use *Azure AI Developer*: it doesn't include agent permissions.
4. Under *Members*, find **agustin-agent-app** and save.

Or from the terminal:

```bash
RESOURCE_ID=$(az resource list --name agustin-master7-3287-resource --query "[0].id" -o tsv)
az role assignment create --assignee <appId> --role "Foundry User" --scope "$RESOURCE_ID"
```

The role can take a few minutes to apply.

## 3. Create the `.env` file

```bash
cp .env.example .env
```

Open `.env` and fill in:

```
AZURE_CLIENT_ID=<appId>
AZURE_TENANT_ID=<tenant>
AZURE_CLIENT_SECRET=<password>
```

The endpoints already have your values. `CHAT_TARGET` sets who the chat starts with (`agente:test-model` or `modelo:gpt-oss-120b`).

## 4. Build and run

With plain Docker:

```bash
docker build -t mi-agente .
docker run -it --rm --env-file .env mi-agente
```

`-it` is required so you can type in the chat. Type `salir` to quit.

Pick an agent or model at startup (overrides `CHAT_TARGET` from `.env`):

```bash
docker run -it --rm --env-file .env mi-agente --agente test-model
docker run -it --rm --env-file .env mi-agente --modelo gpt-oss-120b
```

Send a single message without interactive mode:

```bash
docker run --rm --env-file .env mi-agente --modelo gpt-oss-120b "What is the capital of France?"
```

Or with Docker Compose:

```bash
docker compose run --rm --build agente
docker compose run --rm agente --modelo gpt-oss-120b
```

### Commands inside the chat

| Command | What it does |
|---|---|
| `/agente <name>` | Switch to a Foundry agent, with a new conversation |
| `/modelo <name>` | Switch to a deployed model, with a new conversation |
| `/nuevo` | Start a new conversation with the same target |
| `/ayuda` | Show the commands |
| `salir` | Quit |

Adding another agent or model needs no code changes and no rebuild: just use its name.

## Web chat

Prefer a browser? With the same `.env`:

```bash
docker compose up --build web
```

Then open <http://localhost:3000>. Details in [web/README.md](web/README.md).

## Run without Docker (optional)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
az login
python agent_chat.py
```

Here `DefaultAzureCredential` uses your `az login` session, so no `.env` is needed.

## Troubleshooting

- **401 / 403 / PermissionDenied** (for example `does not have permissions for .../agents/write`): the service principal is missing the **Foundry User** role on the resource, or it hasn't applied yet. Check with `az role assignment list --assignee <appId> --all -o table` and wait a few minutes after assigning it.
- **DefaultAzureCredential failed to retrieve a token**: `.env` wasn't loaded or has a mistyped value. Check that you passed `--env-file .env`.
- **EOFError, or the chat exits right away**: you're missing `-it` in `docker run`.
- **Agent not found**: the agent name must match the one in Foundry exactly.
- **DeploymentNotFound** for a model: use the *deployment* name (shown in Foundry under *Models + endpoints*), which can differ from the model name.

## Next step

If you later deploy this container to Azure (Container Apps or AKS), you can use a **Managed Identity** instead of the secret. `DefaultAzureCredential` picks it up automatically, with no code changes.
