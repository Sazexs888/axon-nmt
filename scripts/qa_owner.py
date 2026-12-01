#!/usr/bin/env python3
"""Run the five owner-side Firefox QA scenarios with one retry each."""
from __future__ import annotations
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ('smoke', 'pilot', 'placement', 'history', 'routes', 'math', 'offline')
SNAP_DRIVER = Path('/snap/firefox/current/usr/lib/firefox/geckodriver')
SNAP_FIREFOX = Path('/snap/firefox/current/usr/lib/firefox/firefox')


def available(name: str, snap_path: Path) -> bool:
    return bool(shutil.which(name) or snap_path.is_file())


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return int(sock.getsockname()[1])


def print_install_guide() -> None:
    print('Потрібні Firefox і geckodriver. Встановіть їх стандартним менеджером вашого Linux:')
    print('Ubuntu/Debian: sudo apt update && sudo apt install firefox; geckodriver — з офіційних релізів Mozilla нижче.')
    print('Fedora: sudo dnf install firefox; спробуйте sudo dnf search geckodriver, а якщо пакета немає — офіційний реліз Mozilla.')
    print('Arch Linux: sudo pacman -Syu firefox geckodriver.')
    print('Для ручного встановлення завантажте відповідний Linux binary лише зі сторінки Mozilla:')
    print('https://github.com/mozilla/geckodriver/releases')
    print('Переконайтеся, що geckodriver доступний через PATH, а потім повторіть: python3 scripts/qa_owner.py')


def main() -> int:
    if not available('firefox', SNAP_FIREFOX) or not available('geckodriver', SNAP_DRIVER):
        print_install_guide()
        return 2
    results = []
    for scenario in SCENARIOS:
        last = ''
        passed = False
        for attempt in range(1, 3):
            port = free_port()
            command = [sys.executable, 'scripts/qa_browser.py', '--scenario', scenario,
                       '--port', str(port), '--timeout', '25']
            try:
                proc = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, timeout=210)
                last = '\n'.join(proc.stdout.splitlines()[-8:])
                if proc.returncode == 0:
                    passed = True
                    break
            except subprocess.TimeoutExpired as exc:
                raw = exc.stdout or ''
                if isinstance(raw, bytes):
                    raw = raw.decode('utf-8', 'replace')
                last = '\n'.join(raw.splitlines()[-8:]) + '\nСценарій перевищив 210 секунд.'
            print(f'{scenario}: спроба {attempt} не пройшла; повторюю один раз.' if attempt == 1
                  else f'{scenario}: повторна спроба теж не пройшла.')
        results.append((scenario, passed, last))
    print('\n| Сценарій | Результат |')
    print('|---|---|')
    for scenario, passed, _ in results:
        print(f'| {scenario} | {"PASS" if passed else "FAIL"} |')
    for scenario, passed, output in results:
        if not passed:
            print(f'\n--- {scenario}: останній вивід ---\n{output}')
    return 0 if all(passed for _, passed, _ in results) else 1

if __name__ == '__main__':
    raise SystemExit(main())
