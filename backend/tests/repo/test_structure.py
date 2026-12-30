"""Vigila el orden del servidor: recorre `src/` sin importarlo, para que la forma no dependa de la memoria.

- El núcleo (`core`) y lo común (`common`) no conocen los módulos ni los conectores.
- Un módulo usa a otro solo por su puerta, y nunca a un conector: le habla a un contrato.
- Un conector solo conoce el núcleo y los contratos, y no a los demás.
- Cada herramienta externa vive solo en su conector.
- Un controlador no toca la base ni las tablas, y un servicio no conoce a su controlador.
- En la raíz de un módulo está solo lo que se lee primero.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MODULE_ROOT = {"__init__.py", "module.py", "controller.py", "service.py", "contracts.py"}
MODULE_FOLDERS = {"entities", "rules", "services", "dto"}
TOOLS = {"boto3": "aws", "psycopg": "postgres", "pymysql": "mariadb"}


@dataclass(frozen=True)
class Import:
    """Un `import` de un archivo."""

    file: str
    module: str
    names: tuple[str, ...]

    @property
    def area(self) -> str:
        """La carpeta que manda en el archivo: `core`, `connectors/postgres`, `modules/impact`…"""
        parts = self.file.split("/")
        return "/".join(parts[1:3]) if parts[1] in ("modules", "connectors") and len(parts) > 3 else parts[1]


def imports_of(root: Path) -> list[Import]:
    found = []
    for path in sorted((root / "src").rglob("*.py")):
        file = path.relative_to(root).as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and not node.level:
                found.append(Import(file, node.module or "", tuple(a.name for a in node.names)))
            elif isinstance(node, ast.Import):
                found += [Import(file, a.name, ()) for a in node.names]
    return found


def problems(root: Path) -> list[str]:
    found = []
    for i in imports_of(root):
        target = i.module.split(".")
        inside = i.file.split("/")
        say = f"{i.file} importa {i.module}"
        if i.area in ("core", "common") and i.module.startswith(("src.modules", "src.connectors")):
            found.append(f"{say}: el núcleo no conoce los módulos ni los conectores")
        if i.area.startswith("modules/") and i.module.startswith("src.connectors"):
            found.append(f"{say}: un módulo le habla a un contrato, no a un conector")
        if i.area.startswith("modules/") and i.module.startswith("src.modules.") and target[2] != inside[2] and len(target) > 3:
            found.append(f"{say}: a otro módulo se entra por su puerta")
        if inside[1] == "connectors" and i.module.startswith("src.modules.") and target[3:] != ["contracts"]:
            found.append(f"{say}: un conector solo conoce los contratos")
        if i.area.startswith("connectors/") and i.module.startswith("src.connectors") and target[2:3] != inside[2:3]:
            found.append(f"{say}: un conector no conoce a los demás")
        if (tool := TOOLS.get(target[0])) and i.area != f"connectors/{tool}":
            found.append(f"{say}: esa herramienta vive en connectors/{tool}")
        if inside[-1] == "controller.py" and (target[-1] == "entities" or "Session" in i.names or target[0] == "sqlalchemy"):
            found.append(f"{say}: un controlador no toca las tablas")
        if (inside[-1] == "service.py" or "services" in inside) and target[-1] == "controller":
            found.append(f"{say}: el orden es controlador, servicio")
        if i.module.startswith("src.") and any(n.startswith("_") and not n.startswith("__") for n in i.names):
            found.append(f"{say}: un nombre con guion bajo es privado de su archivo")
    for path in (root / "src" / "modules").glob("*/*"):
        if path.name != "__pycache__" and path.name not in (MODULE_FOLDERS if path.is_dir() else MODULE_ROOT):
            found.append(f"{path.relative_to(root).as_posix()}: no va en la raíz de un módulo")
    return found


def test_the_server_keeps_its_order() -> None:
    assert problems(ROOT) == []


@pytest.mark.parametrize(
    ("file", "code", "reason"),
    [
        ("core/x.py", "from src.modules.a import b", "el núcleo no conoce"),
        ("modules/a/service.py", "from src.connectors.aws import x", "le habla a un contrato"),
        ("modules/a/service.py", "from src.modules.b.entities import B", "por su puerta"),
        ("modules/a/service.py", "import boto3", "connectors/aws"),
        ("modules/a/service.py", "from src.modules.a.controller import C", "el orden es"),
        ("modules/a/controller.py", "from src.modules.a.entities import A", "no toca las tablas"),
        ("modules/a/loose.py", "", "raíz de un módulo"),
        ("connectors/postgres/__init__.py", "from src.connectors.aws import x", "no conoce a los demás"),
        ("connectors/poll.py", "from src.modules.a.service import S", "solo conoce los contratos"),
        ("common/x.py", "from src.core.y import _private", "privado"),
    ],
)
def test_the_guard_notices(tmp_path: Path, file: str, code: str, reason: str) -> None:
    path = tmp_path / "src" / file
    path.parent.mkdir(parents=True)
    (tmp_path / "src" / "modules").mkdir(exist_ok=True)
    path.write_text(code, encoding="utf-8")
    assert any(reason in problem for problem in problems(tmp_path))
