const assert = require("node:assert/strict");
const { once } = require("node:events");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const {
  API_VERSION,
  BackendProcessManager,
  SERVICE_NAME,
  createRuntimeIdentity,
  findAvailablePort,
  isExpectedHealth,
  rotateSidecarLogs,
} = require("../src/main/backend-process-manager.cjs");

test("runtime identities are unique and high entropy", () => {
  const first = createRuntimeIdentity();
  const second = createRuntimeIdentity();

  assert.notEqual(first.instanceId, second.instanceId);
  assert.notEqual(first.authToken, second.authToken);
  assert.ok(first.authToken.length >= 40);
});

test("oversized production logs rotate with bounded retention", () => {
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), "novel-agent-logs-"));
  try {
    fs.writeFileSync(path.join(tempRoot, "sidecar.log"), "current-log");
    fs.writeFileSync(path.join(tempRoot, "sidecar.log.1"), "older-log");
    assert.equal(rotateSidecarLogs(tempRoot, 1, 3), true);
    assert.equal(fs.readFileSync(path.join(tempRoot, "sidecar.log.1"), "utf8"), "current-log");
    assert.equal(fs.readFileSync(path.join(tempRoot, "sidecar.log.2"), "utf8"), "older-log");
  } finally {
    fs.rmSync(tempRoot, { force: true, recursive: true });
  }
});

test("health validation rejects an unrelated backend instance", () => {
  const runtime = { instanceId: "expected-instance" };
  const validHealth = {
    status: "ok",
    service: SERVICE_NAME,
    apiVersion: API_VERSION,
    instanceId: runtime.instanceId,
  };

  assert.equal(isExpectedHealth(validHealth, runtime), true);
  assert.equal(isExpectedHealth({ ...validHealth, instanceId: "other-instance" }, runtime), false);
  assert.equal(isExpectedHealth({ ...validHealth, service: "unrelated-service" }, runtime), false);
});

test("available port allocation uses the loopback stack", async () => {
  const port = await findAvailablePort();

  assert.ok(Number.isInteger(port));
  assert.ok(port > 0 && port <= 65535);
});

test("manager isolates, reports, and recovers an unexpected Sidecar exit", async () => {
  const projectRoot = path.resolve(__dirname, "..", "..", "..");
  const tempRoot = fs.mkdtempSync(path.join(os.tmpdir(), "novel-agent-manager-"));
  const manager = new BackendProcessManager({
    dataDir: path.join(tempRoot, "data"),
    isPackaged: false,
    logDir: path.join(tempRoot, "logs"),
    projectRoot,
    rendererOrigin: "http://127.0.0.1:5173",
    resourcesPath: "",
  });

  try {
    const firstRuntime = await manager.start();
    const unauthorized = await fetch(`${firstRuntime.apiBaseUrl}/api/v1/projects`);
    assert.equal(unauthorized.status, 401);

    const exitEvent = once(manager, "exit");
    manager.child.kill();
    const [exitDetails] = await exitEvent;
    assert.equal(exitDetails.expected, false);

    const secondRuntime = await manager.start();
    assert.notEqual(secondRuntime.instanceId, firstRuntime.instanceId);
    assert.notEqual(secondRuntime.authToken, firstRuntime.authToken);
    await manager.stop();
  } finally {
    await manager.stop();
    fs.rmSync(tempRoot, { force: true, recursive: true });
  }
});
