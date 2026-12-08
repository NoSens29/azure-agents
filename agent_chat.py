"""Chat por terminal con tus agentes y modelos de Azure AI Foundry.

Podés hablar con:
  - un AGENTE de Foundry (por ejemplo "test-model"), vía AIProjectClient.
  - un MODELO desplegado (por ejemplo "gpt-oss-120b"), vía el endpoint /openai/v1.

Cómo elegir a quién hablarle:
  python agent_chat.py                         -> usa CHAT_TARGET (por defecto agente:test-model)
  python agent_chat.py --agente test-model
  python agent_chat.py --modelo gpt-oss-120b
  python agent_chat.py --modelo gpt-oss-120b "Hola"   -> un solo mensaje y sale

Dentro del chat podés cambiar en cualquier momento:
  /agente <nombre>   /modelo <nombre>   /nuevo   /ayuda   salir

La autenticación la hace DefaultAzureCredential:
  - En tu Mac: usa tu sesión de `az login`.
  - En Docker: usa AZURE_CLIENT_ID / AZURE_TENANT_ID / AZURE_CLIENT_SECRET.
"""

import argparse
import os
import sys

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI

PROJECT_ENDPOINT = os.getenv(
    "AZURE_AI_PROJECT_ENDPOINT",
    "https://agustin-master7-3287-resource.services.ai.azure.com/api/projects/agustin-master7-3287",
)
OPENAI_ENDPOINT = os.getenv(
    "AZURE_OPENAI_ENDPOINT",
    "https://agustin-master7-3287-resource.services.ai.azure.com/openai/v1",
)
# Formato "agente:<nombre>" o "modelo:<nombre>"
DEFAULT_TARGET = os.getenv("CHAT_TARGET", "agente:test-model")

SALIR = {"salir", "exit", "quit"}
AYUDA = """Comandos:
  /agente <nombre>   hablar con un agente de Foundry (ej: /agente test-model)
  /modelo <nombre>   hablar con un modelo desplegado (ej: /modelo gpt-oss-120b)
  /nuevo             empezar una conversación nueva con el mismo destino
  /ayuda             mostrar esta ayuda
  salir              terminar
"""


class AgentChat:
    """Habla con un agente de Foundry. La memoria la guarda Azure (conversation)."""

    def __init__(self, project_client: AIProjectClient, name: str):
        self.name = name
        self.label = f"agente '{name}'"
        self.client = project_client.get_openai_client(agent_name=name)
        self.reset()

    def reset(self) -> None:
        self.conversation = self.client.conversations.create()

    def ask(self, text: str) -> str:
        response = self.client.responses.create(
            conversation=self.conversation.id,
            input=[{"role": "user", "content": text}],
        )
        return response.output_text


class ModelChat:
    """Habla con un modelo desplegado. La memoria la guardamos acá (lista de mensajes)."""

    def __init__(self, openai_client: OpenAI, deployment: str):
        self.name = deployment
        self.label = f"modelo '{deployment}'"
        self.client = openai_client
        self.reset()

    def reset(self) -> None:
        self.messages: list[dict] = []

    def ask(self, text: str) -> str:
        self.messages.append({"role": "user", "content": text})
        completion = self.client.chat.completions.create(
            model=self.name,
            messages=self.messages,
        )
        answer = completion.choices[0].message.content or ""
        self.messages.append({"role": "assistant", "content": answer})
        return answer


def parse_target(value: str) -> tuple[str, str]:
    kind, _, name = value.partition(":")
    kind = kind.strip().lower()
    if kind not in {"agente", "modelo"} or not name.strip():
        raise ValueError(f"CHAT_TARGET inválido: '{value}'. Usá 'agente:<nombre>' o 'modelo:<nombre>'.")
    return kind, name.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Chat con agentes y modelos de Azure AI Foundry")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--agente", help="nombre del agente de Foundry")
    group.add_argument("--modelo", help="nombre del deployment del modelo")
    parser.add_argument("mensaje", nargs="*", help="si lo pasás, manda un solo mensaje y sale")
    args = parser.parse_args()

    if args.agente:
        kind, name = "agente", args.agente
    elif args.modelo:
        kind, name = "modelo", args.modelo
    else:
        kind, name = parse_target(DEFAULT_TARGET)

    one_shot = " ".join(args.mensaje).strip()

    with (
        DefaultAzureCredential() as credential,
        AIProjectClient(
            endpoint=PROJECT_ENDPOINT,
            credential=credential,
            allow_preview=True,
        ) as project_client,
    ):
        token_provider = get_bearer_token_provider(credential, "https://ai.azure.com/.default")
        openai_client = OpenAI(base_url=OPENAI_ENDPOINT, api_key=token_provider)

        def build(kind: str, name: str):
            if kind == "agente":
                return AgentChat(project_client, name)
            return ModelChat(openai_client, name)

        print(f"Conectando al {kind} '{name}'...")
        chat = build(kind, name)

        if one_shot:
            print(f"{chat.name}: {chat.ask(one_shot)}")
            return 0

        print(f"Listo, hablando con el {chat.label}. Escribí /ayuda para ver los comandos.\n")
        while True:
            try:
                text = input("Vos: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not text:
                continue
            if text.lower() in SALIR:
                break

            if text.startswith("/"):
                cmd, _, arg = text[1:].partition(" ")
                cmd, arg = cmd.lower(), arg.strip()
                try:
                    if cmd in {"agente", "modelo"} and arg:
                        chat = build(cmd, arg)
                        print(f"[Ahora hablás con el {chat.label}, conversación nueva]\n")
                    elif cmd == "nuevo":
                        chat.reset()
                        print("[Conversación nueva]\n")
                    else:
                        print(AYUDA)
                except Exception as exc:
                    print(f"[Error] {exc}\n")
                continue

            try:
                print(f"{chat.name}: {chat.ask(text)}\n")
            except Exception as exc:  # muestra el error sin cortar el chat
                print(f"[Error] {exc}\n")

    print("Chau!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
