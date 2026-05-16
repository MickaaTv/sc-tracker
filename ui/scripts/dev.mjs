import { spawn } from "child_process";
import { resolve, dirname } from "path";
import { fileURLToPath } from "url";
import { createRequire } from "module";

const __dirname = dirname(fileURLToPath(import.meta.url));
const require   = createRequire(import.meta.url);
const root      = resolve(__dirname, "..");

// Delete ELECTRON_RUN_AS_NODE (set by VSCode) so Electron can load its native module
const env = { ...process.env };
delete env.ELECTRON_RUN_AS_NODE;

const evBin = resolve(root, "node_modules/electron-vite/bin/electron-vite.js");
const ps = spawn(process.execPath, [evBin, "dev"], { stdio: "inherit", env, cwd: root });
ps.on("close", (code) => process.exit(code ?? 0));
