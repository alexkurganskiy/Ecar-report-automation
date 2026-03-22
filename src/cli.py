#!/usr/bin/env python3
from __future__ import annotations

import argparse
import getpass
import importlib
import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

MIN_PYTHON = (3, 8)
DEFAULT_MODEL = "gpt-4o-mini"
MODEL_CHOICES: List[Tuple[str, str]] = [
    ("gpt-4o-mini", "быстро и экономно"),
    ("gpt-4.1-mini", "баланс скорости и качества"),
    ("gpt-4.1", "максимальное качество, дороже"),
]


def configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            continue


def project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def env_file_path(root: Path) -> Path:
    return root / ".env"


def print_header() -> None:
    print("=== e.car Report Automation CLI ===")
    print()


def fail(message: str) -> None:
    raise RuntimeError(message)


def normalize_env_value(raw: str) -> str:
    value = raw.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def load_env(path: Path) -> Dict[str, str]:
    data: Dict[str, str] = {}
    if not path.exists():
        return data

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].strip()
        if "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if not key:
            continue
        data[key] = normalize_env_value(value)
    return data


def upsert_env(path: Path, key: str, value: str) -> None:
    lines: List[str] = []
    if path.exists():
        lines = path.read_text(encoding="utf-8").splitlines()

    key_re = re.compile(rf"^\s*(?:export\s+)?{re.escape(key)}\s*=")
    new_line = f"{key}={value}"
    replaced = False
    out_lines: List[str] = []

    for line in lines:
        if key_re.match(line):
            out_lines.append(new_line)
            replaced = True
        else:
            out_lines.append(line)

    if not replaced:
        if out_lines and out_lines[-1].strip():
            out_lines.append("")
        out_lines.append(new_line)

    path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")


def current_os_name() -> str:
    return platform.system() or "Unknown"


def os_hint(tool: str, os_name: str) -> str:
    hints = {
        "Windows": {
            "python": "winget install Python.Python.3.12",
            "node": "winget install OpenJS.NodeJS.LTS",
            "npm": "winget install OpenJS.NodeJS.LTS",
        },
        "Darwin": {
            "python": "brew install python",
            "node": "brew install node",
            "npm": "brew install node",
        },
        "Linux": {
            "python": "Ubuntu/Debian: sudo apt install python3 python3-pip",
            "node": "Ubuntu/Debian: sudo apt install nodejs npm",
            "npm": "Ubuntu/Debian: sudo apt install nodejs npm",
        },
    }
    return hints.get(os_name, {}).get(tool, "Установите вручную и повторите запуск.")


def find_executable(*candidates: str) -> Optional[str]:
    for candidate in candidates:
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    return None


def node_executable() -> Optional[str]:
    if os.name == "nt":
        return find_executable("node.exe", "node")
    return find_executable("node")


def npm_executable() -> Optional[str]:
    if os.name == "nt":
        # On Windows, subprocess may fail on bare "npm" even when npm.cmd is available.
        return find_executable("npm.cmd", "npm.exe", "npm.bat", "npm")
    return find_executable("npm")


def check_python_runtime(os_name: str) -> None:
    if sys.version_info < MIN_PYTHON:
        fail(
            f"Нужен Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+.\n"
            f"Подсказка ({os_name}): {os_hint('python', os_name)}"
        )
    print(f"Python: {sys.version.split()[0]}")


def check_node_runtime(os_name: str) -> None:
    missing = []
    if node_executable() is None:
        missing.append("node")
    if npm_executable() is None:
        missing.append("npm")
    if not missing:
        print("Node.js/npm: OK")
        return

    lines = ["Не найдены обязательные инструменты для генерации .pptx:"]
    for tool in missing:
        lines.append(f"- {tool}: {os_hint(tool, os_name)}")
    fail("\n".join(lines))


def read_requirements(requirements_path: Path) -> List[str]:
    if not requirements_path.exists():
        return []
    reqs: List[str] = []
    for line in requirements_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        reqs.append(s)
    return reqs


def requirement_to_package(requirement: str) -> str:
    requirement = requirement.split(";", 1)[0].strip()
    requirement = re.split(r"\[", requirement, maxsplit=1)[0]
    package = re.split(r"[<>=!~]", requirement, maxsplit=1)[0].strip()
    return package


