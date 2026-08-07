#!/usr/bin/env bash
# Lanzador de TermSheet para macOS.
#
# Es un script de shell a propósito, no un binario compilado: Gatekeeper
# solo evalúa (y bloquea) ejecutables Mach-O descargados con el atributo de
# cuarentena, no scripts de texto ejecutados vía bash. Al no empaquetar aquí
# el intérprete de Python de PyInstaller (que traía ~30 .dylib/.so de la
# librería estándar y disparaba un aviso de Gatekeeper por cada uno), este
# script no tiene ningún binario que Gatekeeper pueda objetar.
#
# En el primer arranque descarga un Python standalone (python-build-standalone,
# el mismo proyecto que usa `uv`) con curl -- y como es la propia app quien lo
# descarga (no Safari/Finder), el resultado NO lleva el atributo de cuarentena,
# así que carga sin ningún aviso de seguridad. Arranques siguientes reutilizan
# ese entorno y no tocan la red.

set -euo pipefail

APP_DIR="$HOME/Library/Application Support/TermSheet"
VENV_DIR="$APP_DIR/venv"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Pin de reserva por si la consulta a la API de GitHub falla (sin red durante
# el primer arranque, rate limit del IP compartido, etc.). Cualquier build
# 3.12.x sirve: las dependencias de TermSheet son 100% Python puro.
FALLBACK_TAG="20260805"
FALLBACK_PY="3.12.13"

case "$(uname -m)" in
  arm64)  TARGET="aarch64-apple-darwin" ;;
  x86_64) TARGET="x86_64-apple-darwin" ;;
  *)
    echo "Arquitectura de Mac no soportada: $(uname -m)" >&2
    exit 1
    ;;
esac

step() {
  # step <paso> <total> <mensaje>
  echo "[$1/$2] $3"
}

if [ ! -x "$VENV_DIR/bin/python3" ]; then
  echo "Primer arranque de TermSheet: preparando el entorno (solo se hace una vez)."
  echo

  step 1 4 "Buscando la última versión de Python..."
  LATEST_JSON="$(curl -fsSL --max-time 10 \
    "https://raw.githubusercontent.com/astral-sh/python-build-standalone/latest-release/latest-release.json" \
    2>/dev/null || true)"
  TAG="$(printf '%s' "$LATEST_JSON" | sed -n 's/.*"tag": *"\([^"]*\)".*/\1/p')"
  PREFIX="$(printf '%s' "$LATEST_JSON" | sed -n 's/.*"asset_url_prefix": *"\([^"]*\)".*/\1/p')"
  if [ -z "$TAG" ] || [ -z "$PREFIX" ]; then
    TAG="$FALLBACK_TAG"
    PREFIX="https://github.com/astral-sh/python-build-standalone/releases/download/${TAG}"
  fi

  ASSET="$(curl -fsSL --max-time 10 \
    "https://api.github.com/repos/astral-sh/python-build-standalone/releases/tags/${TAG}" 2>/dev/null \
    | sed -n "s/.*\"name\": *\"\(cpython-3\.12\.[0-9]*+${TAG}-${TARGET}-install_only_stripped\.tar\.gz\)\".*/\1/p" \
    | head -1 || true)"
  if [ -z "$ASSET" ]; then
    TAG="$FALLBACK_TAG"
    PREFIX="https://github.com/astral-sh/python-build-standalone/releases/download/${FALLBACK_TAG}"
    ASSET="cpython-${FALLBACK_PY}+${FALLBACK_TAG}-${TARGET}-install_only_stripped.tar.gz"
  fi

  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT

  step 2 4 "Descargando Python (${ASSET})..."
  curl -# -fL --max-time 300 "${PREFIX}/${ASSET}" -o "$TMP/python.tar.gz"

  step 3 4 "Instalando el entorno..."
  tar -xzf "$TMP/python.tar.gz" -C "$TMP"
  mkdir -p "$APP_DIR"
  "$TMP/python/bin/python3" -m venv "$VENV_DIR"
  "$VENV_DIR/bin/pip" install --upgrade pip --quiet

  step 4 4 "Instalando TermSheet..."
  "$VENV_DIR/bin/pip" install "$SCRIPT_DIR"/wheelhouse/termsheet-*.whl

  echo
  echo "Listo. Iniciando TermSheet..."
  echo
fi

exec "$VENV_DIR/bin/termsheet" "$@"
