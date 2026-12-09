# Azure AI Foundry Agents in Docker

Terminal chat (and a [web chat](web/README.md)) with your **agents** (e.g. `test-model`) and your **deployed models** (e.g. `gpt-oss-120b`) in Azure AI Foundry, running inside a Docker container. One image works for all of them: choose who to talk to at startup, or switch with a command inside the chat.

## Agent vs. model

| | Agent | Model |
|---|---|---|
| What it is | An agent created in Foundry, with its own instructions and tools | A "bare" deployed model (gpt-oss-120b, gpt-4o, etc.) |
| Endpoint | `.../api/projects/<project>` | `.../openai/v1` |
| How it's called | `responses.create` with a `conversation` | `chat.completions.create` |
| Memory | Kept by Azure in the conversation | Kept by the script (message list) |

## Files

| File | What it's for |
|---|---|
| `agent_chat.py` | The chat itself. Combines the two code samples Azure gives you (agent and model) into a loop that keeps the conversation going. |
| `requirements.txt` | Python packages (`azure-ai-projects`, `azure-identity`, `openai`). |
| `Dockerfile` | Builds the container image. |
| `docker-compose.yml` | Optional shortcut to build and run with a single command. |
| `.env.example` | Variable template. Copy it as `.env`. |
| `.gitignore` / `.dockerignore` | Keep `.env` (your secrets) out of git and out of the image. |
| `web/` | Web chat in Node (Express). See [web/README.md](web/README.md). |

## 1. Create the service principal (one-time)

Inside Docker there's no `az login` session, so the app needs its own identity. From your machine:

```bash
az login
az ad sp create-for-rbac --name my-agent-app
```

It returns `appId`, `password` and `tenant`. Save them — the `password` is shown only once.

## 2. Grant it access to your AI resource

In the Azure Portal:

1. Open your **AI Foundry resource**.
2. Go to **Access control (IAM)**, then **Add role assignment**.
3. Choose the **Foundry User** role (formerly called *Azure AI User*). Don't use *Azure AI Developer*: it doesn't include agent permissions.
4. Under *Members*, search for **my-agent-app** and save.

Or from the terminal:

```bash
RESOURCE_ID=$(az resource list --name <your-resource-name> --query "[0].id" -o tsv)
az role assignment create --assignee <appId> --role "Foundry User" --scope "$RESOURCE_ID"
```

The permission can take a few minutes to apply.

## 3. Create the `.env` file

```bash
cp .env.example .env
```

Open `.env` and fill in:

```
AZURE_CLIENT_ID=<appId>
AZURE_TENANT_ID=<tenant>
AZURE_CLIENT_SECRET=<password>
AZURE_AI_PROJECT_ENDPOINT=https://<your-resource-name>.services.ai.azure.com/api/projects/<your-project-name>
AZURE_OPENAI_ENDPOINT=https://<your-resource-name>.services.ai.azure.com/openai/v1
```

You'll find your resource and project names in the Azure AI Foundry portal, on your project's overview page. `CHAT_TARGET` picks who the chat talks to on startup (`agent:test-model` or `model:gpt-oss-120b`).

## 4. Build and run

With plain Docker:

```bash
docker build -t my-agent .
docker run -it --rm --env-file .env my-agent
```

`-it` is required so you can type in the chat. Type `exit` to quit.

Choose an agent or model at startup (overrides `CHAT_TARGET` from `.env`):

```bash
docker run -it --rm --env-file .env my-agent --agent test-model
docker run -it --rm --env-file .env my-agent --model gpt-oss-120b
```

Send a single message without interactive mode:

```bash
docker run --rm --env-file .env my-agent --model gpt-oss-120b "What is the capital of France?"
```

### Commands inside the chat

| Command | What it does |
|---|---|
| `/agent <name>` | Switch to a Foundry agent, with a new conversation |
| `/model <name>` | Switch to a deployed model, with a new conversation |
| `/new` | Start a new conversation with the same target |
| `/help` | Show the commands |
| `exit` / `quit` | Quit |

To add another agent or model you don't need to touch code or rebuild the image — just use its name.

Or with Docker Compose:

```bash
docker compose run --rm --build agent
docker compose run --rm agent --model gpt-oss-120b
```

## Web chat

Prefer a browser? With the same `.env`:

```bash
docker compose up --build web
```

Then open <http://localhost:3000>. Details in [web/README.md](web/README.md).

## Trying it without Docker (optional)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
az login
python agent_chat.py
```

Here `DefaultAzureCredential` uses your `az login` session, so `.env` isn't needed — but `AZURE_AI_PROJECT_ENDPOINT` and `AZURE_OPENAI_ENDPOINT` must still be set (export them, or use a `.env` loader).

## Common errors

- **401 / 403 / PermissionDenied** (e.g. `does not have permissions for .../agents/write`): the service principal is missing the **Foundry User** role on the resource, or it hasn't propagated yet. Check with `az role assignment list --assignee <appId> --all -o table` and wait a few minutes after assigning it.
- **DefaultAzureCredential failed to retrieve a token**: `.env` wasn't loaded or has a value that was copied wrong. Check that you used `--env-file .env`.
- **EOFError or the chat exits immediately**: you're missing `-it` in `docker run`.
- **Agent not found**: check that the agent name matches exactly the one in Foundry.
- **DeploymentNotFound** with a model: the name has to be the *deployment* name (shown in Foundry under *Models + endpoints*), which can differ from the model's name.

## Next step

If you later deploy this container on Azure (Container Apps or AKS), you can use a **Managed Identity** instead of the secret. `DefaultAzureCredential` picks it up automatically, with no code changes.
