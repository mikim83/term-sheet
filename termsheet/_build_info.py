"""Metadata de versión/build para Ctrl+I (ver ui/dialogs.py::InfoDialog).

En un release real, `scripts/generate_build_info.py` SOBREESCRIBE este
archivo justo antes de compilar cada plataforma (ver el paso "Generar info
de versión/build" en .github/workflows/release.yml), con el tag real, el
commit y los últimos mensajes de commit de ese build concreto. En un
checkout de desarrollo normal (`python -m termsheet.app`) se queda con estos
valores por defecto — no hace falta generarlo a mano para desarrollar.
"""

VERSION = "dev"
COMMIT = "unknown"
BUILD_DATE = "unknown"
RECENT_CHANGES: list[str] = []
