#!/usr/bin/env node
/**
 * Start the whole app with one command:  npm run dev
 *
 * - API (FastAPI) on http://127.0.0.1:8000 and website (Next.js) on http://localhost:3000
 * - Output from both, prefixed [api] / [web]
 * - Prints the link once both are ready
 * - Ctrl + C stops both (including uvicorn's reloader child process)
 *
 * Options:  npm run dev -- --api-port 8001 --web-port 3001
 */
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const apiDir = path.join(root, "apps", "api");
const webDir = path.join(root, "apps", "web");
const isWindows = process.platform === "win32";

function option(name, fallback) {
  const index = process.argv.indexOf(`--${name}`);
  const value = index > -1 ? Number(process.argv[index + 1]) : fallback;
  if (!Number.isInteger(value) || value < 1 || value > 65535) {
    fail(`--${name} must be a port number (1-65535).`);
  }
  return value;
}

const color = (code, text) =>
  process.stdout.isTTY ? `\x1b[${code}m${text}\x1b[0m` : text;

function fail(message, hint) {
  console.error(color("31", `\n✖ ${message}`));
  if (hint) console.error(`\n${hint}\n`);
  process.exit(1);
}

const apiPort = option("api-port", 8000);
const webPort = option("web-port", 3000);

// ---------------------------------------------------------------- preflight checks

const python = path.join(
  apiDir,
  ".venv",
  isWindows ? "Scripts/python.exe" : "bin/python",
);
if (!existsSync(python)) {
  fail(
    "The API's Python environment is missing (apps/api/.venv).",
    [
      "Set it up once:",
      "  cd apps/api",
      isWindows ? "  py -m venv .venv" : "  python3 -m venv .venv",
      `  ${
        isWindows ? ".\\.venv\\Scripts\\python.exe" : ".venv/bin/python"
      } -m pip install -e ".[dev]"`,
      "Then run  npm run dev  again from the project folder.",
    ].join("\n"),
  );
}
if (spawnSync(python, ["-c", "import fastapi, uvicorn"]).status !== 0) {
  fail(
    "The API's Python packages are not installed.",
    `Run once:  cd apps/api  then  ${
      isWindows ? ".\\.venv\\Scripts\\python.exe" : ".venv/bin/python"
    } -m pip install -e ".[dev]"`,
  );
}

let nextBin;
try {
  nextBin = createRequire(path.join(webDir, "package.json")).resolve(
    "next/dist/bin/next",
  );
} catch {
  fail(
    "The website's packages are not installed.",
    "Run once from the project folder:  npm install",
  );
}

function portFree(port, host) {
  return new Promise((resolve) => {
    const server = net
      .createServer()
      .once("error", () => resolve(false))
      .once("listening", () => server.close(() => resolve(true)))
      .listen(port, host);
  });
}

for (const [label, port, host] of [
  ["API", apiPort, "127.0.0.1"],
  ["website", webPort, "0.0.0.0"],
]) {
  if (!(await portFree(port, host))) {
    fail(
      `Port ${port} (${label}) is already in use, probably by an earlier run.`,
      `Close that window, or use another port:  npm run dev -- --${
        label === "API" ? "api" : "web"
      }-port ${port + 1}`,
    );
  }
}

// ---------------------------------------------------------------- start both

const children = [];

function start(name, colorCode, command, args, cwd, env = {}) {
  const child = spawn(command, args, {
    cwd,
    env: { ...process.env, FORCE_COLOR: "1", ...env },
    stdio: ["ignore", "pipe", "pipe"],
  });
  const prefix = color(colorCode, `[${name}]`);
  for (const stream of [child.stdout, child.stderr]) {
    let buffer = "";
    stream.on("data", (chunk) => {
      buffer += chunk.toString();
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() ?? "";
      for (const line of lines)
        if (line.trim()) console.log(`${prefix} ${line}`);
    });
  }
  child.on("exit", (code) => {
    if (!stopping) {
      console.error(
        color(
          "31",
          `\n${name} stopped (exit code ${code}). Stopping everything.`,
        ),
      );
      stopAll(code ?? 1);
    }
  });
  children.push(child);
  return child;
}

let stopping = false;
function stopAll(exitCode = 0) {
  if (stopping) return;
  stopping = true;
  for (const child of children) {
    if (child.exitCode !== null) continue;
    if (isWindows) {
      // Kill the whole tree: uvicorn --reload and next dev start child processes.
      spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], {
        stdio: "ignore",
      });
    } else {
      child.kill("SIGTERM");
    }
  }
  setTimeout(() => process.exit(exitCode), 300);
}
process.on("SIGINT", () => {
  console.log("\nStopping…");
  stopAll(0);
});
process.on("SIGTERM", () => stopAll(0));

const apiUrl = `http://127.0.0.1:${apiPort}`;
const webUrl = `http://localhost:${webPort}`;

start(
  "api",
  "36",
  python,
  ["-m", "uvicorn", "app.main:app", "--reload", "--port", String(apiPort)],
  apiDir,
  {
    CORS_ORIGINS:
      process.env.CORS_ORIGINS ??
      `http://localhost:${webPort},http://127.0.0.1:${webPort}`,
  },
);
start(
  "web",
  "35",
  process.execPath,
  [nextBin, "dev", "--port", String(webPort)],
  webDir,
  {
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL ?? apiUrl,
    AUTH_URL: process.env.AUTH_URL ?? webUrl,
  },
);

// ---------------------------------------------------------------- ready banner

async function waitFor(url, timeoutMs) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline && !stopping) {
    try {
      const response = await fetch(url);
      if (response.status < 500) return true;
    } catch {
      /* not up yet */
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  return false;
}

const [apiReady, webReady] = await Promise.all([
  waitFor(`${apiUrl}/api/v1/health`, 120_000),
  waitFor(webUrl, 180_000),
]);
if (!stopping) {
  if (apiReady && webReady) {
    console.log(
      color(
        "32",
        [
          "",
          "  ✔ TokenWise is running",
          `     Open:  ${webUrl}/optimizer`,
          `     API:   ${apiUrl}/docs`,
          "     Stop:  Ctrl + C",
          "",
        ].join("\n"),
      ),
    );
  } else {
    console.error(
      color(
        "33",
        `\n⚠ ${
          apiReady ? "Website" : "API"
        } did not become ready in time. See the messages above.`,
      ),
    );
  }
}
