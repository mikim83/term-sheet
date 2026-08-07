#!/usr/bin/env bash
# Empaqueta TermSheet para macOS como un lanzador de shell + wheel, en vez de
# un binario standalone de PyInstaller.
#
# PyInstaller embebe el intérprete de Python entero (~30 .dylib/.so de la
# librería estándar), y Gatekeeper pide aceptar cada uno de esos archivos por
# separado al venir de una descarga — probado en las versiones 0.3.3-0.3.6 y
# es un callejón sin salida sin una cuenta de pago de Apple Developer para
# firmar+notarizar. Como las dependencias de TermSheet (Textual, openpyxl,
# pyperclip) son 100% Python puro, no hace falta compilar nada: basta con
# construir el wheel del propio paquete y dejar que el lanzador
# (scripts/termsheet-launcher-macos.sh) descargue un Python standalone la
# primera vez que se ejecuta. Ver ese script para el porqué de por qué eso sí
# evita a Gatekeeper.
#
# Ejecutar desde la raíz del repo:
#   chmod +x scripts/build_macos.sh && ./scripts/build_macos.sh

set -euo pipefail

PYTHON="${PYTHON:-python3}"

echo "Usando intérprete: $PYTHON ($("$PYTHON" --version 2>&1))"

echo "Creando entorno virtual de build..."
"$PYTHON" -m venv .venv-build

echo "Instalando herramienta de build..."
.venv-build/bin/pip install --upgrade pip build --quiet

echo "Construyendo el wheel de termsheet..."
rm -rf dist
.venv-build/bin/python -m build --wheel --outdir dist/termsheet/wheelhouse .

echo "Copiando el lanzador..."
cp scripts/termsheet-launcher-macos.sh dist/termsheet/termsheet
chmod +x dist/termsheet/termsheet

echo "Listo. Paquete en dist/termsheet/ (lanzador + wheel)."
echo "El primer arranque descarga un Python standalone (necesita red);"
echo "los siguientes son instantáneos y sin red."
