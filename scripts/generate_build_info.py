#!/usr/bin/env python3
"""Genera termsheet/_build_info.py con la versión/commit/fecha/últimos
cambios del build actual, a partir de variables de entorno de GitHub
Actions y `git log`. Se ejecuta en CI justo antes de compilar cada
plataforma (ver .github/workflows/release.yml) — en un checkout de
desarrollo normal no hace falta ejecutarlo, termsheet/_build_info.py ya
trae valores por defecto razonables ("dev").

Requiere que el checkout tenga suficiente historia para `git log -5`
(fetch-depth: 0 en el paso actions/checkout del workflow) — con un
checkout superficial (fetch-depth: 1, el valor por defecto) esto
simplemente devolvería 1 commit en vez de 5, sin fallar.
"""

from __future__ import annotations

import datetime
import os
import subprocess

OUTPUT = "termsheet/_build_info.py"


def main() -> None:
    version = os.environ.get("GITHUB_REF_NAME", "dev")
    commit = os.environ.get("GITHUB_SHA", "unknown")[:10]
    build_date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    try:
        result = subprocess.run(
            ["git", "log", "-5", "--pretty=%s"],
            capture_output=True,
            text=True,
            check=True,
        )
        recent_changes = [line for line in result.stdout.strip().splitlines() if line]
    except (subprocess.CalledProcessError, FileNotFoundError):
        recent_changes = []

    content = (
        '"""Generado automáticamente por scripts/generate_build_info.py en CI — no editar a mano."""\n\n'
        f"VERSION = {version!r}\n"
        f"COMMIT = {commit!r}\n"
        f"BUILD_DATE = {build_date!r}\n"
        f"RECENT_CHANGES = {recent_changes!r}\n"
    )

    with open(OUTPUT, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"Generado {OUTPUT}: {version} @ {commit} ({len(recent_changes)} cambios recientes)")


if __name__ == "__main__":
    main()
