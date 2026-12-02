"""Directorio temporal por petición, con limpieza garantizada.

Si la petición falla, el directorio se borra al salir de la dependencia. Si tiene éxito, se conserva
hasta que el archivo termina de enviarse y se borra en una tarea de fondo.
"""

from collections.abc import Iterator
from pathlib import Path
import shutil
import tempfile

from fastapi import BackgroundTasks


class Workspace:
    def __init__(self) -> None:
        self.path = Path(tempfile.mkdtemp(prefix="manejador-"))
        self._keep = False

    def defer_cleanup(self, background: BackgroundTasks) -> None:
        """Conserva el directorio hasta que se envíe la respuesta y lo borra después."""
        self._keep = True
        background.add_task(self.cleanup)

    def cleanup(self) -> None:
        shutil.rmtree(self.path, ignore_errors=True)

    def release_on_error(self) -> None:
        if not self._keep:
            self.cleanup()


def get_workspace() -> Iterator[Workspace]:
    workspace = Workspace()
    try:
        yield workspace
    finally:
        workspace.release_on_error()
