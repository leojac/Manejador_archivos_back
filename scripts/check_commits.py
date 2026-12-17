"""Valida Conventional Commits con las mismas reglas en el hook local y en CI.

Uso:
    python scripts/check_commits.py --file .git/COMMIT_EDITMSG   # hook commit-msg
    python scripts/check_commits.py <base>..<head>               # CI, solo los commits del PR
"""

import io
import re
import subprocess
import sys
from pathlib import Path

TYPES = "build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test"
PATTERN = re.compile(rf"^({TYPES})(\([^()\s]+\))?!?: \S.*$")
# Los genera Git; commitlint tampoco los revisa.
IGNORED = ("Merge ", 'Revert "', "fixup! ", "squash! ")
MAX_LENGTH = 100


def problem(subject: str) -> str | None:
    if subject.startswith(IGNORED):
        return None
    if not PATTERN.match(subject):
        return "usa `tipo(alcance): descripción`, por ejemplo `fix(auth): corrige la expiración`"
    if len(subject) > MAX_LENGTH:
        return f"pasa de {MAX_LENGTH} caracteres"
    return None


def read_subjects(args: list[str]) -> list[str]:
    if args[0] == "--file":
        lines = Path(args[1]).read_text(encoding="utf-8").splitlines()
        return [next((line for line in lines if line.strip() and not line.startswith("#")), "")]
    command = ["git", "log", "--no-merges", "--format=%s", args[0], "--"]
    return subprocess.run(command, check=True, capture_output=True, encoding="utf-8").stdout.splitlines()


def main() -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # en Windows la consola no siempre es UTF-8
    args = sys.argv[1:]
    if not args or (args[0] == "--file" and len(args) < 2):
        print(__doc__)
        return 2
    failures = [(subject, reason) for subject in read_subjects(args) if (reason := problem(subject))]
    for subject, reason in failures:
        print(f"Commit no válido: {subject!r}: {reason}. Tipos: {TYPES.replace('|', ', ')}.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