def package_to_import_name(package: str) -> str:
    mapping = {
        "python-dotenv": "dotenv",
        "pillow": "PIL",
    }
    return mapping.get(package.lower(), package.replace("-", "_"))


def missing_python_packages(requirements: List[str]) -> List[str]:
    missing: List[str] = []
    for req in requirements:
        package = requirement_to_package(req)
        if not package:
            continue
        module_name = package_to_import_name(package)
        if importlib.util.find_spec(module_name) is None:
            missing.append(req)
    return missing


def has_pip() -> bool:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "--version"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def ensure_pip_available() -> None:
    if has_pip():
        return

    print("pip не найден в текущем Python, пробую восстановить через ensurepip ...")
    ensurepip_ok = True
    try:
        subprocess.run(
            [sys.executable, "-m", "ensurepip", "--upgrade"],
            check=True,
        )
    except subprocess.CalledProcessError:
        ensurepip_ok = False

    if has_pip():
        return

    # Debian/Ubuntu variants may disable ensurepip in venv.
    host_python = shutil.which("python3") or shutil.which("python")
    can_use_host = (
        host_python is not None
        and Path(host_python).resolve() != Path(sys.executable).resolve()
    )
    if can_use_host:
        host_has_pip = subprocess.run(
            [host_python, "-m", "pip", "--version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode == 0
        if host_has_pip:
            print("ensurepip недоступен, пробую восстановить pip через системный python -m pip ...")
            try:
                subprocess.run(
                    [host_python, "-m", "pip", "--python", sys.executable, "install", "--upgrade", "pip"],
                    check=True,
                )
            except subprocess.CalledProcessError:
                pass

    if not has_pip():
        if not ensurepip_ok:
            fail(
                "Не удалось восстановить pip (ensurepip недоступен). "
                "Установите python3-venv/python3-pip и повторите запуск."
            )
        fail("pip по-прежнему недоступен после попытки восстановления.")


def ensure_python_dependencies(root: Path, auto_install: bool) -> None:
    req_path = root / "requirements.txt"
    reqs = read_requirements(req_path)
    if not reqs:
        print("requirements.txt пустой или отсутствует, пропускаю Python-проверку.")
        return

    missing = missing_python_packages(reqs)
    if not missing:
        print("Python-пакеты: OK")
        return

    print("Отсутствуют Python-пакеты:")
    for item in missing:
        print(f"- {item}")

    if not auto_install:
        fail("Автоустановка отключена. Установите зависимости и запустите снова.")

    print("Устанавливаю зависимости из requirements.txt ...")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(req_path)],
        cwd=root,
        check=True,
    )

    missing_after = missing_python_packages(reqs)
    if missing_after:
        fail(f"Не удалось установить зависимости: {', '.join(missing_after)}")
    print("Python-пакеты установлены.")


def ensure_node_dependencies(root: Path, auto_install: bool) -> None:
    if is_node_package_available(root, "pptxgenjs"):
        print("Node-пакеты: OK")
        return

    if not auto_install:
        fail("Библиотека pptxgenjs не установлена или повреждена, а автоустановка отключена.")

    print("Устанавливаю Node-зависимости для .pptx ...")
    npm_bin = npm_executable()
    if npm_bin is None:
        fail("npm не найден в PATH. Установите Node.js/npm и повторите запуск.")

    if has_declared_node_dependency(root, "pptxgenjs"):
        cmd = [npm_bin, "install"]
    else:
        cmd = [npm_bin, "install", "--no-save", "pptxgenjs"]
    subprocess.run(cmd, cwd=root, check=True)

    if not is_node_package_available(root, "pptxgenjs"):
        fail("После установки библиотека pptxgenjs по-прежнему недоступна.")
    print("Node-пакеты установлены.")


