// Small web chat for Azure AI Foundry agents and deployed models.
//
// The browser only talks to this server. Azure credentials (service principal
// or `az login`) stay on the server and are picked up by DefaultAzureCredential.
//
// Two kinds of targets, same as agent_chat.py:
//   - agent: a Foundry agent (e.g. "test-model"). Memory lives in an Azure conversation.
//   - model: a deployed model (e.g. "gpt-oss-120b"). Memory is kept here, in RAM.

import { randomUUID, timingSafeEqual } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";

import express from "express";
import { AIProjectClient } from "@azure/ai-projects";
import { DefaultAzureCredential, getBearerTokenProvider } from "@azure/identity";
import OpenAI from "openai";

const PORT = Number(process.env.PORT || 3000);
function requiredEnv(name) {
  const value = process.env[name];
  if (!value) {
    console.error(`Missing required environment variable: ${name}. Copy .env.example to .env and fill in your resource details.`);
    process.exit(1);
  }
  return value;
}

const PROJECT_ENDPOINT = requiredEnv("AZURE_AI_PROJECT_ENDPOINT");
const OPENAI_ENDPOINT = requiredEnv("AZURE_OPENAI_ENDPOINT");
// "agent:<name>" / "model:<name>" (same format as the CLI).
const DEFAULT_TARGET = process.env.CHAT_TARGET || "agent:test-model";
// Optional: if set, the browser asks for this password (HTTP Basic auth, any username).
const APP_PASSWORD = process.env.APP_PASSWORD || "";
// Chats idle for longer than this are dropped from memory.
const CHAT_TTL_MS = Number(process.env.CHAT_TTL_MINUTES || 120) * 60 * 1000;

const credential = new DefaultAzureCredential();
const project = new AIProjectClient(PROJECT_ENDPOINT, credential);
const modelClient = new OpenAI({
  baseURL: OPENAI_ENDPOINT,
  apiKey: getBearerTokenProvider(credential, "https://ai.azure.com/.default"),
});

// One OpenAI client per agent, pointed at the agent's endpoint
// ({project}/agents/{name}/endpoint/protocols/openai), like
// project_client.get_openai_client(agent_name=...) in the Python CLI.
const agentClients = new Map();
function agentClient(name) {
  if (!agentClients.has(name)) {
    agentClients.set(
      name,
      project.getOpenAIClient({ azureConfig: { agentName: name, allowPreview: true } }),
    );
  }
  return agentClients.get(name);
}

function parseTarget(value) {
  const [rawKind, ...rest] = String(value || "").split(":");
  const name = rest.join(":").trim();
  const kind = { agente: "agent", agent: "agent", modelo: "model", model: "model" }[
    rawKind.trim().toLowerCase()
  ];
  if (!kind || !name) {
    throw Object.assign(new Error(`Invalid target "${value}". Use "agent:<name>" or "model:<name>".`), {
      status: 400,
    });
  }
  return { kind, name };
}

// ---------------------------------------------------------------------------
// Chats, kept in memory. Restarting the server forgets them (for agents the
// conversation still exists in Azure, it just isn't linked to the page anymore).
// ---------------------------------------------------------------------------
const chats = new Map();

async function createChat(kind, name) {
  const chat = { id: randomUUID(), kind, name, lastUsed: Date.now() };
  if (kind === "agent") {
    const conversation = await agentClient(name).conversations.create();
    chat.conversationId = conversation.id;
  } else {
    chat.messages = [];
  }
  chats.set(chat.id, chat);
  return chat;
}

async function ask(chat, text) {
  chat.lastUsed = Date.now();
  if (chat.kind === "agent") {
    const response = await agentClient(chat.name).responses.create({
      conversation: chat.conversationId,
      input: [{ role: "user", content: text }],
    });
    return response.output_text;
  }
  chat.messages.push({ role: "user", content: text });
  try {
    const completion = await modelClient.chat.completions.create({
      model: chat.name,
      messages: chat.messages,
    });
    const answer = completion.choices[0]?.message?.content ?? "";
    chat.messages.push({ role: "assistant", content: answer });
    return answer;
  } catch (err) {
    chat.messages.pop(); // don't keep a question that never got an answer
    throw err;
  }
}

setInterval(() => {
  const cutoff = Date.now() - CHAT_TTL_MS;
  for (const [id, chat] of chats) if (chat.lastUsed < cutoff) chats.delete(id);
}, 60 * 1000).unref();

// ---------------------------------------------------------------------------
// HTTP
// ---------------------------------------------------------------------------
const app = express();
app.disable("x-powered-by");
app.use(express.json({ limit: "100kb" }));

if (APP_PASSWORD) {
  const expected = Buffer.from(APP_PASSWORD);
  app.use((req, res, next) => {
    const [scheme, encoded] = (req.headers.authorization || "").split(" ");
    const given =
      scheme === "Basic" ? Buffer.from(encoded || "", "base64").toString().split(":").slice(1).join(":") : "";
    const givenBuf = Buffer.from(given);
    if (givenBuf.length === expected.length && timingSafeEqual(givenBuf, expected)) return next();
    res.set("WWW-Authenticate", 'Basic realm="Azure agent chat"').status(401).send("Password required");
  });
}

const publicDir = path.join(path.dirname(fileURLToPath(import.meta.url)), "public");
app.use(express.static(publicDir));

app.get("/api/config", (_req, res) => {
  res.json(parseTarget(DEFAULT_TARGET));
});

app.post("/api/chats", async (req, res) => {
  const { kind, name } = parseTarget(`${req.body?.kind}:${req.body?.name}`);
  const chat = await createChat(kind, name);
  res.status(201).json({ id: chat.id, kind: chat.kind, name: chat.name });
});

app.post("/api/chats/:id/messages", async (req, res) => {
  const chat = chats.get(req.params.id);
  if (!chat) return res.status(404).json({ error: "Chat not found (the server may have restarted). Start a new chat." });
  const text = String(req.body?.text || "").trim();
  if (!text) return res.status(400).json({ error: "Empty message" });
  const reply = await ask(chat, text);
  res.json({ reply });
});

app.delete("/api/chats/:id", (req, res) => {
  chats.delete(req.params.id);
  res.status(204).end();
});

// Express 5 forwards rejected promises here.
app.use((err, _req, res, _next) => {
  console.error(err);
  const status = err.status && err.status >= 400 && err.status < 600 ? err.status : 500;
  res.status(status).json({ error: err.message || "Unexpected error" });
});

app.listen(PORT, () => {
  console.log(`Web chat listening on http://localhost:${PORT} (default target: ${DEFAULT_TARGET})`);
});
