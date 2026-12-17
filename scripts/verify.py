"""Verificación local completa: reproduce lo que corre la CI para no descubrir errores al subir.

Uso:
    npm run verify    # todo, incluido pytest con cobertura (antes de abrir un PR / en pre-push)
    npm run check     # rápido, sin pytest (pre-commit)

Si el entorno está incompleto se detiene ahí; si no, cada paso corre aunque otro falle,
para ver todos los errores de una sola vez.
Sale con código 1 si algo falló.
"""

import argparse
import ast
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import re
import subprocess
import sys
import time
import tomllib

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
CONFIG_MODULE = APP / "core" / "config.py"
PY_DIRS = ["app", "tests", "scripts"]
REQUIRED_FILES = [
    "README.md",
    ".env.example",
    ".gitignore",
    "pyproject.toml",
    "requirements.in",
    "requirements.txt",
    "requirements-dev.in",
    "requirements-dev.txt",
    "Dockerfile",
    ".dockerignore",
    "docker-compose.prod.yml",
]
FORBIDDEN_TRACKED = [
    r"(^|/)\.env$",
    r"(^|/)\.env\.(?!example$)",
    r"(^|/)\.venv/",
    r"\.(pem|key|p12|pfx)$",
    r"__pycache__/",
]


@dataclass
class Result:
    name: str
    ok: bool
    seconds: float
    detail: str = ""


@dataclass
class Runner:
    results: list[Result] = field(default_factory=list)

    def step(self, name: str, action: Callable[[], list[str]]) -> None:
        print(f"\n=== {name} ===", flush=True)
        started = time.perf_counter()
        try:
            problems = action()
        except Exception as exc:  # un paso roto no debe impedir que corran los demás
            problems = [f"El paso falló de forma inesperada: {exc!r}"]
        for problem in problems:
            print(f"  - {problem}")
        elapsed = time.perf_counter() - started
        self.results.append(Result(name, not problems, elapsed, f"{len(problems)} problema(s)" if problems else ""))
        print(f"  -> {'OK' if not problems else 'FALLO'} ({elapsed:.1f}s)", flush=True)


def run_command(args: list[str]) -> list[str]:
    """Ejecuta un comando mostrando su salida; devuelve un problema si el código de salida no es 0."""
    completed = subprocess.run([sys.executable, *args], cwd=ROOT, check=False)
    if completed.returncode != 0:
        return [f"`python {' '.join(args)}` terminó con código {completed.returncode}."]
    return []


def check_installed_packages() -> list[str]:
    """Las dependencias directas (.in) deben estar instaladas en la versión del candado (.txt)."""
    lock = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    problems: list[str] = []
    for name in ("requirements.in", "requirements-dev.in"):
        for package in re.findall(r"^([A-Za-z0-9][\w.-]*)", (ROOT / name).read_text(encoding="utf-8"), re.M):
            locked = re.findall(rf"^{re.escape(package)}(?:\[[^\]]*\])?==([^\s;]+)", lock, re.M | re.I)
            try:
                installed = version(package)
            except PackageNotFoundError:
                problems.append(f"Falta el paquete {package}.")
                continue
            if locked and installed not in locked:
                problems.append(f"{package} está en {installed} y el proyecto usa {' o '.join(locked)}.")
    if problems:
        problems.append(
            "`npm install` no instala los paquetes de Python. Ejecuta: "
            f'"{sys.executable}" -m pip install -r requirements-dev.txt'
        )
    return problems


def check_environment() -> list[str]:
    problems: list[str] = []
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    required = pyproject["project"].get("requires-python", "")
    match = re.search(r">=\s*(\d+)\.(\d+)", required)
    if match and sys.version_info[:2] < (int(match[1]), int(match[2])):
        problems.append(f"Se requiere Python {required}; esta es {sys.version_info.major}.{sys.version_info.minor}.")
    problems += check_installed_packages()
    return problems


def check_required_files() -> list[str]:
    return [f"Falta el archivo obligatorio {name}." for name in REQUIRED_FILES if not (ROOT / name).exists()]


def check_compile() -> list[str]:
    return run_command(["-m", "compileall", "-q", *PY_DIRS])


def check_ruff() -> list[str]:
    return run_command(["-m", "ruff", "check", *PY_DIRS])


def check_format() -> list[str]:
    return run_command(["-m", "ruff", "format", "--check", *PY_DIRS])


def app_modules() -> set[str]:
    return {
        path.relative_to(ROOT).as_posix()
        for path in APP.rglob("*.py")
        if path.name != "__init__.py" and "__pycache__" not in path.parts
    }


