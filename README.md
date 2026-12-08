# Agentes de Azure en Docker

Chat por terminal con tus **agentes** (por ejemplo `test-model`) y tus **modelos desplegados** (por ejemplo `gpt-oss-120b`) de Azure AI Foundry, corriendo dentro de un container de Docker. Una sola imagen sirve para todos: elegís a quién hablarle al arrancar o con un comando dentro del chat.

## Agente vs. modelo

| | Agente | Modelo |
|---|---|---|
| Qué es | Un agente creado en Foundry, con sus instrucciones y herramientas | Un modelo desplegado "pelado" (gpt-oss-120b, gpt-4o, etc.) |
| Endpoint | `.../api/projects/<proyecto>` | `.../openai/v1` |
| Cómo se llama | `responses.create` con una `conversation` | `chat.completions.create` |
| Memoria | La guarda Azure en la conversación | La guarda el script (lista de mensajes) |

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `agent_chat.py` | El chat. Une los dos códigos que te dio Azure (agente y modelo) en un loop que mantiene la conversación. |
| `requirements.txt` | Paquetes de Python (`azure-ai-projects`, `azure-identity`, `openai`). |
| `Dockerfile` | Arma la imagen del container. |
| `docker-compose.yml` | Atajo opcional para construir y correr con un solo comando. |
| `.env.example` | Plantilla de las variables. Copiala como `.env`. |
| `.gitignore` / `.dockerignore` | Evitan que `.env` (tus secretos) termine en git o dentro de la imagen. |

## 1. Crear el service principal (una sola vez)

Dentro de Docker no existe tu sesión de `az login`, así que la app necesita su propia identidad. Desde tu Mac:

```bash
az login
az ad sp create-for-rbac --name agustin-agent-app
```

Te devuelve `appId`, `password` y `tenant`. Guardalos, el `password` no se vuelve a mostrar.

## 2. Darle permiso sobre tu recurso de AI

En Azure Portal:

1. Abrí tu recurso **agustin-master7-3287-resource**.
2. Entrá en **Access control (IAM)** y después **Add role assignment**.
3. Elegí el rol **Azure AI User**.
4. En *Members*, buscá **agustin-agent-app** y guardá.

El permiso puede tardar unos minutos en aplicarse.

## 3. Crear el archivo `.env`

```bash
cp .env.example .env
```

Abrí `.env` y completá:

```
AZURE_CLIENT_ID=<appId>
AZURE_TENANT_ID=<tenant>
AZURE_CLIENT_SECRET=<password>
```

Los endpoints ya vienen con tus valores. Con `CHAT_TARGET` elegís con quién arranca el chat (`agente:test-model` o `modelo:gpt-oss-120b`).

## 4. Construir y correr

Con Docker directo:

```bash
docker build -t mi-agente .
docker run -it --rm --env-file .env mi-agente
```

`-it` es necesario para que puedas escribir en el chat. Escribí `salir` para terminar.

Elegir agente o modelo al arrancar (pisa el `CHAT_TARGET` del `.env`):

```bash
docker run -it --rm --env-file .env mi-agente --agente test-model
docker run -it --rm --env-file .env mi-agente --modelo gpt-oss-120b
```

Mandar un solo mensaje sin modo interactivo:

```bash
docker run --rm --env-file .env mi-agente --modelo gpt-oss-120b "What is the capital of France?"
```

### Comandos dentro del chat

| Comando | Qué hace |
|---|---|
| `/agente <nombre>` | Cambia a un agente de Foundry, con conversación nueva |
| `/modelo <nombre>` | Cambia a un modelo desplegado, con conversación nueva |
| `/nuevo` | Empieza una conversación nueva con el mismo destino |
| `/ayuda` | Muestra los comandos |
| `salir` | Termina |

Para sumar otro agente o modelo no hay que tocar código ni reconstruir la imagen: solo usás su nombre.

O con Docker Compose:

```bash
docker compose run --rm --build agente
docker compose run --rm agente --modelo gpt-oss-120b
```

## Probarlo sin Docker (opcional)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
az login
python agent_chat.py
```

Acá `DefaultAzureCredential` usa tu sesión de `az login` y no hace falta el `.env`.

## Errores comunes

- **401 / 403 / PermissionDenied**: al service principal le falta el rol **Azure AI User** en el recurso, o todavía no se aplicó. Esperá unos minutos.
- **DefaultAzureCredential failed to retrieve a token**: el `.env` no se cargó o tiene un valor mal copiado. Revisá que usaste `--env-file .env`.
- **EOFError o el chat termina enseguida**: te faltó `-it` en `docker run`.
- **Agent not found**: revisá que el nombre del agente sea exactamente el de Foundry.
- **DeploymentNotFound** con un modelo: el nombre tiene que ser el del *deployment* (lo ves en Foundry, en *Models + endpoints*), que puede ser distinto del nombre del modelo.

## Siguiente paso

Si después desplegás este container en Azure (Container Apps o AKS), podés usar una **Managed Identity** en lugar del secreto. `DefaultAzureCredential` la detecta sola, sin cambiar el código.
