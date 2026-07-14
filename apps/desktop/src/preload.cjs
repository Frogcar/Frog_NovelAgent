const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("novelRuntime", {
  getConfig: () => ipcRenderer.invoke("runtime:get-config"),
  onBackendStatus: (callback) => {
    const listener = (_event, status) => callback(status);
    ipcRenderer.on("backend:status", listener);
    return () => ipcRenderer.removeListener("backend:status", listener);
  },
  restartBackend: () => ipcRenderer.invoke("runtime:restart-backend"),
  saveFile: (payload) => ipcRenderer.invoke("runtime:save-file", payload),
  openBackup: () => ipcRenderer.invoke("runtime:open-backup"),
  getStoragePaths: () => ipcRenderer.invoke("runtime:get-storage-paths"),
});