def has_declared_node_dependency(root: Path, package_name: str) -> bool:
    package_json = root / "package.json"
    if not package_json.exists():
        return False

    try:
        data = json.loads(package_json.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False

    for section in ("dependencies", "devDependencies", "optionalDependencies"):
        deps = data.get(section)
        if isinstance(deps, dict) and package_name in deps:
            return True
    return False


def is_node_package_available(root: Path, package_name: str) -> bool:
    node_bin = node_executable()
    if node_bin is None:
        return False

    result = subprocess.run(
        [node_bin, "-e", f"require('{package_name}')"],
        cwd=root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def ask_yes_no(prompt: str, default_yes: bool = True) -> bool:
    suffix = "[Y/n]" if default_yes else "[y/N]"
    raw = input(f"{prompt} {suffix}: ").strip().lower()
    if not raw:
        return default_yes
    return raw in {"y", "yes", "д", "да"}


def choose_model(default_model: str) -> str:
    print()
    print("Выберите модель OpenAI для аналитики:")
    for idx, (name, desc) in enumerate(MODEL_CHOICES, start=1):
        mark = " (по умолчанию)" if name == default_model else ""
        print(f"{idx}. {name} — {desc}{mark}")
    custom_idx = len(MODEL_CHOICES) + 1
    print(f"{custom_idx}. Ввести свою модель")

    while True:
        raw = input(f"Введите номер [1-{custom_idx}] (Enter = {default_model}): ").strip()
        if not raw:
            return default_model
        if not raw.isdigit():
            print("Нужен номер пункта.")
            continue
        choice = int(raw)
        if 1 <= choice <= len(MODEL_CHOICES):
            return MODEL_CHOICES[choice - 1][0]
        if choice == custom_idx:
            custom = input("Введите имя модели: ").strip()
            if custom:
                return custom
            print("Название модели не может быть пустым.")
            continue
        print("Некорректный номер.")


def discover_input_candidates(root: Path) -> List[Path]:
    input_dir = root / "input"
    if not input_dir.exists():
        return []

    patterns = ("*.xlsx", "*.xlsm", "*.xls")
    files: List[Path] = []
    for pattern in patterns:
        files.extend(input_dir.glob(pattern))
    return sorted({p.resolve() for p in files})


def choose_input_file(root: Path, provided: Optional[str], interactive: bool) -> Path:
    if provided:
        p = Path(provided).expanduser().resolve()
        if not p.is_file():
            fail(f"Входной файл не найден: {p}")
        return p

    candidates = discover_input_candidates(root)
    if not interactive:
        if candidates:
            return candidates[0]
        fail("Не указан входной файл. Передайте --input <file.xlsx>.")

    print()
    print("Выберите входной файл отчета (.xlsx):")
    if candidates:
        for idx, path in enumerate(candidates, start=1):
            print(f"{idx}. {path}")
        manual_idx = len(candidates) + 1
    else:
        print("Файлы в папке input/ не найдены.")
        manual_idx = 1
    print(f"{manual_idx}. Ввести путь вручную")

    while True:
        default_choice = "1"
        raw = input(f"Введите номер [1-{manual_idx}] (Enter = {default_choice}): ").strip()
        if not raw:
            raw = default_choice
        if not raw.isdigit():
            print("Нужен номер пункта.")
            continue
        idx = int(raw)
        if 1 <= idx <= len(candidates):
            return candidates[idx - 1]
        if idx == manual_idx:
            manual = input("Введите путь к файлу: ").strip()
            if not manual:
                print("Путь не может быть пустым.")
                continue
            p = Path(manual).expanduser().resolve()
            if p.is_file():
                return p
            print(f"Файл не найден: {p}")
            continue
        print("Некорректный номер.")


def resolve_api_key(
    api_key_arg: Optional[str],
    env_values: Dict[str, str],
    env_path: Path,
    interactive: bool,
    save_env: bool,
) -> str:
    api_key = (api_key_arg or os.getenv("OPENAI_API_KEY") or env_values.get("OPENAI_API_KEY") or "").strip()
    if api_key:
        return api_key

    if not interactive:
        fail("OPENAI_API_KEY не найден. Задайте его через .env или переменную окружения.")

    print()
    print("OPENAI_API_KEY не найден в окружении и .env.")
    print("Можно вставить ключ сейчас или настроить вручную позже.")
    entered = getpass.getpass("Введите OPENAI_API_KEY (пусто = пропустить): ").strip()
    if not entered:
        fail(
            "Ключ не введен. Добавьте его в .env строкой OPENAI_API_KEY=... "
            "или экспортируйте переменную окружения."
        )

    if save_env and ask_yes_no("Сохранить OPENAI_API_KEY в .env?", default_yes=True):
        upsert_env(env_path, "OPENAI_API_KEY", entered)
        print(".env обновлен.")

    return entered


def resolve_model(
    model_arg: Optional[str],
    env_values: Dict[str, str],
    env_path: Path,
    interactive: bool,
    save_env: bool,
) -> str:
    fallback = (os.getenv("OPENAI_MODEL") or env_values.get("OPENAI_MODEL") or DEFAULT_MODEL).strip()
    if model_arg:
        model = model_arg.strip()
    elif interactive:
        model = choose_model(fallback or DEFAULT_MODEL)
    else:
        model = fallback or DEFAULT_MODEL

    if save_env and interactive:
        if ask_yes_no(f"Сохранить модель `{model}` в .env?", default_yes=True):
            upsert_env(env_path, "OPENAI_MODEL", model)
            print(".env обновлен.")
    return model


def run_pipeline(root: Path, input_file: Path, model: str, api_key: str) -> None:
    src_dir = root / "src"
    if str(src_dir) not in sys.path:
        sys.path.insert(0, str(src_dir))

    parse_report = importlib.import_module("parse_report_to_json").parse_report
    analyze = importlib.import_module("analyze_with_openai").analyze
    build_xlsx = importlib.import_module("build_xlsx_from_json").build_xlsx

    output_dir = root / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    tasks_json = output_dir / "tasks.json"
    dealers_json = output_dir / "dealers.json"
    report_xlsx = output_dir / "отчет_аналитика.xlsx"

    os.environ["OPENAI_API_KEY"] = api_key
    os.environ["OPENAI_MODEL"] = model

    print()
    print(f"1/4 Парсинг входного отчета: {input_file}")
    parse_report(str(input_file), str(tasks_json))

    print()
    print(f"2/4 Аналитика через OpenAI (model={model})")
    analyze(str(tasks_json), str(dealers_json))

    print()
    print("3/4 Сборка Excel отчета")
    build_xlsx(str(dealers_json), str(report_xlsx))

    print()
    print("4/4 Генерация презентации")
    node_bin = node_executable()
    if node_bin is None:
        fail("node не найден в PATH. Установите Node.js и повторите запуск.")
    subprocess.run([node_bin, "src/generate_pptx.js"], cwd=root, check=True)

    print()
    print("=== Готово ===")
    print("Результаты:")
    print(f"- {report_xlsx}")
    print(f"- {output_dir / 'отчет_презентация.pptx'}")
    print(f"- {tasks_json}")
    print(f"- {dealers_json}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Интерактивный запуск e.car пайплайна: проверка окружения, выбор модели, "
            "выбор входного файла и генерация отчетов."
        )
    )
    parser.add_argument("input_file", nargs="?", help="Путь к входному xlsx (опционально).")
    parser.add_argument("--input", dest="input_opt", help="Путь к входному xlsx.")
    parser.add_argument("--model", help="Модель OpenAI (например, gpt-4o-mini).")
    parser.add_argument("--api-key", help="OPENAI_API_KEY (перекрывает .env).")
    parser.add_argument(
        "--no-install",
        action="store_true",
        help="Не устанавливать зависимости автоматически, только проверить.",
    )
    parser.add_argument(
        "--no-save-env",
        action="store_true",
        help="Не предлагать запись ключа/модели в .env.",
    )
    parser.add_argument(
        "--non-interactive",
        action="store_true",
        help="Отключить диалоги. Все параметры должны быть переданы через флаги/.env.",
    )
    return parser.parse_args()


def main() -> int:
    configure_stdio()
    args = parse_args()
    root = project_root()
    os.chdir(root)

    interactive = (not args.non_interactive) and sys.stdin.isatty()
    input_arg = args.input_opt or args.input_file
    save_env = not args.no_save_env
    auto_install = not args.no_install

    print_header()

    os_name = current_os_name()
    print(f"ОС: {os_name}")
    check_python_runtime(os_name)
    check_node_runtime(os_name)
    ensure_pip_available()
    ensure_python_dependencies(root, auto_install=auto_install)
    ensure_node_dependencies(root, auto_install=auto_install)

    env_path = env_file_path(root)
    env_values = load_env(env_path)

    api_key = resolve_api_key(
        api_key_arg=args.api_key,
        env_values=env_values,
        env_path=env_path,
        interactive=interactive,
        save_env=save_env,
    )
    model = resolve_model(
        model_arg=args.model,
        env_values=env_values,
        env_path=env_path,
        interactive=interactive,
        save_env=save_env,
    )
    input_file = choose_input_file(root, input_arg, interactive=interactive)

    run_pipeline(root, input_file=input_file, model=model, api_key=api_key)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as err:
        print(f"Ошибка: {err}")
        raise SystemExit(1)
