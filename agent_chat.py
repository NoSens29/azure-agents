"""Chat interactivo con tu agente de Azure AI Foundry.

Lee la configuración desde variables de entorno (ver .env.example).
La autenticación la hace DefaultAzureCredential:
  - En tu Mac: usa tu sesión de `az login`.
  - En Docker: usa AZURE_CLIENT_ID / AZURE_TENANT_ID / AZURE_CLIENT_SECRET.
"""

import os
import sys

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential

ENDPOINT = os.getenv(
    "AZURE_AI_PROJECT_ENDPOINT",
    "https://agustin-master7-3287-resource.services.ai.azure.com/api/projects/agustin-master7-3287",
)
AGENT_NAME = os.getenv("AZURE_AI_AGENT_NAME", "test-model")

SALIR = {"salir", "exit", "quit"}


def main() -> int:
    # Modo de un solo mensaje: python agent_chat.py "Hola agente"
    one_shot = " ".join(sys.argv[1:]).strip()

    print(f"Conectando al agente '{AGENT_NAME}'...")
    with (
        DefaultAzureCredential() as credential,
        AIProjectClient(
            endpoint=ENDPOINT,
            credential=credential,
            allow_preview=True,
        ) as project_client,
    ):
        # Cliente compatible con OpenAI, apuntando a tu agente.
        openai_client = project_client.get_openai_client(agent_name=AGENT_NAME)

        # Una conversación para toda la sesión: el agente recuerda lo anterior.
        conversation = openai_client.conversations.create()

        def preguntar(texto: str) -> str:
            response = openai_client.responses.create(
                conversation=conversation.id,
                input=[{"role": "user", "content": texto}],
            )
            return response.output_text

        if one_shot:
            print(f"Agente: {preguntar(one_shot)}")
            return 0

        print("Listo. Escribí tu mensaje (o 'salir' para terminar).\n")
        while True:
            try:
                texto = input("Vos: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not texto:
                continue
            if texto.lower() in SALIR:
                break
            try:
                print(f"Agente: {preguntar(texto)}\n")
            except Exception as exc:  # muestra el error sin cortar el chat
                print(f"[Error] {exc}\n")

    print("Chau!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
