#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT_DIR"

if command -v python3 >/dev/null 2>&1; then
    SYSTEM_PYTHON="python3"
elif command -v python >/dev/null 2>&1; then
    SYSTEM_PYTHON="python"
else
    echo "Error: Python 3 is required."
    echo "Install Python and run again."
    exit 1
fi

VENV_DIR="$ROOT_DIR/.venv"
VENV_PYTHON="$VENV_DIR/bin/python3"

if [ ! -x "$VENV_PYTHON" ]; then
    VENV_PYTHON="$VENV_DIR/bin/python"
fi

if [ ! -x "$VENV_PYTHON" ]; then
    echo "Создаю виртуальное окружение в .venv ..."
    if ! "$SYSTEM_PYTHON" -m venv "$VENV_DIR"; then
        echo "Error: не удалось создать .venv."
        echo "Для Ubuntu/Debian установи: sudo apt install python3-venv"
        exit 1
    fi
fi

if [ -x "$VENV_DIR/bin/python3" ]; then
    VENV_PYTHON="$VENV_DIR/bin/python3"
else
    VENV_PYTHON="$VENV_DIR/bin/python"
fi

if ! "$VENV_PYTHON" -m pip --version >/dev/null 2>&1; then
    echo "В .venv отсутствует pip, восстанавливаю через ensurepip ..."
    if ! "$VENV_PYTHON" -m ensurepip --upgrade; then
        if "$SYSTEM_PYTHON" -m pip --version >/dev/null 2>&1; then
            echo "ensurepip недоступен, пробую восстановить через системный pip ..."
            if ! "$SYSTEM_PYTHON" -m pip --python "$VENV_PYTHON" install --upgrade pip; then
                echo "Error: не удалось установить pip в .venv через системный pip."
                echo "Для Ubuntu/Debian установи: sudo apt install python3-venv python3-pip"
                exit 1
            fi
        else
            echo "Error: не удалось восстановить pip в .venv."
            echo "Для Ubuntu/Debian установи: sudo apt install python3-venv python3-pip"
            exit 1
        fi
    fi
fi

if ! "$VENV_PYTHON" -m pip --version >/dev/null 2>&1; then
    echo "Error: pip в .venv по-прежнему недоступен."
    exit 1
fi

exec "$VENV_PYTHON" src/cli.py "$@"
