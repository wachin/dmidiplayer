#!/usr/bin/env bash
# Drumstick utilities launcher. With no arguments, show an interactive menu.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$ROOT/drumstick:$ROOT/dmidiplayer${PYTHONPATH:+:$PYTHONPATH}"

utilities=(drumgrid guiplayer vpiano dumpsmf dumpwrk dumprmi dumpmid playsmf metronome sysinfo)

usage() {
    cat <<'EOF'
Uso: ./drumstick_py.sh [utilidad] [opciones...]

Sin argumentos abre la ventana gráfica de utilidades.  Con el nombre de una
utilidad la lanza directamente.

Utilidades Drumstick portadas:
  drumgrid    editor/reproductor de patrones de batería
  guiplayer   reproductor gráfico de SMF/KAR/RMI/WRK
  vpiano      piano virtual MIDI
  dumpsmf     volcado de archivos SMF
  dumpwrk     volcado de archivos WRK
  dumprmi     volcado/extracción de archivos RIFF MIDI
  dumpmid     monitor de eventos MIDI entrantes
  playsmf     reproductor SMF de línea de comandos
  metronome   metrónomo MIDI
  sysinfo     información de drivers/ALSA

Ejemplos:
  ./drumstick_py.sh vpiano
  ./drumstick_py.sh guiplayer archivo.mid
  ./drumstick_py.sh dumpsmf archivo.mid
  ./drumstick_py.sh --list
EOF
}

if [[ $# -gt 0 ]]; then
    case "$1" in
        -h|--help)
            usage
            exit 0
            ;;
        -l|--list)
            printf '%s\n' "${utilities[@]}"
            exit 0
            ;;
    esac
    name="$1"
    shift
    case "$name" in
        drumgrid|guiplayer|vpiano|dumpsmf|dumpwrk|dumprmi|dumpmid|playsmf|metronome|sysinfo)
            exec "${PYTHON_BIN:-python3}" -m "drumstick_py.utils.$name" "$@"
            ;;
        *)
            echo "Utilidad desconocida: $name" >&2
            echo "Utilidades disponibles: ${utilities[*]}" >&2
            exit 2
            ;;
    esac
fi

if [[ -n "${DISPLAY:-}" || -n "${WAYLAND_DISPLAY:-}" ]]; then
    exec "${PYTHON_BIN:-python3}" -m drumstick_py.utils.launcher
fi

if [[ ! -t 0 ]]; then
    usage
    exit 0
fi

echo "Utilidades Drumstick:"
PS3="Elige una utilidad (número, o 0 para salir): "
select name in "${utilities[@]}"; do
    if [[ -z "${name:-}" ]]; then
        [[ "$REPLY" == "0" ]] && exit 0
        echo "Opción no válida."
        continue
    fi
    exec "${PYTHON_BIN:-python3}" -m "drumstick_py.utils.$name"
done
