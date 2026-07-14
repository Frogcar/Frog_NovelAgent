/// <reference types="vite/client" />

type NovelRuntimeConfig = {
  apiBaseUrl: string;
  apiVersion: string;
  authToken: string;
  instanceId: string;
};

type BackendRuntimeStatus = {
  status: "offline" | "online";
  message: string;
};

interface Window {
  novelUnsavedGuard?: () => boolean;
  novelRuntime?: {
    getConfig: () => Promise<NovelRuntimeConfig>;
    onBackendStatus: (callback: (status: BackendRuntimeStatus) => void) => () => void;
    restartBackend: () => Promise<NovelRuntimeConfig>;
    saveFile: (payload: { suggestedName: string; bytes: Uint8Array }) => Promise<{
      canceled: boolean;
      fileName?: string;
    }>;
    openBackup: () => Promise<{ canceled: boolean; fileName?: string; bytes?: Uint8Array }>;
    getStoragePaths: () => Promise<{ dataDir: string; logDir: string }>;
  };
}
