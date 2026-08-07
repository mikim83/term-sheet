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

  # Solo aquí, en el venv recién creado, hace falta instalar CON
  # dependencias (textual/openpyxl/pyperclip) — el paso de más abajo, que
  # se repite en cada arranque, usa --no-deps a propósito y asume que ya
  # están instaladas.
  step 4 4 "Instalando TermSheet y sus dependencias..."
  "$VENV_DIR/bin/pip" install --quiet "$SCRIPT_DIR"/wheelhouse/termsheet-*.whl

  echo
fi

# Instala/actualiza TermSheet en CADA arranque, no solo en el primero: es un
# wheel local (sin red, prácticamente instantáneo), pero es necesario para
# que un release nuevo se refleje de verdad. Si esto viviera dentro del `if`
# de arriba (junto a la descarga de Python), un usuario que ya tuviera el
# entorno creado por una versión anterior se quedaría pegado para siempre a
# la versión de TermSheet que hubiera en ese primer arranque, aunque
# descargase y ejecutase un release más nuevo — el entorno "ya existía" y
# todo el bloque se saltaba entero. Pasó de verdad entre 0.3.7 y 0.3.10:
# Ctrl+I (añadido en 0.3.10) no aparecía porque seguía arrancando el
# TermSheet instalado en el primer arranque, semanas atrás.
#
# --force-reinstall es imprescindible, no cosmético: pyproject.toml fija
# `version = "0.1.0"` a mano y no sigue los tags de git, así que TODOS los
# releases empaquetan un wheel con el mismo número de versión aunque el
# contenido cambie. Sin --force-reinstall, pip ve "ya instalada esa
# versión" y no toca los archivos — el mismo bug de arriba pero disfrazado,
# incluso reinstalando en cada arranque. --no-deps evita re-resolver
# textual/openpyxl/pyperclip (no cambian entre releases de TermSheet),
# manteniendo esto rápido.
"$VENV_DIR/bin/pip" install --quiet --force-reinstall --no-deps "$SCRIPT_DIR"/wheelhouse/termsheet-*.whl

exec "$VENV_DIR/bin/termsheet" "$@"
