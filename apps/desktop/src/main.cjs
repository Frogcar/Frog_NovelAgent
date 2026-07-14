const { app, BrowserWindow, dialog, ipcMain, shell } = require("electron");
const path = require("node:path");
const { BackendProcessManager } = require("./main/backend-process-manager.cjs");
const { openBackupWithDialog, saveFileWithDialog } = require("./main/file-portability.cjs");

const WEB_DEV_URL = "http://127.0.0.1:5173";

let backendManager = null;
let mainWindow = null;
let isQuitting = false;

const configuredUserData = process.env.NOVEL_AGENT_USER_DATA_DIR?.trim();
if (configuredUserData || app.isPackaged) {
  app.setPath(
    "userData",
    configuredUserData ? path.resolve(configuredUserData) : path.join(app.getPath("appData"), "NovelAgent"),
  );
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (!mainWindow) return;
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.focus();
  });

  app.whenReady().then(startApplication).catch(showStartupFailure);
}

async function startApplication() {
  const isDevelopment = !app.isPackaged;
  const developmentRoot = path.resolve(__dirname, "..", "..", "..");
  const rendererRoot = isDevelopment ? developmentRoot : app.getAppPath();
  const processRoot = isDevelopment ? developmentRoot : process.resourcesPath;
  const dataDir = resolveRuntimePath(
    "NOVEL_AGENT_DATA_DIR",
    isDevelopment ? path.join(developmentRoot, "data") : path.join(app.getPath("userData"), "data"),
  );
  const logDir = resolveRuntimePath(
    "NOVEL_AGENT_LOG_DIR",
    isDevelopment ? path.join(developmentRoot, "logs") : path.join(app.getPath("userData"), "logs"),
  );

  backendManager = new BackendProcessManager({
    dataDir,
    isPackaged: app.isPackaged,
    logDir,
    projectRoot: processRoot,
    rendererOrigin: isDevelopment ? WEB_DEV_URL : "null",
    resourcesPath: process.resourcesPath,
  });
  registerRuntimeIpc({ dataDir, logDir });

  backendManager.on("exit", ({ expected }) => {
    if (!expected && mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send("backend:status", {
        status: "offline",
        message: "本地后端意外退出。已保存的数据仍在本机，未提交的表单内容保留在当前窗口。",
      });
    }
  });

  await backendManager.start();
  if (isDevelopment) await waitForRenderer(WEB_DEV_URL);
  createWindow({ isDevelopment, rendererRoot });

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow({ isDevelopment, rendererRoot });
  });
}

function resolveRuntimePath(environmentName, fallback) {
  const configured = process.env[environmentName]?.trim();
  return configured ? path.resolve(configured) : fallback;
}

function registerRuntimeIpc({ dataDir, logDir }) {
  ipcMain.handle("runtime:get-config", () => backendManager?.getRuntimeConfig());
  ipcMain.handle("runtime:restart-backend", async () => {
    const config = await backendManager.restart();
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.webContents.send("backend:status", { status: "online", message: "本地后端已恢复。" });
    }
    return config;
  });
  ipcMain.handle("runtime:save-file", (_event, payload) => saveFileWithDialog(dialog, payload));
  ipcMain.handle("runtime:open-backup", () => openBackupWithDialog(dialog));
  ipcMain.handle("runtime:get-storage-paths", () => ({ dataDir, logDir }));
}

function createWindow({ isDevelopment, rendererRoot }) {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 960,
    minHeight: 640,
    title: "AI 小说创作 Agent",
    webPreferences: {
      contextIsolation: true,
      devTools: isDevelopment,
      nodeIntegration: false,
      preload: path.join(__dirname, "preload.cjs"),
      sandbox: true,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (isSafeExternalUrl(url)) void shell.openExternal(url);
    return { action: "deny" };
  });
  mainWindow.webContents.on("will-navigate", (event, url) => {
    if (!isAllowedRendererUrl(url, isDevelopment)) event.preventDefault();
  });

  if (isDevelopment) {
    void mainWindow.loadURL(WEB_DEV_URL);
  } else {
    void mainWindow.loadFile(path.join(rendererRoot, "apps", "web", "dist", "index.html"));
  }
}

function isAllowedRendererUrl(url, isDevelopment) {
  try {
    const parsed = new URL(url);
    return isDevelopment ? parsed.origin === WEB_DEV_URL : parsed.protocol === "file:";
  } catch {
    return false;
  }
}

function isSafeExternalUrl(url) {
  try {
    const protocol = new URL(url).protocol;
    return protocol === "https:" || protocol === "http:";
  } catch {
    return false;
  }
}

async function waitForRenderer(url) {
  for (let attempt = 0; attempt < 40; attempt += 1) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch {
      // Vite may still be starting.
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error("前端开发服务启动超时，请检查 5173 端口。 ");
}

function showStartupFailure(error) {
  const message = error instanceof Error ? error.message : String(error);
  dialog.showErrorBox("应用启动失败", `${message}\n\n项目数据未被删除。请检查日志后重试。`);
  app.quit();
}

app.on("before-quit", (event) => {
  if (isQuitting || !backendManager) return;
  event.preventDefault();
  isQuitting = true;
  void backendManager.stop().finally(() => app.quit());
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});
