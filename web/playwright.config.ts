import { existsSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { defineConfig } from "@playwright/test";

// Own ports and a throwaway data directory: never touches a running dev setup.
const API = "http://127.0.0.1:8021";
const GOOGLE = "http://127.0.0.1:8022"; // a stand-in, see e2e/fake-google.mjs
const WEB = "http://127.0.0.1:3100";
const root = path.resolve(__dirname, "..");
const venv = [".venv/Scripts/python.exe", ".venv/bin/python"].map((p) => path.join(root, p)).find(existsSync);
const python = process.env.PYTHON ?? venv ?? "python";

export default defineConfig({
  testDir: "./e2e",
  workers: 1, // the tests share one server and its documents
  retries: process.env.CI ? 1 : 0,
  reporter: "list",
  use: {
    baseURL: WEB,
    channel: process.env.PW_CHANNEL, // e.g. "chrome" to use an installed browser
    trace: "retain-on-failure",
  },
  projects: [
    { name: "setup", testMatch: "setup.ts" },
    { name: "app", testMatch: "*.spec.ts", dependencies: ["setup"] },
  ],
  webServer: [
    { command: "node e2e/fake-google.mjs", url: `${GOOGLE}/keys` },
    {
      command: `"${python}" -m uvicorn policy_ai.api.main:create_app --factory --host 127.0.0.1 --port 8021`,
      cwd: root,
      url: `${API}/health`,
      env: {
        ACCESS_TOKEN: "",
        API_KEYS: "",
        SETUP_CODE: "",
        PUBLIC_URL: WEB,
        GOOGLE_CLIENT_ID: "e2e-client",
        GOOGLE_CLIENT_SECRET: "e2e-secret",
        GOOGLE_SIGNUP_DOMAIN: "",
        GOOGLE_DISCOVERY_URL: `${GOOGLE}/.well-known/openid-configuration`,
        AUTO_SEED_DEMO: "false",
        DATA_DIR: mkdtempSync(path.join(tmpdir(), "policy-pulse-e2e-")),
        DATABASE_URL: "",
        LLM_PROVIDER: "mock",
        EMBEDDING_PROVIDER: "offline",
        QDRANT_URL: "http://127.0.0.1:1",
        QDRANT_CLUSTER_ENDPOINT: "",
        RATE_LIMIT_PER_MINUTE: "0",
      },
    },
    {
      command: "npm run build && npx next start -H 127.0.0.1 -p 3100",
      url: WEB,
      timeout: 180_000,
      env: { API_URL: API },
    },
  ],
});
