"""Terminal chat with your Azure AI Foundry agents and models.

You can talk to:
  - a Foundry AGENT (e.g. "test-model"), via AIProjectClient.
  - a deployed MODEL (e.g. "gpt-oss-120b"), via the /openai/v1 endpoint.

How to pick who to talk to:
  python agent_chat.py                         -> uses CHAT_TARGET (defaults to agent:test-model)
  python agent_chat.py --agent test-model
  python agent_chat.py --model gpt-oss-120b
  python agent_chat.py --model gpt-oss-120b "Hello"   -> sends one message and exits

Inside the chat you can switch at any time:
  /agent <name>   /model <name>   /new   /help   exit

Authentication is handled by DefaultAzureCredential:
  - On your machine: uses your `az login` session.
  - In Docker: uses AZURE_CLIENT_ID / AZURE_TENANT_ID / AZURE_CLIENT_SECRET.
"""

import argparse
import os
import sys

from azure.ai.projects import AIProjectClient
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import OpenAI


def _required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise SystemExit(
            f"Missing required environment variable: {name}. "
            "Copy .env.example to .env and fill in your resource details."
        )
    return value


PROJECT_ENDPOINT = _required_env("AZURE_AI_PROJECT_ENDPOINT")
OPENAI_ENDPOINT = _required_env("AZURE_OPENAI_ENDPOINT")
# Format: "agent:<name>" or "model:<name>"
DEFAULT_TARGET = os.getenv("CHAT_TARGET", "agent:test-model")

EXIT_WORDS = {"exit", "quit"}
HELP_TEXT = """Commands:
  /agent <name>   talk to a Foundry agent (e.g. /agent test-model)
  /model <name>   talk to a deployed model (e.g. /model gpt-oss-120b)
  /new            start a new conversation with the same target
  /help           show this help
  exit            quit
"""


class AgentChat:
    """Talks to a Foundry agent. Azure keeps the memory (conversation)."""

    def __init__(self, project_client: AIProjectClient, name: str):
        self.name = name
        self.label = f"agent '{name}'"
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
    """Talks to a deployed model. We keep the memory here (message list)."""

    def __init__(self, openai_client: OpenAI, deployment: str):
        self.name = deployment
        self.label = f"model '{deployment}'"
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
    if kind not in {"agent", "model"} or not name.strip():
        raise ValueError(f"Invalid CHAT_TARGET: '{value}'. Use 'agent:<name>' or 'model:<name>'.")
    return kind, name.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Chat with Azure AI Foundry agents and models")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--agent", help="name of the Foundry agent")
    group.add_argument("--model", help="name of the model deployment")
    parser.add_argument("message", nargs="*", help="if given, sends a single message and exits")
    args = parser.parse_args()

    if args.agent:
        kind, name = "agent", args.agent
    elif args.model:
        kind, name = "model", args.model
    else:
        kind, name = parse_target(DEFAULT_TARGET)

    one_shot = " ".join(args.message).strip()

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
            if kind == "agent":
                return AgentChat(project_client, name)
            return ModelChat(openai_client, name)

        print(f"Connecting to {kind} '{name}'...")
        chat = build(kind, name)

        if one_shot:
            print(f"{chat.name}: {chat.ask(one_shot)}")
            return 0

        print(f"Ready, talking to the {chat.label}. Type /help to see the commands.\n")
        while True:
            try:
                text = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                break
            if not text:
                continue
            if text.lower() in EXIT_WORDS:
                break

            if text.startswith("/"):
                cmd, _, arg = text[1:].partition(" ")
                cmd, arg = cmd.lower(), arg.strip()
                try:
                    if cmd in {"agent", "model"} and arg:
                        chat = build(cmd, arg)
                        print(f"[Now talking to the {chat.label}, new conversation]\n")
                    elif cmd == "new":
                        chat.reset()
                        print("[New conversation]\n")
                    else:
                        print(HELP_TEXT)
                except Exception as exc:
                    print(f"[Error] {exc}\n")
                continue

            try:
                print(f"{chat.name}: {chat.ask(text)}\n")
            except Exception as exc:  # show the error without breaking the chat
                print(f"[Error] {exc}\n")

    print("Bye!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
