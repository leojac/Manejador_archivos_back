// Lanza un script de Python con el entorno virtual del proyecto (.venv) si existe.
// Uso: node scripts/py.mjs <argumentos de python>
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const venvPython = [join(root, ".venv", "Scripts", "python.exe"), join(root, ".venv", "bin", "python")].find(existsSync);
const python = venvPython ?? (process.platform === "win32" ? "python" : "python3");

const result = spawnSync(python, process.argv.slice(2), {
  cwd: root,
  stdio: "inherit",
  env: { ...process.env, PYTHONIOENCODING: "utf-8" },
});

if (result.error) {
  console.error(`No se pudo ejecutar ${python}: ${result.error.message}`);
  console.error("Crea el entorno: py -m venv .venv  y  .venv\\Scripts\\python -m pip install -r requirements-dev.txt");
  process.exit(1);
}
process.exit(result.status ?? 1);
