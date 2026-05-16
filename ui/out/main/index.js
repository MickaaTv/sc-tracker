"use strict";
const electron = require("electron");
const path = require("path");
const child_process = require("child_process");
const url = require("url");
const http = require("http");
const __dirname$1 = path.dirname(url.fileURLToPath(require("url").pathToFileURL(__filename).href));
const isDev = !electron.app.isPackaged;
const API_URL = "http://127.0.0.1:8765";
let apiProcess = null;
function startApiServer() {
  const root = isDev ? path.join(__dirname$1, "..", "..", "..", "..") : process.resourcesPath;
  const uvicorn = path.join(root, "venv", "Scripts", "uvicorn.exe");
  apiProcess = child_process.spawn(
    uvicorn,
    ["api.main:app", "--host", "127.0.0.1", "--port", "8765"],
    { cwd: root, env: { ...process.env, PYTHONPATH: root }, stdio: "ignore" }
  );
  apiProcess.on("error", (e) => console.error("API error:", e));
}
function waitForApi(retries = 30, delay = 500) {
  return new Promise((resolve) => {
    let n = 0;
    function try_() {
      setTimeout(() => {
        http.get(API_URL, () => resolve()).on("error", () => {
          if (++n < retries) try_();
          else resolve();
        });
      }, delay);
    }
    try_();
  });
}
function createWindow() {
  const win = new electron.BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 900,
    minHeight: 600,
    backgroundColor: "#0d1117",
    titleBarStyle: "hidden",
    titleBarOverlay: { color: "#0d1117", symbolColor: "#8b949e", height: 32 },
    webPreferences: {
      preload: path.join(__dirname$1, "../preload/index.cjs"),
      contextIsolation: true,
      nodeIntegration: false
    }
  });
  if (isDev) {
    win.loadURL("http://localhost:5173");
  } else {
    win.loadFile(path.join(__dirname$1, "../renderer/index.html"));
  }
}
electron.app.whenReady().then(async () => {
  if (!isDev) {
    startApiServer();
    await waitForApi();
  }
  createWindow();
});
electron.app.on("window-all-closed", () => {
  if (apiProcess) apiProcess.kill();
  if (process.platform !== "darwin") electron.app.quit();
});
electron.app.on("before-quit", () => {
  if (apiProcess) apiProcess.kill();
});