def check_mypy_file_list() -> list[str]:
    """Todo módulo de app/ debe estar en la lista de mypy y toda entrada debe existir."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    listed = set(pyproject.get("tool", {}).get("mypy", {}).get("files", []))
    problems = [f"{path} no está en [tool.mypy].files de pyproject.toml." for path in sorted(app_modules() - listed)]
    problems += [
        f"{path} está en la lista de mypy pero ya no existe; quítalo."
        for path in sorted(listed)
        if not (ROOT / path).exists()
    ]
    return problems


def check_mypy() -> list[str]:
    return run_command(["-m", "mypy"])


def check_env_example() -> list[str]:
    """Toda variable APP_* que lee la configuración debe estar documentada en .env.example."""
    sys.path.insert(0, str(ROOT))
    from app.core.config import Settings

    used = {f"APP_{name.upper()}" for name in Settings.model_fields}
    documented = set(re.findall(r"^#?\s*(APP_[A-Z0-9_]+)=", (ROOT / ".env.example").read_text(encoding="utf-8"), re.M))
    problems = [f"{name} se lee en config.py pero no está en .env.example." for name in sorted(used - documented)]
    problems += [f"{name} está en .env.example pero config.py no la lee." for name in sorted(documented - used)]
    return problems


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    if isinstance(node, ast.Name):
        return node.id
    return ""


def check_code_rules() -> list[str]:
    """Reglas del estándar que ruff no cubre: print, os.environ disperso, shell=True, except mudos."""
    problems: list[str] = []
    for path in sorted(APP.rglob("*.py")):
        relative = path.relative_to(ROOT).as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=relative)
        is_config = path == CONFIG_MODULE
        for node in ast.walk(tree):
            where = f"{relative}:{getattr(node, 'lineno', 0)}"
            if isinstance(node, ast.Call):
                if _dotted(node.func) == "print":
                    problems.append(f"{where} usa print(); usa logging.")
                if _dotted(node.func) == "os.getenv" and not is_config:
                    problems.append(f"{where} lee os.getenv fuera de core/config.py.")
                for keyword in node.keywords:
                    if keyword.arg == "shell" and getattr(keyword.value, "value", False) is True:
                        problems.append(f"{where} usa shell=True; pasa el comando como lista.")
            if isinstance(node, ast.Attribute) and _dotted(node) == "os.environ" and not is_config:
                problems.append(f"{where} lee os.environ fuera de core/config.py.")
            if isinstance(node, ast.ExceptHandler):
                if node.type is None:
                    problems.append(f"{where} usa `except:` sin tipo.")
                elif _dotted(node.type) in {"Exception", "BaseException"} and all(
                    isinstance(item, ast.Pass) for item in node.body
                ):
                    problems.append(f"{where} es un `except Exception: pass` mudo.")
    return problems


def check_tracked_files() -> list[str]:
    """Nada sensible o generado debe estar versionado (solo si el proyecto es un repositorio git)."""
    if not (ROOT / ".git").exists():
        print("  (no es un repositorio git: paso omitido)")
        return []
    completed = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=False
    )
    if completed.returncode != 0:
        return ["No se pudo ejecutar `git ls-files`."]
    return [
        f"{name} está versionado y no debería."
        for name in completed.stdout.splitlines()
        if any(re.search(pattern, name) for pattern in FORBIDDEN_TRACKED)
    ]


def check_dependency_audit() -> list[str]:
    """Estándar de seguridad: auditoría de dependencias en cada cambio (necesita red)."""
    return run_command(["-m", "pip_audit", "-r", "requirements.txt", "--progress-spinner", "off"])


def check_tests() -> list[str]:
    return run_command(["-m", "pytest", "-q", "--cov=app", "--cov-report=term-missing:skip-covered"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--quick", action="store_true", help="omite pytest (verificación rápida)")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    runner = Runner()
    runner.step("Entorno y herramientas", check_environment)
    if not runner.results[0].ok:
        print("\nCorrige el entorno primero: sin él, los demás pasos darían errores engañosos.")
        return 1
    runner.step("Archivos obligatorios", check_required_files)
    runner.step("Compilación", check_compile)
    runner.step("ruff", check_ruff)
    runner.step("Formato (ruff format)", check_format)
    runner.step("Lista de módulos de mypy", check_mypy_file_list)
    runner.step("mypy", check_mypy)
    runner.step("Variables de entorno (.env.example)", check_env_example)
    runner.step("Reglas de código del estándar", check_code_rules)
    runner.step("Archivos versionados", check_tracked_files)
    if not args.quick:
        runner.step("Auditoría de dependencias (pip-audit)", check_dependency_audit)
        runner.step("pytest + cobertura", check_tests)

    print("\n=== Resumen ===")
    for result in runner.results:
        print(f"  {'OK   ' if result.ok else 'FALLO'}  {result.name:<42} {result.seconds:5.1f}s  {result.detail}")
    failed = [result for result in runner.results if not result.ok]
    if failed:
        print(
            f"\n{len(failed)} paso(s) fallaron. Corrige y vuelve a correr `npm run {'check' if args.quick else 'verify'}`."
        )
        return 1
    print("\nTodo en orden: lo que pasa aquí pasa en la CI.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
