# Agente de Azure en Docker

Chat por terminal con tu agente **test-model** de Azure AI Foundry, corriendo dentro de un container de Docker.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `agent_chat.py` | El chat. Basado en el código que te dio Azure, pero en un loop que mantiene la misma conversación. |
| `requirements.txt` | Paquetes de Python (`azure-ai-projects`, `azure-identity`). |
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

El endpoint y el nombre del agente ya vienen con tus valores.

## 4. Construir y correr

Con Docker directo:

```bash
docker build -t mi-agente .
docker run -it --rm --env-file .env mi-agente
```

`-it` es necesario para que puedas escribir en el chat. Escribí `salir` para terminar.

Para mandar un solo mensaje sin modo interactivo:

```bash
docker run --rm --env-file .env mi-agente "Hola test-model"
```

O con Docker Compose:

```bash
docker compose run --rm --build agente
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
- **Agent not found**: revisá que `AZURE_AI_AGENT_NAME` sea exactamente el nombre del agente en Foundry.

## Siguiente paso

Si después desplegás este container en Azure (Container Apps o AKS), podés usar una **Managed Identity** en lugar del secreto. `DefaultAzureCredential` la detecta sola, sin cambiar el código.
