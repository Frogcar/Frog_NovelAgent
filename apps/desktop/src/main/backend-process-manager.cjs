const { spawn } = require("node:child_process");
const { randomBytes, randomUUID } = require("node:crypto");
const { EventEmitter } = require("node:events");
const fs = require("node:fs");
const net = require("node:net");
const path = require("node:path");

const API_VERSION = "v1";
const SERVICE_NAME = "novel-agent-backend";

class BackendProcessManager extends EventEmitter {
  constructor(options) {
    super();
    this.options = options;
    this.child = null;
    this.runtime = null;
    this.logStream = null;
    this.stopping = false;
  }

  async start() {
    if (this.child && this.runtime) return this.getRuntimeConfig();

    const port = await findAvailablePort();
    const identity = createRuntimeIdentity();
    this.runtime = {
      ...identity,
      apiBaseUrl: `http://127.0.0.1:${port}`,
      apiVersion: API_VERSION,
      port,
    };
    this.stopping = false;

    fs.mkdirSync(this.options.dataDir, { recursive: true });
    fs.mkdirSync(this.options.logDir, { recursive: true });
    rotateSidecarLogs(this.options.logDir);
    this.logStream = fs.createWriteStream(path.join(this.options.logDir, "sidecar.log"), { flags: "a" });

    const launch = this.resolveLaunchCommand();
    const child = spawn(launch.command, launch.args, {
      cwd: this.options.projectRoot,
      env: {
        ...process.env,
        NOVEL_AGENT_AUTH_TOKEN: this.runtime.authToken,
        NOVEL_AGENT_DATA_DIR: this.options.dataDir,
        NOVEL_AGENT_HOST: "127.0.0.1",
        NOVEL_AGENT_INSTANCE_ID: this.runtime.instanceId,
        NOVEL_AGENT_LOG_DIR: this.options.logDir,
        NOVEL_AGENT_PARENT_PID: String(process.pid),
        NOVEL_AGENT_PORT: String(port),
        NOVEL_AGENT_RENDERER_ORIGIN: this.options.rendererOrigin,
      },
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true,
    });
    this.child = child;
    child.stdout.pipe(this.logStream, { end: false });
    child.stderr.pipe(this.logStream, { end: false });
    child.once("exit", (code, signal) => this.handleExit(child, code, signal));

    try {
      await this.waitUntilReady(child);
      return this.getRuntimeConfig();
    } catch (error) {
      await this.forceStopChild(child);
      throw error;
    }
  }

  getRuntimeConfig() {
    if (!this.runtime) throw new Error("本地后端尚未启动");
    return {
      apiBaseUrl: this.runtime.apiBaseUrl,
      apiVersion: this.runtime.apiVersion,
      authToken: this.runtime.authToken,
      instanceId: this.runtime.instanceId,
    };
  }

  async restart() {
    await this.stop();
    return this.start();
  }

  async stop() {
    const child = this.child;
    const runtime = this.runtime;
    if (!child) return;

    this.stopping = true;
    if (runtime) {
      try {
        await fetch(`${runtime.apiBaseUrl}/internal/shutdown`, {
          method: "POST",
          headers: { Authorization: `Bearer ${runtime.authToken}` },
        });
      } catch {
        // The process may already be exiting; the bounded wait below handles it.
      }
    }

    if (!(await waitForExit(child, 3000))) await this.forceStopChild(child);
    this.clearRuntime(child);
  }

  resolveLaunchCommand() {
    if (this.options.isPackaged) {
      return {
        command: path.join(this.options.resourcesPath, "sidecar", "novel-agent-backend.exe"),
        args: [],
      };
    }

    const python = path.join(this.options.projectRoot, ".venv", "Scripts", "python.exe");
    if (!fs.existsSync(python)) throw new Error("未找到 .venv 中的 Python，请先按 README 安装开发依赖。");
    return { command: python, args: ["-m", "backend.sidecar"] };
  }

  async waitUntilReady(child) {
    const attempts = this.options.isPackaged ? 120 : 40;
    for (let attempt = 0; attempt < attempts; attempt += 1) {
      if (child.exitCode !== null) throw new Error("本地后端在就绪前退出，请查看 sidecar.log。 ");
      try {
        const response = await fetch(`${this.runtime.apiBaseUrl}/health`);
        if (response.ok) {
          const health = await response.json();
          if (isExpectedHealth(health, this.runtime)) return;
        }
      } catch {
        // Sidecar may still be starting.
      }
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    throw new Error("本地后端启动超时，请查看 sidecar.log。 ");
  }

  async forceStopChild(child) {
    if (child.exitCode === null) child.kill();
    await waitForExit(child, 1000);
    this.clearRuntime(child);
  }

  handleExit(child, code, signal) {
    if (child !== this.child) return;
    const expected = this.stopping;
    this.clearRuntime(child);
    this.emit("exit", { code, expected, signal });
  }

  clearRuntime(child) {
    if (child !== this.child) return;
    this.child = null;
    this.runtime = null;
    this.stopping = false;
    if (this.logStream) {
      this.logStream.end();
      this.logStream = null;
    }
  }
}

function createRuntimeIdentity() {
  return {
    authToken: randomBytes(32).toString("base64url"),
    instanceId: randomUUID(),
  };
}

function findAvailablePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.unref();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      const port = typeof address === "object" && address ? address.port : null;
      server.close((error) =>
        error || port === null ? reject(error ?? new Error("无法分配本地端口")) : resolve(port),
      );
    });
  });
}

function isExpectedHealth(health, runtime) {
  return (
    health?.status === "ok" &&
    health?.service === SERVICE_NAME &&
    health?.apiVersion === API_VERSION &&
    health?.instanceId === runtime.instanceId
  );
}

function waitForExit(child, timeoutMs) {
  if (child.exitCode !== null) return Promise.resolve(true);
  return new Promise((resolve) => {
    const timeout = setTimeout(() => {
      child.removeListener("exit", handleExit);
      resolve(false);
    }, timeoutMs);
    const handleExit = () => {
      clearTimeout(timeout);
      resolve(true);
    };
    child.once("exit", handleExit);
  });
}

function rotateSidecarLogs(logDir, maxBytes = 5 * 1024 * 1024, retained = 3) {
  const current = path.join(logDir, "sidecar.log");
  if (!fs.existsSync(current) || fs.statSync(current).size < maxBytes) return false;
  const oldest = `${current}.${retained}`;
  if (fs.existsSync(oldest)) fs.rmSync(oldest, { force: true });
  for (let index = retained - 1; index >= 1; index -= 1) {
    const source = `${current}.${index}`;
    if (fs.existsSync(source)) fs.renameSync(source, `${current}.${index + 1}`);
  }
  fs.renameSync(current, `${current}.1`);
  return true;
}

module.exports = {
  API_VERSION,
  BackendProcessManager,
  SERVICE_NAME,
  createRuntimeIdentity,
  findAvailablePort,
  isExpectedHealth,
  rotateSidecarLogs,
};
