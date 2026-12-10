#!/usr/bin/env node
// One command for everything: `npm run dev`
//
// The Astra backend (FastAPI) serves the frontend too, so starting it starts the
// whole app on http://localhost:3000. This script:
//   1. finds Python 3.10+ (or uses the existing .venv)
//   2. creates .venv and installs astra-voice/requirements.txt when they changed
//   3. loads .env from the project root (if present)
//   4. starts uvicorn (auto-reload on code changes unless --no-reload)
//   5. waits for /api/health and opens the browser
//
// Flags: --no-reload  --no-open  --port=3001  --test  --benchmark
import { spawn, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const APP = join(ROOT, "astra-voice");
const VENV = join(ROOT, ".venv");
const WIN = process.platform === "win32";
const PY = join(VENV, WIN ? "Scripts/python.exe" : "bin/python");
const args = process.argv.slice(2);
const has = (f) => args.includes(f);
let PORT = Number((args.find((a) => a.startsWith("--port=")) || "").split("=")[1] || process.env.PORT || 3000);

const log = (m) => console.log(`\x1b[36m[astra]\x1b[0m ${m}`);
const die = (m) => { console.error(`\x1b[31m[astra]\x1b[0m ${m}`); process.exit(1); };

function run(cmd, cmdArgs, opts = {}) {
  const r = spawnSync(cmd, cmdArgs, { stdio: "inherit", ...opts });
  return r.status === 0;
}

function findPython() {
  const candidates = WIN ? [["py", ["-3"]], ["python", []], ["python3", []]] : [["python3", []], ["python", []]];
  for (const [cmd, pre] of candidates) {
    const r = spawnSync(cmd, [...pre, "-c", "import sys; print(sys.version_info >= (3, 10))"], { encoding: "utf8" });
    if (r.status === 0 && r.stdout.trim() === "True") return [cmd, pre];
  }
  return null;
}

function ensureVenv() {
  if (!existsSync(PY)) {
    const py = findPython();
    if (!py) die("Python 3.10+ not found. Install it from https://www.python.org/downloads/ and run again.");
    log("Creating Python virtual environment (.venv)…");
    if (!run(py[0], [...py[1], "-m", "venv", VENV])) die("Could not create .venv");
  }
  const reqFiles = ["requirements.txt", "requirements-dev.txt"].map((f) => join(APP, f));
  const hash = createHash("sha256").update(reqFiles.map((f) => readFileSync(f, "utf8")).join("\n")).digest("hex");
  const stamp = join(VENV, ".astra-requirements");
  if (!existsSync(stamp) || readFileSync(stamp, "utf8") !== hash) {
    log("Installing Python dependencies (first run or requirements changed)…");
    if (!run(PY, ["-m", "pip", "install", "--disable-pip-version-check", "-q", "-r", join(APP, "requirements-dev.txt")])) {
      die("pip install failed. Check your internet connection and try again.");
    }
    writeFileSync(stamp, hash);
  }
}

function loadDotEnv() {
  const env = { ...process.env };
  const file = join(ROOT, ".env");
  if (existsSync(file)) {
    for (const line of readFileSync(file, "utf8").split(/\r?\n/)) {
      const m = line.match(/^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)\s*$/);
      if (!m || line.trim().startsWith("#")) continue;
      let v = m[2];
      if (/^(["']).*\1$/.test(v)) v = v.slice(1, -1);
      if (!(m[1] in process.env)) env[m[1]] = v;
    }
    log("Loaded settings from .env");
  }
  // Local runs keep data in astra-voice/data (Docker uses /data).
  if (!env.DATABASE_PATH || env.DATABASE_PATH.startsWith("/data/")) env.DATABASE_PATH = join(APP, "data", "astra.db");
  env.PYTHONIOENCODING = "utf-8";
  return env;
}

function openBrowser(url) {
  const [cmd, a] = WIN ? ["cmd", ["/c", "start", "", url]] : process.platform === "darwin" ? ["open", [url]] : ["xdg-open", [url]];
  spawn(cmd, a, { stdio: "ignore", detached: true }).unref();
}

async function waitHealthy(url, ms = 30000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    try { const r = await fetch(url); if (r.ok) return true; } catch {}
    await new Promise((r) => setTimeout(r, 400));
  }
  return false;
}

// null = free, "astra" = Astra already running there, "other" = another program (e.g. the old Next.js app)
async function portBusy(port) {
  const tryListen = (host) => new Promise((res) => {
    const srv = createServer().once("error", () => res(false)).once("listening", () => srv.close(() => res(true)));
    host ? srv.listen(port, host) : srv.listen(port);
  });
  // Check both: a program on 127.0.0.1 only (e.g. another uvicorn) is invisible to a wildcard bind on Windows.
  const free = (await tryListen("127.0.0.1")) && (await tryListen());
  if (free) return null;
  try {
    const r = await fetch(`http://127.0.0.1:${port}/api/health`, { signal: AbortSignal.timeout(2000) });
    const j = r.ok ? await r.json().catch(() => null) : null;
    return j && j.ok === true ? "astra" : "other";
  } catch { return "other"; }
}

ensureVenv();
const env = loadDotEnv();

// Tests and benchmarks never call a paid/rate-limited conversation model (free tiers allow a few calls a minute).
if (has("--test") || has("--benchmark")) env.ASTRA_LLM = "off";
if (has("--test")) process.exit(run(PY, ["-m", "pytest", "-q"], { cwd: APP, env }) ? 0 : 1);
if (has("--benchmark")) process.exit(run(PY, ["tools/benchmark_nlu.py"], { cwd: APP, env }) ? 0 : 1);

// Always start our own server (current code + current .env). If the port is taken
// (an old Astra, the old Next.js app, anything), use the next free port.
let busy = await portBusy(PORT);
if (busy) {
  const wanted = PORT;
  while (busy && PORT < wanted + 20) { PORT += 1; busy = await portBusy(PORT); }
  log(`\x1b[33mPort ${wanted} is already used by another program\x1b[0m. Using port ${PORT} instead.`);
  log(`To free port ${wanted}, run in PowerShell: Get-NetTCPConnection -LocalPort ${wanted} -State Listen | % { Stop-Process -Id $_.OwningProcess -Force }`);
}

const uvArgs = ["-m", "uvicorn", "server.main:app", "--host", "127.0.0.1", "--port", String(PORT)];
if (!has("--no-reload")) uvArgs.push("--reload", "--reload-dir", "server");
log(`Starting backend + frontend on http://localhost:${PORT} …`);
const server = spawn(PY, uvArgs, { cwd: APP, env, stdio: "inherit" });
let exited = false;
server.on("exit", (code) => { exited = true; process.exit(code ?? 0); });
for (const sig of ["SIGINT", "SIGTERM"]) process.on(sig, () => server.kill(sig));

await new Promise((r) => setTimeout(r, 1500)); // let uvicorn fail fast if the port cannot be bound
if (!exited && await waitHealthy(`http://127.0.0.1:${PORT}/api/health`)) {
  const pw = join(APP, "data", "FIRST_ADMIN_PASSWORD.txt");
  log(`Ready: http://localhost:${PORT}  (Ctrl+C to stop)`);
  if (env.ADMIN_PASSWORD) log(`Log in as "${env.ADMIN_USERNAME || "admin"}" with ADMIN_PASSWORD from .env`);
  else if (existsSync(pw)) log(`First login: see ${pw}`);
  if (!has("--no-open")) openBrowser(`http://localhost:${PORT}/`);
} else {
  log("Server did not answer /api/health within 30 s; check the log above.");
}
