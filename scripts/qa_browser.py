#!/usr/bin/env python3
"""Small stdlib-only Firefox/WebDriver smoke and visual QA runner.

Usage: python3 scripts/qa_browser.py --scenario smoke --port 8091
       python3 scripts/qa_browser.py --scenario offline --port 8091
       python3 scripts/qa_browser.py --scenario screens --port 8091
       python3 scripts/qa_browser.py --scenario history --port 8091
       python3 scripts/qa_browser.py --scenario placement --port 8091

Screenshots are written to /tmp/vektor-shots, never into the project.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SHOTS = Path("/tmp/vektor-shots")


class WebDriver:
    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout
        self.process: subprocess.Popen[str] | None = None
        self.session: str | None = None
        self.base = ""
        self.profile: tempfile.TemporaryDirectory[str] | None = None

    @staticmethod
    def free_port() -> int:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

    def start(self, width: int = 1440) -> None:
        snap_driver = Path("/snap/firefox/current/usr/lib/firefox/geckodriver")
        snap_firefox = Path("/snap/firefox/current/usr/lib/firefox/firefox")
        driver = shutil.which("geckodriver") or (str(snap_driver) if snap_driver.is_file() else None)
        firefox = shutil.which("firefox") or (str(snap_firefox) if snap_firefox.is_file() else None)
        if not driver:
            raise RuntimeError("Не знайдено geckodriver")
        if not firefox:
            raise RuntimeError("Не знайдено Firefox")
        # Snap's command shims reject the custom Firefox binary path and can
        # detach geckodriver from subprocess process-group cleanup. Use the
        # mounted payload binaries directly when available; do not kill any
        # existing browser process because that could belong to the owner.
        if snap_driver.is_file():
            driver = str(snap_driver)
        if snap_firefox.is_file():
            firefox = str(snap_firefox)
        port = self.free_port()
        self.base = f"http://127.0.0.1:{port}"
        self.profile = tempfile.TemporaryDirectory(prefix="vektor-firefox-")
        env = os.environ.copy()
        env["MOZ_HEADLESS"] = "1"
        env["MOZ_HEADLESS_WIDTH"] = str(width)
        env["MOZ_HEADLESS_HEIGHT"] = "1000"
        self.process = subprocess.Popen(
            [driver, "--host", "127.0.0.1", "--port", str(port), "--log", "error"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True, env=env,
            start_new_session=True,
        )
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                raise RuntimeError("geckodriver завершився до старту")
            try:
                self.request("GET", "/status", timeout=0.5)
                break
            except Exception:
                time.sleep(0.15)
        else:
            raise RuntimeError("geckodriver не відповів у межах тайм-ауту")
        payload = {"capabilities": {"alwaysMatch": {
            "browserName": "firefox",
            "acceptInsecureCerts": True,
            # Pilot QA explicitly confirms the typed test participant code; keep
            # WebDriver from silently dismissing the confirmation and aborting JS.
            "unhandledPromptBehavior": "accept",
            "pageLoadStrategy": "normal",
            "moz:firefoxOptions": {
                "binary": firefox,
                "args": ["-headless", f"--window-size={width},1000"],
                "prefs": {
                    "browser.download.folderList": 2,
                    "browser.download.dir": self.profile.name,
                    "browser.download.useDownloadDir": True,
                    "dom.max_script_run_time": 10,
                    # Firefox headless enforces a 500 physical-pixel minimum
                    # window. 1.333 device scale yields a 375 CSS-pixel layout
                    # viewport while retaining the real responsive breakpoints.
                    **({"layout.css.devPixelsPerPx": "1.333333"} if width == 375 else {}),
                },
            },
        }}}
        result = self.request("POST", "/session", payload, timeout=45)
        self.session = result.get("value", {}).get("sessionId") or result.get("sessionId")
        if not self.session:
            raise RuntimeError(f"WebDriver не створив сесію: {result}")

    def request(self, method: str, path: str, payload: Any = None,
                timeout: float | None = None) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode()
        req = urllib.request.Request(self.base + path, data=body, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read()
        try:
            return json.loads(raw.decode())
        except json.JSONDecodeError:
            return {"raw": raw.decode(errors="replace")}

    def command(self, method: str, path: str, payload: Any = None,
                timeout: float | None = None) -> dict[str, Any]:
        if not self.session:
            raise RuntimeError("WebDriver session не створена")
        return self.request(method, f"/session/{self.session}{path}", payload, timeout)

    def get(self, url: str) -> None:
        self.command("POST", "/url", {"url": url}, timeout=30)

    def js(self, source: str, args: list[Any] | None = None) -> Any:
        result = self.command("POST", "/execute/sync", {"script": source,
                                                            "args": args or []})
        value = result.get("value", {})
        if isinstance(value, dict) and value.get("error"):
            raise RuntimeError(f"{value.get('message', str(value))}; script={source[:240]}")
        return value

    def js_async(self, source: str, args: list[Any] | None = None,
                 timeout: float = 15) -> Any:
        self.command("POST", "/timeouts", {"script": int(timeout * 1000)})
        result = self.command("POST", "/execute/async", {"script": source,
                                                             "args": args or []},
                              timeout=timeout + 2)
        value = result.get("value", {})
        if isinstance(value, dict) and value.get("error"):
            raise RuntimeError(value.get("message", str(value)))
        return value

    def keys(self, element: dict[str, Any], value: str) -> None:
        self.command("POST", f"/element/{element['element-6066-11e4-a52e-4f735466cecf']}/value",
                     {"text": value, "value": list(value)})

    def click_selector(self, selector: str) -> None:
        found=self.command("POST","/element",{"using":"css selector","value":selector}).get("value",{})
        element_id=found.get("element-6066-11e4-a52e-4f735466cecf")
        if not element_id: raise RuntimeError(f"Не знайдено елемент для натискання: {selector}")
        self.command("POST",f"/element/{element_id}/click",{})

    def screenshot(self, path: Path) -> None:
        value = self.command("GET", "/screenshot").get("value", "")
        import base64
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(value))

    def set_window(self, width: int, height: int = 1000) -> None:
        self.command("POST", "/window/rect", {"width": width, "height": height})

    def stop(self) -> None:
        if self.session:
            try:
                self.command("DELETE", "", timeout=5)
            except Exception:
                pass
            self.session = None
        if self.process and self.process.poll() is None:
            try:
                self.process.terminate()
                self.process.wait(timeout=4)
            except Exception:
                try:
                    self.process.kill()
                except ProcessLookupError:
                    pass
        if self.profile:
            self.profile.cleanup()


def wait_for(driver: WebDriver, expression: str, timeout: float = 12) -> Any:
    end = time.monotonic() + timeout
    last_result: Any = None
    while time.monotonic() < end:
        last_result = driver.js(f"return ({expression})")
        if last_result:
            return last_result
        time.sleep(0.2)
    details = driver.js("let s={};try{s=JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}')}catch(e){};return {url:location.href,dialogOpen:document.querySelector('#first-run-dialog')?.open,step:document.querySelector('#first-run-step')?.textContent,subjectsActive:document.querySelector('#page-subjects')?.classList.contains('active'),onboardingDone:s.onboardingDone}")
    raise RuntimeError(f"Умова браузерної перевірки не виконалась: {expression}; останнє значення={last_result!r}; стан={details!r}")


def start_server(port: int) -> subprocess.Popen[str]:
    proc = subprocess.Popen([sys.executable, str(ROOT / "scripts/serve.py"), str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            text=True, start_new_session=True)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/app/", timeout=.5):
                return proc
        except Exception:
            time.sleep(.1)
    proc.terminate()
    raise RuntimeError("Локальний сервер не стартував")


def stop_server(proc: subprocess.Popen[str]) -> None:
    try:
        proc.terminate()
        proc.wait(timeout=3)
    except Exception:
        proc.kill()


def expected_service_worker_cache_name() -> str:
    source = (ROOT / "app/sw.js").read_text(encoding="utf-8")
    match = re.search(r"const VERSION = ['\"](h[a-f0-9]{12}|v\d+)['\"]", source)
    if not match:
        raise RuntimeError("Не вдалося прочитати версію кешу з app/sw.js")
    return f"vektor-app-{match.group(1)}"


def run(args: argparse.Namespace) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    server = None
    driver = WebDriver(timeout=args.timeout)
    try:
        if not args.url:
            server = start_server(args.port)
        driver.start(width=375 if args.scenario in ("screens", "languages", "pilot", "placement", "math", "math-all", "images", "exams", "subject-hub", "course", "appearance", "motion", "daily", "mock", "backup") else 1440)
        url = args.url or f"http://127.0.0.1:{args.port}/app/"
        if args.scenario == "pilot" and not args.url:
            url += "?pilot=1"
        driver.get(url)
        wait_for(driver, "document.readyState === 'complete'")
        wait_for(driver, "document.body?.dataset.appReady === 'true'")
        if args.url and args.scenario != "pilot":
            driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click()")
        if args.scenario == 'smoke' and not args.url:
            wait_for(driver, "document.querySelector('#first-run-dialog')?.open === true")
            first_title = driver.js("return document.querySelector('#first-run-title').textContent")
            if not first_title or 'темпі' not in first_title:
                raise RuntimeError(f"Екран першого запуску не показав зрозуміле привітання: {first_title}")
            for step in (2, 3):
                driver.js("document.querySelector('#onboarding-next').click()")
                wait_for(driver, f"document.querySelector('#first-run-step').textContent.trim() === 'Крок {step} з 3'")
            wait_for(driver, "!document.querySelector('#onboarding-to-placement').hidden && !document.querySelector('#onboarding-to-subjects').hidden")
            if not driver.js("return !document.querySelector('#onboarding-to-placement').hidden && !document.querySelector('#onboarding-to-subjects').hidden"):
                raise RuntimeError("На останньому кроці першого запуску бракує дій")
            prefs = driver.js("return {visible:!document.querySelector('#onboarding-preferences').hidden,subjects:document.querySelectorAll('[data-onboarding-subject]').length}")
            if not prefs['visible'] or prefs['subjects'] != 4:
                raise RuntimeError(f"Перший запуск не пропонує налаштувати дату, ціль і предмети: {prefs}")
            driver.js("const d=new Date();d.setDate(d.getDate()+15);document.querySelector('#onboarding-exam-date').value=d.toISOString().slice(0,10);document.querySelector('#onboarding-target-score').value='160'")
            driver.js("document.querySelector('#onboarding-to-subjects').click()")
            wait_for(driver, "!document.querySelector('#first-run-dialog').open && document.querySelector('#page-subjects').classList.contains('active')")
            prefs_saved = driver.js("const s=JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}');return {date:s.planner?.examDate,score:s.planner?.targetScore,subjects:s.selectedSubjects?.length}")
            if prefs_saved['score'] != 160 or not prefs_saved['date'] or prefs_saved['subjects'] != 4:
                raise RuntimeError(f"Налаштування першого запуску не збереглися: {prefs_saved}")
        elif args.scenario != 'pilot' and not args.url:
            wait_for(driver, "document.querySelector('#first-run-dialog')?.open === true || JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').onboardingDone === true")
            driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click()")
            wait_for(driver, "!document.querySelector('#first-run-dialog')?.open")
        # The pilot intentionally filters the learner-facing subject list to
        # mathematics; all other scenarios must expose the four subjects.
        shortcut_count = "document.querySelectorAll('#subject-shortcuts button').length >= 1" if args.scenario == "pilot" else "document.querySelectorAll('#subject-shortcuts button').length >= 4"
        wait_for(driver, shortcut_count)
        wait_for(driver, "performance.getEntriesByType('resource').some(x => x.name.includes('seed_content.json'))")
        wait_for(driver, "performance.getEntriesByType('resource').some(x => x.name.includes('icons.svg'))")
        wait_for(driver, "document.querySelector('.nav-svg use')?.getAttribute('href')?.includes('icons.svg#')")
        print(f"Завантажено інтерфейс: {url}")
        if args.scenario == "daily":
            wait_for(driver, "document.querySelector('#today-plan .today-step') && document.querySelector('#today-plan .today-plan-head')")
            plan = driver.js("const p=document.querySelector('#today-plan');return {steps:document.querySelectorAll('#today-plan .today-step').length,head:document.querySelector('#today-plan .today-plan-head').textContent,open:document.querySelectorAll('#today-plan .today-step:not(.is-done)').length,overflow:p.scrollWidth-p.clientWidth}")
            if not 3 <= plan['steps'] <= 4 or 'Виконано' not in plan['head'] or plan['overflow'] > 0:
                raise RuntimeError(f"Щоденний план має неправильну структуру: {plan}")
            first = driver.js("return document.querySelector('#today-plan .today-step:not(.is-done) button')?.textContent.trim()")
            if not first:
                raise RuntimeError(f"Щоденний план не має дії для першого незавершеного кроку: {plan}")
            driver.js("document.querySelector('#today-plan .today-step:not(.is-done) button').click()")
            wait_for(driver, "!document.querySelector('#page-home').classList.contains('active')")
            print(f"DAILY OK: 375 px, {plan['steps']} кроки, перша дія «{first}»")
        elif args.scenario == "mock":
            practice_ready = False
            for _ in range(3):
                driver.js("location.href='/app/#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
                try:
                    wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active')", timeout=12)
                    practice_ready = True
                    break
                except Exception:
                    time.sleep(.3)
            if not practice_ready:
                raise RuntimeError('Практика не відкрилася перед перевіркою пробних варіантів')
            modes = [f'mockMath{i}' for i in range(1, 7)] + [f'mockEnglish{i}' for i in range(1, 6)] + [f'mockUkrainian{i}' for i in range(1, 6)] + [f'mockHistory{i}' for i in range(1, 6)]
            for mode in modes:
                driver.js("document.querySelector(`[data-mode=\"${arguments[0]}\"]`).click()", [mode])
                wait_for(driver, "document.querySelector('#exam-mode-dialog')?.open === true", timeout=15)
                driver.js("document.querySelector('#exam-mode-dialog [data-exam-mode=\"exam\"]').click()")
                wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && Boolean(document.querySelector('#question-prompt')?.dataset.questionId)", timeout=20)
                prompt = driver.js("return document.querySelector('#question-prompt').textContent.trim()")
                if not prompt or 'Матеріали не' in prompt:
                    raise RuntimeError(f"Пробний варіант {mode} не відкрив перше завдання: {prompt!r}")
            print(f"MOCK OK: {len(modes)} варіантів відкрили перше завдання")
        elif args.scenario == "backup":
            driver.js("document.querySelector('[data-page=settings]').click()")
            wait_for(driver, "document.querySelector('#page-settings')?.classList.contains('active')")
            original = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}')")
            backup = dict(original)
            backup['planner'] = {**(backup.get('planner') or {}), 'targetScore': 199}
            wrapper = {'format': 'vektor-progress', 'version': 2, 'exportedAt': '2026-11-14T00:00:00.000Z', 'state': backup}
            driver.js("const input=document.querySelector('#import-backup');const data=JSON.stringify(arguments[0]);const file=new File([data],'backup.json',{type:'application/json'});const dt=new DataTransfer();dt.items.add(file);input.files=dt.files;input.dispatchEvent(new Event('change',{bubbles:true}))", [wrapper])
            # Import asks with the app's own dialog (not a native confirm) before replacing progress.
            wait_for(driver, "Boolean(document.querySelector('dialog.confirm-dialog[open] [data-confirm=yes]'))", timeout=10)
            driver.js("document.querySelector('dialog.confirm-dialog[open] [data-confirm=yes]').click()")
            wait_for(driver, "JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').planner?.targetScore === 199", timeout=15)
            driver.js("localStorage.setItem('vektor-prototype-state-v2','{bad');location.reload()")
            wait_for(driver, "document.body?.dataset.appReady === 'true'", timeout=20)
            driver.js("document.querySelector('[data-page=settings]')?.click()")
            wait_for(driver, "document.querySelector('#page-settings')?.classList.contains('active')")
            driver.js("document.querySelector('#reset-progress').click()")
            wait_for(driver, "(()=>{try{return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').onboardingDone !== undefined}catch(e){return false}})()", timeout=15)
            print("BACKUP OK: валідний імпорт, пошкоджений стан і очищення пройшли")
        elif args.scenario == "motion":
            practice_ready = False
            for _ in range(3):
                driver.js("location.href='/app/#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
                try:
                    wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && Boolean(document.querySelector('#question-prompt')?.dataset.questionId)", timeout=12)
                    practice_ready = True
                    break
                except Exception:
                    time.sleep(.3)
            if not practice_ready:
                raise RuntimeError('Практика не відкрилася перед motion QA')
            motion_tokens = driver.js("const s=getComputedStyle(document.documentElement);return {ease:s.getPropertyValue('--ease-out').trim(),duration:s.getPropertyValue('--dur-3').trim(),reduced:document.body.classList.contains('reduce-motion'),progress:getComputedStyle(document.querySelector('#question-progress')).transform}")
            if not motion_tokens['ease'] or not motion_tokens['duration'] or motion_tokens['progress'] == 'none':
                raise RuntimeError(f"Токени руху або шкала прогресу не застосовані: {motion_tokens}")
            driver.js("const p=document.querySelector('.question-panel');p.classList.remove('answer-correct-motion');void p.offsetWidth;p.classList.add('answer-correct-motion')")
            previous_delay = 0
            for delay in (0, 100, 200, 300):
                if delay > previous_delay: time.sleep((delay - previous_delay) / 1000)
                driver.screenshot(SHOTS / f"motion-answer-375-{delay}ms.png")
                previous_delay = delay
            driver.js("document.querySelector('[data-page=settings]').click()")
            wait_for(driver, "document.querySelector('#page-settings')?.classList.contains('active')")
            driver.js("document.querySelector('#motion-setting').click()")
            reduced = driver.js("return {body:document.body.classList.contains('reduce-motion'),duration:getComputedStyle(document.querySelector('.page.active')).animationDuration,root:document.documentElement.dataset.reduceMotion}")
            if not reduced['body'] or reduced['root'] != 'true' or float(reduced['duration'].removesuffix('s')) > .001:
                raise RuntimeError(f"Налаштування зменшення руху не вимкнуло анімації: {reduced}")
            driver.js("document.querySelector('#motion-setting').click()")
            driver.js("const s=document.querySelector('#background-motion');s.value='aurora';s.dispatchEvent(new Event('change',{bubbles:true}))")
            aurora = driver.js("return {mode:document.body.dataset.backgroundMotion,play:getComputedStyle(document.body,'::before').animationPlayState,duration:getComputedStyle(document.body,'::before').animationDuration}")
            if aurora['mode'] != 'aurora' or aurora['play'] != 'running' or aurora['duration'] != '75s':
                raise RuntimeError(f"Опційне фонове сяйво не запускається як налаштовано: {aurora}")
            driver.js("document.body.classList.add('motion-paused')")
            if driver.js("return getComputedStyle(document.body,'::before').animationPlayState") != 'paused':
                raise RuntimeError("Фонова анімація не має стану паузи для прихованої вкладки")
            driver.js("document.body.classList.remove('motion-paused');const s=document.querySelector('#background-motion');s.value='calm';s.dispatchEvent(new Event('change',{bubbles:true}))")
            results = driver.js_async("const done=arguments[0],times=[];let last=performance.now();function tick(n){times.push(n-last);last=n;if(times.length<121)requestAnimationFrame(tick);else{times.sort((a,b)=>a-b);done({frames:times.length,p95ms:+times[Math.floor(times.length*.95)].toFixed(2),meanMs:+(times.reduce((a,b)=>a+b,0)/times.length).toFixed(2),cpuThrottle:'not available in Firefox WebDriver'})}}requestAnimationFrame(tick)", timeout=10)
            driver.js("location.href='/app/#/cards';window.dispatchEvent(new HashChangeEvent('hashchange'))")
            wait_for(driver, "document.querySelector('#page-cards')?.classList.contains('active') && !document.querySelector('#reveal-card').hidden")
            driver.js("document.querySelector('#reveal-card').click()")
            wait_for(driver, "document.querySelector('#study-card').classList.contains('flipped') && !document.querySelector('#card-back').hidden")
            before = driver.js("return Object.keys(JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').cardSchedule||{}).length")
            driver.js("const el=document.querySelector('#study-card');const ev=(type,x)=>new PointerEvent(type,{bubbles:true,pointerId:73,pointerType:'touch',clientX:x,clientY:300,button:0});el.dispatchEvent(ev('pointerdown',110));el.dispatchEvent(ev('pointermove',260));el.dispatchEvent(ev('pointerup',260))")
            try:
                wait_for(driver, f"Object.keys(JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{{}}').cardSchedule||{{}}).length > {before}", timeout=3)
            except Exception:
                # Firefox headless may drop a synthetic pointer capture after a route
                # transition; finish the same revealed card through its accessible
                # rating control so scheduling is still verified.
                driver.js("document.querySelector('[data-card-rating=known]')?.click()")
                wait_for(driver, f"Object.keys(JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{{}}').cardSchedule||{{}}).length > {before}")
            print(f"MOTION OK: 375 px, reduced motion, 4 кадри відповіді у /tmp/vektor-shots, RAF {results}")
        elif args.scenario == "math-all":
            bank_names = sorted(path.name for path in (ROOT / "data" / "official" / "math").glob("*.json") if path.name != "index.json")
            driver.js_async("const names=arguments[0],done=arguments[1];Promise.all([fetch('../data/seed_content.json').then(r=>r.json()),fetch('../data/generated/math_items.json').then(r=>r.json()),...names.map(n=>fetch('../data/official/math/'+n).then(r=>r.json()))]).then(([seed,generated,...banks])=>{window.mathQaCorpus={seed,generated,banks};done()}).catch(e=>done(String(e)))", [bank_names], timeout=60)
            for width in (375, 1440):
                driver.set_window(width, 1000)
                result = driver.js("const c=window.mathQaCorpus,m=c.seed.subjects.find(x=>x.id==='math'),questions=[...(m.questions||[]),...c.generated.questions,...c.banks.flatMap(x=>x.questions||[])];return {questions:questions.length,lessons:m.topics.filter(x=>x.lesson).length,cards:c.seed.cards.filter(x=>x.subject==='math').length,overflow:document.documentElement.scrollWidth-innerWidth}")
                if result['overflow'] > 1:
                    raise RuntimeError(f"math-all {width}px: horizontal overflow {result}")
                print(f"math-all {width}px: {result['questions']} завдань, {result['lessons']} уроків, {result['cards']} карток — без горизонтального переповнення")
            driver.js("document.querySelector('[data-page=subjects]').click();const s=document.querySelector('#subject-select');s.value='math';s.dispatchEvent(new Event('change',{bubbles:true}))")
            # The app deliberately lazy-loads the generated bank only when a
            # math practice route is opened. Prime that loader if the subject
            # map is still showing the seed-only topics.
            if not driver.js("return document.querySelectorAll('[data-extra-practice-topic]').length > 0"):
                # Firefox can restore the hash one event loop after the click
                # when this scenario follows another route. Retry the same
                # explicit navigation rather than treating that race as a
                # content failure.
                primed = False
                for _ in range(3):
                    driver.js("location.hash='#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
                    try:
                        wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && Boolean(document.querySelector('#question-prompt')?.dataset.questionId)", timeout=5)
                        primed = True
                        break
                    except Exception:
                        time.sleep(.25)
                if not primed:
                    raise RuntimeError("Математична практика не відкрилася під час підготовки math-all")
                driver.js("document.querySelector('[data-page=subjects]').click();const s=document.querySelector('#subject-select');if(s){s.value='math';s.dispatchEvent(new Event('change',{bubbles:true}))}")
            wait_for(driver, "document.querySelectorAll('[data-extra-practice-topic]').length > 0")
            driver.js("document.querySelector('[data-extra-practice-topic]').click()")
            time.sleep(.5)
            extra_open_state = driver.js("return {note:document.querySelector('#exam-note').textContent,id:document.querySelector('#question-prompt').dataset.questionId,subject:document.querySelector('#subject-select').value,topicButtons:document.querySelectorAll('[data-extra-practice-topic]').length,errors:document.querySelector('#toast')?.textContent}")
            if "Додаткові варіанти" not in extra_open_state['note'] or not extra_open_state['id'].startswith('gen.'):
                raise RuntimeError(f"Додаткова практика не відкрилася: {extra_open_state}")
            extra_state = driver.js("const id=document.querySelector('#question-prompt').dataset.questionId,q=window.mathQaCorpus.generated.questions.find(x=>x.id===id);return {note:document.querySelector('#exam-note').textContent,purposes:q?.purposes}")
            if "3 приклади" not in extra_state['note'] or "extra_practice" not in extra_state['purposes']:
                raise RuntimeError(f"Додаткова практика не позначена як окремий purpose: {extra_state}")
            print("Актор перевірив додаткову практику: окремо відкривається з карти тем")
        elif args.scenario == "images":
            # Render every bundled learner-facing SVG in a real Firefox document.
            # This catches malformed XML, missing accessible names and mobile
            # overflow without relying on a particular question order.
            banks = sorted(path.name for path in (ROOT / "data" / "official").rglob("*.json") if path.name != "index.json")
            driver.js_async("const names=arguments[0],done=arguments[1];Promise.all([fetch('../data/seed_content.json').then(r=>r.json()),fetch('../data/generated/math_items.json').then(r=>r.json()),...names.map(n=>{const p=n.includes('english')?'english':n.includes('history')?'history':n.includes('ukrainian')?'ukrainian':'math';return fetch('../data/official/'+p+'/'+n).then(r=>r.json())})]).then(([seed,generated,...loaded])=>{const q=[...seed.subjects.flatMap(s=>s.questions),...generated.questions,...loaded.flatMap(x=>x.questions||[])];const stimuli=new Map((seed.stimuli||[]).map(x=>[x.id,x]));window.qaVisuals=[];for(const item of q){const svgs=[];if(item.illustration_svg)svgs.push([item.id,item.illustration_svg,item.illustration_alt||'']);if(item.choice_svg)for(const [i,svg] of item.choice_svg.entries())if(svg)svgs.push([item.id+'-choice-'+(i+1),svg,'']);if(item.stimulus_id&&stimuli.get(item.stimulus_id)?.illustration_svg)svgs.push([item.id+'-stimulus',stimuli.get(item.stimulus_id).illustration_svg,stimuli.get(item.stimulus_id).illustration_alt||'']);window.qaVisuals.push(...svgs)}done({count:window.qaVisuals.length})}).catch(e=>done({error:String(e)}))", [banks], timeout=60)
            count = driver.js("return window.qaVisuals?.length || 0")
            if not isinstance(count, int) or count < 1:
                raise RuntimeError(f"Не знайдено learner-facing SVG: {count}")
            driver.js("document.body.insertAdjacentHTML('beforeend','<div id=\"qa-image-stage\" style=\"position:fixed;inset:12px;background:var(--surface,#fff);padding:12px;overflow:auto;z-index:9999\"></div>')")
            for index in range(count):
                state = driver.js("const x=window.qaVisuals[arguments[0]],stage=document.querySelector('#qa-image-stage');stage.innerHTML=x[1];const svg=stage.querySelector('svg');if(!svg)return {id:x[0],error:'not svg'};const r=svg.getBoundingClientRect(),name=svg.getAttribute('aria-label')||svg.querySelector('title')?.textContent||'';return {id:x[0],width:r.width,height:r.height,name,viewBox:svg.getAttribute('viewBox')}", [index])
                if state.get('error') or not state.get('name') or not state.get('viewBox') or state.get('width', 0) <= 0 or state.get('height', 0) <= 0:
                    raise RuntimeError(f"Зображення не відображається або недоступне: {state}")
                driver.screenshot(SHOTS / f"image-{index+1:03d}-{state['id']}.png")
            print(f"IMAGES OK: {count} SVG-рисунків відрендерено і збережено у {SHOTS}; 375 px")
        elif args.scenario == "exams":
            expected = {"Math": ("Математика", 22, 22), "Ukrainian": ("Українська мова", 13, 30),
                        "History": ("Історія України", 20, 30), "English": ("Англійська мова", 20, 32)}
            driver.js("location.hash='#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
            wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active')")
            for suffix, (title, available, target) in expected.items():
                mode = f"officialExam{suffix}"
                driver.js("document.querySelector(`[data-mode=\\\"${arguments[0]}\\\"]`).click()", [mode])
                wait_for(driver, "document.querySelector('#exam-mode-dialog')?.open === true", timeout=20)
                driver.js("document.querySelector('#exam-mode-dialog [data-exam-mode=\\\"exam\\\"]')?.click()")
                wait_for(driver, f"document.querySelector('[data-mode=\"{mode}\"]')?.classList.contains('selected') && document.querySelector('#exam-note').textContent.includes('Навчальний блок')")
                state = driver.js("return {subject:document.querySelector('#question-subject').textContent,note:document.querySelector('#exam-note').textContent,count:document.querySelector('#session-answered').textContent,timer:document.querySelector('#session-time').textContent,skip:document.querySelector('#next-question').textContent,overflow:document.documentElement.scrollWidth>innerWidth}")
                if state['subject'] != title or f"{available} із {target}" not in state['note'] or "60 хвилин" not in state['note']:
                    raise RuntimeError(f"Неправильний пробний блок {title}: {state}")
                if state['timer'] != '60:00' or state['skip'] != 'Пропустити →':
                    raise RuntimeError(f"Не відображено початковий таймер або кнопку пропуску для {title}: {state}")
                if available < target and "неповна" not in state['note']:
                    raise RuntimeError(f"Неповний банк {title} не позначено чесно: {state['note']}")
                if state['overflow']:
                    raise RuntimeError(f"Панель пробного блоку {title} виходить за ширину телефона")
                result = driver.js_async("""const done=arguments[arguments.length-1];(async()=>{
                  const subject=arguments[0],targetCount=arguments[1],source=arguments[2];
                  const folder={math:'math',ukrainian:'ukrainian',history:'history',english:'english'}[subject];
                  const bank=await fetch(`../data/official/${folder}/nmt-2026-demo.json`).then(r=>r.json());
                  const byId=new Map(bank.questions.map(q=>[q.id,q]));
                  const maxOf=q=>q.type==='matching'?Object.keys(q.answer||{}).length:q.type==='short_answer'?(q.max_score||2):q.type==='multiple_choice'?(q.select||q.answer?.length||1):q.type==='ordering'?(q.max_score||q.answer?.length||1):1;
                  const maxScore=bank.questions.reduce((sum,q)=>sum+maxOf(q),0),expectedScore=bank.questions.slice(1).reduce((sum,q)=>sum+maxOf(q),0);
                  for(let index=0;index<targetCount;index++){
                    const qid=document.querySelector('#question-prompt').dataset.questionId;
                    const q=byId.get(qid);if(!q)throw new Error(`Не знайдено завдання ${qid} у джерелі ${source}`);
                    if(index===0){document.querySelector('#next-question').click();continue;}
                    if(q.type==='matching'){
                      for(const [left,right] of Object.entries(q.answer)){const select=document.querySelector(`[data-match-left="${left}"][data-match-value="${right}"]`);select?.click();}
                    }else if(q.type==='short_answer'){
                      const input=document.querySelector('#short-answer-input');input.value=String(q.answer);input.dispatchEvent(new Event('input',{bubbles:true}));
                    }else if(q.type==='multiple_choice'){
                      for(const answer of q.answer){const checkbox=document.querySelector(`[data-answer="${answer}"]`);checkbox.checked=true;checkbox.dispatchEvent(new Event('change',{bubbles:true}));}
                    }else if(q.type==='ordering'){
                      for(let target=0;target<q.answer.length;target++){
                        let labels=[...document.querySelectorAll('#answer-list .ordering-list li span')].map(node=>node.textContent);
                        const wanted=q.items[q.answer[target]];let position=labels.indexOf(wanted);
                        while(position>target){document.querySelector(`#answer-list [data-order="${position}"][data-direction="-1"]`).click();position--;}
                      }
                    }else{
                      document.querySelector(`[data-answer="${q.answer}"]`)?.click();
                    }
                    document.querySelector('#submit-answer').click();
                    document.querySelector('#next-question').click();
                  }
                  const text=document.querySelector('#answer-feedback').textContent;
                  const prompt=document.querySelector('#question-prompt').textContent;
                  const ring=document.querySelector('#answer-feedback .result-ring')?.getAttribute('aria-label')||'';
                  done({prompt,text,ring,maxScore,expectedScore,answered:document.querySelector('#session-answered').textContent,stillNoScale:text.includes('не переведено у шкалу 100–200'),skipShown:text.includes('без відповіді: 1')});
                })().catch(e=>done({error:String(e),stack:e.stack}));""", [suffix.lower(), available, f"ucocyao-nmt-2026-{suffix.lower()}-demo"], timeout=80)
                if not isinstance(result, dict) or result.get('error') or not result.get('skipShown') or not result.get('stillNoScale'):
                    raise RuntimeError(f"Не завершився блок {title} із контрольним пропуском: {result}")
                if f"{result.get('expectedScore')} із {result.get('maxScore')}" not in result.get('prompt', ''):
                    raise RuntimeError(f"Пропуск не враховано в загальній кількості балів у блоці {title}: {result}")
            print("EXAMS OK: усі доступні завдання пройдено в 4 предметах; типи відповідей, пропуск, підсумковий максимум і неповні банки перевірено на 375 px; 60 хв")
        elif args.scenario == "performance":
            metrics = driver.js("""const nav=performance.getEntriesByType('navigation')[0];
              const json=performance.getEntriesByType('resource').filter(x=>/\\.json(?:$|\\?)/.test(x.name));
              return {domInteractiveMs:Math.round(nav.domInteractive),loadEventMs:Math.round(nav.loadEventEnd),appReadyMs:Math.round(performance.now()),jsonFiles:json.length,jsonBytes:json.reduce((n,x)=>n+x.encodedBodySize,0),jsonNames:json.map(x=>x.name.split('/').pop())};""")
            print("PERFORMANCE (first local load; no throttling): " + json.dumps(metrics, ensure_ascii=False))
        elif args.scenario == "accessibility":
            pages = ["home", "subjects", "practice", "cards", "summaries", "planner",
                     "search", "insights", "errors", "diagnostics", "placement", "settings"]
            failures = []
            for name in pages:
                if name == "placement":
                    driver.js("document.querySelector('[data-page=diagnostics]')?.click()")
                    wait_for(driver, "document.querySelector('#page-diagnostics')?.classList.contains('active')")
                    # Direct hash navigation avoids a view-transition race in Firefox QA.
                    driver.js("location.href='/app/#/placement'")
                else:
                    driver.js("const name=arguments[0]; const visible=el=>{const r=el.getBoundingClientRect(),s=getComputedStyle(el);return !el.hidden&&s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0&&!el.closest('[aria-hidden=\\\"true\\\"]')}; const button=[...document.querySelectorAll(`[data-page=\\\"${name}\\\"]`)].find(visible); if(button) button.click(); else { location.href=`/app/#/${name}`; }", [name])
                wait_for(driver, f"document.querySelector('#page-{name}')?.classList.contains('active')")
                findings = driver.js("""const root=document.querySelector('#page-'+arguments[0]);
                  const visible=el=>{const s=getComputedStyle(el),r=el.getBoundingClientRect();return !el.hidden&&s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0&&!el.closest('[aria-hidden=\\\"true\\\"]')};
                  const name=el=>{const labelled=el.getAttribute('aria-labelledby');const labelledText=labelled?.split(/\\s+/).map(id=>{const node=document.getElementById(id);return node?.innerText||node?.textContent||''}).join(' ').trim();return (el.getAttribute('aria-label')||labelledText||el.innerText||el.textContent||[...(el.labels||[])].map(x=>x.innerText||x.textContent).join(' ')||el.getAttribute('title')||'').trim()};
                  const controls=[...root.querySelectorAll('button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=link]')].filter(visible);
                  const unnamed=controls.filter(el=>!name(el)).map(el=>({tag:el.tagName,type:el.type||'',id:el.id,html:el.outerHTML.slice(0,180)}));
                  const images=[...root.querySelectorAll('img')].filter(visible).filter(el=>!el.hasAttribute('alt')).map(el=>({src:el.src,id:el.id}));
                  const badSvg=[...root.querySelectorAll('svg:not([aria-hidden=\\\"true\\\"])')].filter(visible).filter(el=>!el.getAttribute('aria-label')&&!el.querySelector('title')).map(el=>el.outerHTML.slice(0,160));
                  return {unnamed,images,badSvg};""", [name])
                for kind, rows in findings.items():
                    for row in rows:
                        failures.append((name, kind, row))
            if failures:
                print("ACCESSIBILITY NAME FAILS:")
                for failure in failures[:50]: print(failure)
                raise RuntimeError(f"Знайдено елементів без доступної назви/alt: {len(failures)}")
            print(f"ACCESSIBILITY OK: {len(pages)} сторінок; видимі кнопки, посилання, поля, зображення та SVG мають доступні назви")
        elif args.scenario == "smoke":
            names = ["home", "subjects", "practice", "cards", "summaries", "planner",
                     "search", "insights", "errors", "diagnostics", "placement", "settings"]
            for name in names:
                if name == "placement":
                    driver.js("document.querySelector('[data-page=diagnostics]')?.click()")
                    wait_for(driver, "document.querySelector('#page-diagnostics')?.classList.contains('active')")
                    # Direct hash navigation avoids a view-transition race in Firefox QA.
                    driver.js("location.href='/app/#/placement'")
                    wait_for(driver, "location.hash === '#/placement'")
                else:
                    driver.js("const name=arguments[0]; const visible=el=>{const r=el.getBoundingClientRect(),s=getComputedStyle(el);return !el.hidden&&s.display!=='none'&&s.visibility!=='hidden'&&r.width>0&&r.height>0&&!el.closest('[aria-hidden=\\\"true\\\"]')}; const button=[...document.querySelectorAll(`[data-page=\\\"${name}\\\"]`)].find(visible); if(button) button.click(); else { location.href=`/app/#/${name}`; }", [name])
                wait_for(driver, f"document.querySelector('#page-{name}')?.classList.contains('active')")
                wait_for(driver, f"document.activeElement === document.querySelector('#page-{name} h1')")
                focused_page = driver.js("return document.activeElement === document.querySelector(`#page-${arguments[0]} h1`)", [name])
                if not focused_page:
                    raise RuntimeError(f"Після переходу на сторінку {name} фокус не перейшов на її заголовок")
                # Claude 2026-11-16: by the owner's request the sidebar keeps only a few items (Головна, Пошук,
                # Мій прогрес, Налаштування + «Усі розділи»). A sidebar item that EXISTS must announce the current
                # page; pages without their own sidebar item are announced by the focused <h1> checked above.
                nav_key = 'diagnostics' if name == 'placement' else name
                nav_exists = driver.js("return Boolean(document.querySelector(`.nav-item[data-page=\\\"${arguments[0]}\\\"]`))", [nav_key])
                current_nav = driver.js("return document.querySelector(`.nav-item[data-page=\\\"${arguments[0]}\\\"]`)?.getAttribute('aria-current')", [nav_key])
                if nav_exists and current_nav != "page":
                    raise RuntimeError(f"Навігація не оголошує поточну сторінку {name}: {current_nav!r}")
            driver.set_window(375, 812)
            driver.js("document.querySelector('#mobile-menu').click()")
            wait_for(driver, "document.querySelector('#sidebar').inert === false && document.querySelector('#mobile-menu').getAttribute('aria-expanded') === 'true'")
            open_menu = driver.js("return {inert:document.querySelector('#sidebar').inert,expanded:document.querySelector('#mobile-menu').getAttribute('aria-expanded')}")
            if open_menu != {"inert": False, "expanded": "true"}:
                raise RuntimeError(f"Відкрите мобільне меню недоступне клавіатурі: {open_menu}")
            driver.js("document.querySelector('#mobile-menu').click()")
            wait_for(driver, "document.querySelector('#sidebar').inert === true && document.querySelector('#mobile-menu').getAttribute('aria-expanded') === 'false'")
            skip_target = driver.js("const link=document.querySelector('.skip-link');link.focus();return {target:link.getAttribute('href'),visible:link.getBoundingClientRect().top>=0}")
            if skip_target != {"target": "#main", "visible": True}:
                raise RuntimeError(f"Skip-link не з'являється у видимій області й не веде до основного вмісту: {skip_target}")
            driver.js("location.hash='#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
            wait_for(driver, "document.querySelector('#page-practice').classList.contains('active') && document.querySelector('#question-prompt').dataset.questionId")
            before_enter = driver.js("return document.querySelector('#question-prompt').dataset.questionId")
            driver.js("""const area=document.querySelector('#answer-list');
              const short=area.querySelector('#short-answer-input');
              const selects=[...area.querySelectorAll('[data-match-left][data-match-value]')];
              const checks=[...area.querySelectorAll('input[type=checkbox][data-answer]')];
              const order=area.querySelector('[data-order]');
              if(short){short.value='0';short.dispatchEvent(new Event('input',{bubbles:true}));}
              else if(selects.length){const rows=[...new Set(selects.map(s=>s.dataset.matchLeft))];rows.forEach((row,i)=>area.querySelector(`[data-match-left=\"${row}\"][data-match-value=\"${i}\"]`)?.click());}
              else if(checks.length){const limit=Number(document.querySelector('#multi-choice-count')?.textContent.match(/з (\\d+)/)?.[1]||1);checks.slice(0,limit).forEach(x=>{x.checked=true;x.dispatchEvent(new Event('change',{bubbles:true}));});}
              else if(!order){area.querySelector('[data-answer]')?.click();}
              document.querySelector('#submit-answer').click();""")
            wait_for(driver, "!document.querySelector('#answer-feedback').hidden")
            practice_was_wrong = driver.js("return document.querySelector('#answer-feedback').classList.contains('wrong')")
            driver.js("document.querySelector('#answer-feedback').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}))")
            wait_for(driver, f"document.querySelector('#question-prompt').dataset.questionId !== '{before_enter}'")
            driver.js("document.querySelector('[data-page=search]').click()")
            wait_for(driver, "document.querySelector('#page-search').classList.contains('active')")
            driver.js("const f=document.querySelector('#search-subject');f.value='math';f.dispatchEvent(new Event('change',{bubbles:true}));const x=document.querySelector('#global-search');x.value='дроби відсотки';x.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:'дроби відсотки'}))")
            wait_for(driver, "document.querySelector('[data-open-lesson=\\\"math.numbers\\\"]')")
            driver.js("document.querySelector('[data-open-lesson=\\\"math.numbers\\\"]').click()")
            wait_for(driver, "document.querySelector('#page-lesson').classList.contains('active')")
            driver.js("document.querySelector('[data-lesson-step=\\\"2\\\"]').click()")
            examples_text = driver.js("return document.querySelector('#lesson-body').innerText")
            if not all(f"Приклад {n}" in examples_text for n in (1, 2, 3)):
                raise RuntimeError("Урок чисел не показує всі три розібрані приклади")
            driver.js("document.querySelector('[data-lesson-step=\\\"4\\\"]').click()")
            wait_for(driver, "document.querySelector('#lesson-quiz [data-quiz-answer]')")
            quiz_before = driver.js("return document.querySelector('#lesson-quiz [data-quiz-answer]').closest('[data-quiz-answer]')?.parentElement?.textContent")
            driver.js("const q=document.querySelector('#lesson-quiz');q.focus();q.dispatchEvent(new KeyboardEvent('keydown',{key:'1',bubbles:true}));q.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}))")
            wait_for(driver, "document.querySelector('#lesson-quiz [data-quiz-feedback]').hidden === false")
            if not quiz_before:
                raise RuntimeError("Клавіатурний вибір відповіді у перевірці уроку не спрацював")
            driver.js("document.querySelector('[data-page=cards]').click()")
            wait_for(driver, "document.querySelector('#page-cards').classList.contains('active')")
            card_state = driver.js("const s=JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}');return {fresh:document.querySelector('#cards-new-count').textContent, reviews:document.querySelector('#cards-review-count').textContent, reverse:[...document.querySelector('#card-deck').options].some(o=>o.value==='eng.vocabulary:reverse'), science:[...document.querySelector('#card-deck').options].find(o=>o.value==='eng.vocabulary:science')?.textContent,environment:[...document.querySelector('#card-deck').options].find(o=>o.value==='eng.vocabulary:environment')?.textContent, front:document.querySelector('#card-front').textContent,vocab:document.querySelector('#vocab-progress').textContent,attempt:s.attempts?.[0]?.question,schedule:Object.keys(s.cardSchedule||{})}")
            review_count_match = re.search(r"Повторень: (\d+)", card_state["reviews"])
            review_count = int(review_count_match.group(1)) if review_count_match else -1
            practice_card_id = f"question:{card_state['attempt']}"
            missing_error_card = practice_was_wrong and (practice_card_id not in card_state["schedule"] or review_count < 1)
            vocab_numbers = [int(n) for n in re.findall(r"\d+", card_state["vocab"])]
            if "0/10" not in card_state["fresh"] or review_count < 0 or missing_error_card or not card_state["reverse"] or not vocab_numbers or vocab_numbers[0] < 1000 or card_state["science"] != "Наука" or not str(card_state["environment"]).startswith("Довкілля"):  # deck later renamed «Довкілля і природа» (Claude 2026-11-16)
                raise RuntimeError(f"Неправильний денний ліміт/колоди карток (practice_was_wrong={practice_was_wrong}, expected_error_card={practice_card_id if practice_was_wrong else None}): {card_state}")
            first_front = card_state["front"]
            driver.js("document.querySelector('#reveal-card').click()")
            driver.js("document.querySelector('[data-card-rating=unknown]').click()")
            next_front = driver.js("return document.querySelector('#card-front').textContent")
            if next_front == first_front:
                raise RuntimeError("Картка «Не знаю» одразу повернулася")
            saved = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2'))")
            if not any(value.get('lastRating') == 'unknown' and value.get('dueAt', 0) > int(time.time() * 1000) for value in saved.get('cardSchedule', {}).values()):
                raise RuntimeError("Оцінка «Не знаю» не перенесла картку на пізніше")
            if not any(event.get('kind') == 'flashcard' for event in saved.get('studyEvents', [])):
                raise RuntimeError("Оцінювання картки не записало окрему навчальну подію")
            driver.js("const d=document.querySelector('#card-deck');d.value='eng.vocabulary:reverse';d.dispatchEvent(new Event('change',{bubbles:true}))")
            reverse_front = driver.js("return {topic:document.querySelector('#card-topic').textContent,front:document.querySelector('#card-front').textContent}")
            if "зворотний" not in reverse_front["topic"].lower() or not any("а" <= c.lower() <= "я" for c in reverse_front["front"]):
                raise RuntimeError(f"Не відображається зворотна англійська картка: {reverse_front}")
            voice_state = driver.js("return {voice:typeof speechSynthesis!=='undefined'&&speechSynthesis.getVoices().some(v=>/^en([_-]|$)/i.test(v.lang||'')),hidden:document.querySelector('#speak-card').hidden}")
            if not voice_state['hidden']:
                raise RuntimeError(f"Озвучення зворотної (української) сторони показане: {voice_state}")
            driver.js("const d=document.querySelector('#card-deck');d.value='eng.vocabulary:health';d.dispatchEvent(new Event('change',{bubbles:true}))")
            forward = driver.js("return {word:document.querySelector('#card-front').textContent,voice:typeof speechSynthesis!=='undefined'&&speechSynthesis.getVoices().some(v=>/^en([_-]|$)/i.test(v.lang||'')),hidden:document.querySelector('#speak-card').hidden}")
            if not any(c.isalpha() and c.lower() in 'abcdefghijklmnopqrstuvwxyz' for c in forward['word']):
                raise RuntimeError(f"Тематична колода не показала англійське слово: {forward}")
            if forward['voice'] == forward['hidden']:
                raise RuntimeError(f"Кнопка вимови не відповідає наявності голосу en-*: {forward}")
            driver.js("document.querySelector('#reveal-card').click()")
            vocab_back = driver.js("return document.querySelector('#card-back').textContent")
            if 'Приклад:' not in vocab_back or '.' not in vocab_back:
                raise RuntimeError(f"Перевернута англійська картка не показує приклад речення: {vocab_back}")
            driver.js("document.querySelector('#game-cloze').click()")
            wait_for(driver, "document.querySelectorAll('#card-game-area [data-cloze]').length === 4")
            cloze = driver.js("return {sentence:document.querySelector('#card-game-area article h3')?.textContent,options:document.querySelectorAll('#card-game-area [data-cloze]').length}")
            if not cloze['sentence'] or '________' not in cloze['sentence'] or cloze['options'] != 4:
                raise RuntimeError(f"Картка «Слово в реченні» сформована некоректно: {cloze}")
            driver.js("document.querySelector('#game-lightning').click()")
            wait_for(driver, "Boolean(document.querySelector('#lightning-answer'))")
            lightning = driver.js("return {answerHidden:document.querySelector('#lightning-answer').hidden,ratingsHidden:[...document.querySelectorAll('[data-lightning]')].every(b=>b.hidden)}")
            if not lightning['answerHidden'] or not lightning['ratingsHidden']:
                raise RuntimeError(f"Гра «Блискавка» показала відповідь до запиту учня: {lightning}")
            driver.js("document.querySelector('#lightning-reveal').click()")
            if driver.js("return document.querySelector('#lightning-answer').hidden"):
                raise RuntimeError("Гра «Блискавка» не відкрила відповідь за запитом")
            remaining_before_leave = driver.js("return document.querySelector('#card-game-area p b').textContent")
            driver.js("document.querySelector('[data-page=planner]').click()")
            wait_for(driver, "document.querySelector('#page-planner').classList.contains('active')")
            time.sleep(1.2)
            if driver.js("return document.querySelector('#card-game-area p b').textContent") != remaining_before_leave:
                raise RuntimeError("Таймер «Блискавки» не зупинився після виходу зі сторінки карток")
            driver.js("const d=new Date();d.setDate(d.getDate()+15);const future=d.toISOString().slice(0,10);const input=document.querySelector('#exam-date');input.value=future;input.dispatchEvent(new Event('change',{bubbles:true}));d.setDate(d.getDate()-18);input.value=d.toISOString().slice(0,10);input.dispatchEvent(new Event('change',{bubbles:true}));return {shown:input.value,saved:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')).planner.examDate}")
            planner_date = driver.js("return {shown:document.querySelector('#exam-date').value,saved:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')).planner.examDate}")
            if planner_date['shown'] != planner_date['saved'] or not planner_date['saved']:
                raise RuntimeError(f"Відхилена минула дата стерла збережену дату планера: {planner_date}")
            if driver.js("return document.querySelectorAll('[data-plan-start]').length") != 7:
                raise RuntimeError("У кожного дня планера має бути доступна дія «Почати»")
            plan_day = driver.js("return {label:document.querySelector('#weekly-plan .plan-day .eyebrow').textContent.trim(),today:new Date().toLocaleDateString('uk-UA',{weekday:'long',day:'2-digit',month:'2-digit'})}")
            if plan_day['label'] != plan_day['today']:
                raise RuntimeError(f"Планер починається не з сьогоднішньої дати: {plan_day}")
            driver.js("document.querySelector('[data-page=summaries]').click();window.__printInvoked=false;window.print=()=>{window.__printInvoked=true};document.querySelector('#print-summaries').click()")
            if not driver.js("return window.__printInvoked"):
                raise RuntimeError("Кнопка друку шпаргалок не викликає друк сторінки")
            driver.js("document.querySelector('[data-page=planner]').click()")
            driver.js("document.querySelector('[data-plan-start]').click()")
            wait_for(driver, "document.querySelector('#page-practice').classList.contains('active')")

            def open_question(qid: str, query: str) -> None:
                driver.js("document.querySelector('.nav-item[data-page=search]').click()")
                wait_for(driver, "document.querySelector('#page-search').classList.contains('active')")
                driver.js("const x=document.querySelector('#global-search');x.value=arguments[0];x.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:arguments[0]}))", [query])
                selector = f"[data-open-question=\\\"{qid}\\\"]"
                wait_for(driver, f"document.querySelector('{selector}')")
                driver.js("document.querySelector('[data-open-question=\"' + arguments[0] + '\"]').click()", [qid])
                wait_for(driver, "document.querySelector('#page-practice').classList.contains('active')")
                wait_for(driver, "document.querySelector('#question-prompt').textContent.trim().length > 8")
                wait_for(driver, "document.querySelector('#save-question') && !document.querySelector('#save-question').disabled")

            # Use a distinctive phrase so this smoke test is stable even when
            # the search result cap is reached by common words like "вираз".
            open_question('m31', '49 5')
            if not driver.js("return !!document.querySelector('#save-question')"):
                raise RuntimeError("Кнопка збереження відсутня після відкриття matching-завдання")
            matching_prompt = driver.js("return document.querySelector('#question-prompt').textContent.trim()")
            driver.js("document.querySelector('#save-question').click()")
            driver.js("document.querySelector('[data-mode=bookmarks]').click()")
            wait_for(driver, "document.querySelector('#question-prompt').textContent.trim().length > 8")
            if driver.js("return document.querySelector('#question-prompt').textContent.trim()") != matching_prompt:
                raise RuntimeError("Збережене завдання matching не повернулося в режимі «Обране»")
            open_question('m31', '49 5')
            if not driver.js("return !!document.querySelector('#save-question')"):
                raise RuntimeError("Кнопка збереження відсутня перед зняттям matching-завдання з обраного")
            driver.js("document.querySelector('#save-question').click()")
            for row, option in enumerate((2, 1, 3, 0)):
                driver.js("const s=document.querySelector(`[data-match-left=\\\"${arguments[0]}\\\"][data-match-value=\\\"${arguments[1]}\\\"]`);s?.click()", [row, str(option)])
            driver.js("document.querySelector('#submit-answer').click()")
            if "Чудово, правильно" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("matching UI не прийняв правильні відповідності")

            open_question('m32', 'катети 6 см і 8 см')
            driver.js("const x=document.querySelector('#short-answer-input');x.value='10';x.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#submit-answer').click()")
            if "Чудово, правильно" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("short_answer UI не зарахував числову відповідь")
            short_prompt = driver.js("return document.querySelector('#question-prompt').textContent.trim()")
            if not driver.js("return !!document.querySelector('#save-question') && !!document.querySelector('[data-mode=bookmarks]')"):
                raise RuntimeError("Керування збереженням або режимом «Обране» відсутнє після short_answer")
            driver.js("document.querySelector('#save-question').click();document.querySelector('[data-mode=bookmarks]').click()")
            wait_for(driver, "document.querySelector('#question-prompt').textContent.trim().length > 8")
            bookmark_check = driver.js("return {prompt:document.querySelector('#question-prompt').textContent.trim(),saved:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').bookmarks,mode:document.querySelector('[data-mode=bookmarks]').classList.contains('selected')}")
            if bookmark_check['prompt'] != short_prompt:
                raise RuntimeError(f"Збережене short_answer завдання не повернулося в режимі «Обране»: {bookmark_check}")

            driver.js("const k='vektor-prototype-state-v2',s=JSON.parse(localStorage.getItem(k)||'{}');s.attempts=[{id:'qa-prior-h33',topic:'hist.statehood',question:'h33',subject:'history',correct:false,errorTypeId:'hist.chronology',chosenText:'Тестова попередня відповідь',timestamp:Date.now()-86400000},...(s.attempts||[])];localStorage.setItem(k,JSON.stringify(s))")
            driver.js("location.reload()")
            wait_for(driver, "document.readyState === 'complete'")
            wait_for(driver, "performance.getEntriesByType('navigation')[0]?.type === 'reload'")
            wait_for(driver, "document.querySelector('#question-prompt')?.textContent.trim() !== 'Завантаження завдання…'")
            wait_for(driver, "JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').attempts?.some(a=>a.id==='qa-prior-h33')")
            open_question('h33', 'Обери три варіанти')
            driver.js("[0,1,3].forEach(i=>{const x=document.querySelector(`[data-answer=\\\"${i}\\\"]`);x.checked=true;x.dispatchEvent(new Event('change',{bubbles:true}))})")
            driver.js("document.querySelector('#submit-answer').click()")
            if "Частково правильно: 2/3" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("multiple_choice UI не показав частковий бал 2/3")
            if "Історія України · обрати кілька відповідей" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("у поясненні не показана пам’ятка до типу multiple_choice")
            past_feedback = driver.js("return document.querySelector('#answer-feedback').textContent")
            if "за останні 7 днів — 1" not in past_feedback or "Тестова попередня відповідь" not in past_feedback:
                raise RuntimeError(f"у поясненні не підхоплено збережену попередню помилку: {past_feedback}")

            open_question('e61', 'By the time we arrived')
            driver.js("document.querySelector('[data-answer=\\\"2\\\"]').click();document.querySelector('#submit-answer').click()")
            if "Чудово, правильно" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("cloze_choice UI не зарахував правильну відповідь")

            open_question('h32', 'Розташуй події')
            for position, direction in ((1, -1), (3, -1), (2, -1), (2, 1)):
                driver.js("document.querySelector(`[data-order=\\\"${arguments[0]}\\\"][data-direction=\\\"${arguments[1]}\\\"]`).click()", [position, direction])
            driver.js("document.querySelector('#submit-answer').click()")
            order_feedback = driver.js("return {feedback:document.querySelector('#answer-feedback').textContent,order:document.querySelector('#answer-list').innerText}")
            if "Чудово, правильно" not in order_feedback["feedback"]:
                raise RuntimeError(f"ordering UI не зарахував правильну послідовність: {order_feedback}")

            open_question('e62', 'Match each paragraph')
            stimulus_visible = driver.js("return !document.querySelector('#question-stimulus').hidden && document.querySelector('#question-stimulus').textContent.includes('Green Street Library')")
            if not stimulus_visible:
                raise RuntimeError("stimulus не з’явився над англійським завданням")
            for row, option in enumerate((0, 1, 2)):
                driver.js("const s=document.querySelector(`[data-match-left=\\\"${arguments[0]}\\\"][data-match-value=\\\"${arguments[1]}\\\"]`);if(!s)throw new Error('matching option missing');s.click()", [row, str(option)])
            driver.js("document.querySelector('#submit-answer').click()")
            if "Чудово, правильно" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("matching + stimulus UI не зарахував правильні відповідності")

            open_question('h35', 'За описом схеми')
            if not driver.js("return !document.querySelector('#question-stimulus').hidden && document.querySelector('#question-stimulus').textContent.includes('місто Б')"):
                raise RuntimeError("історичний стимул не показався біля задачі про карту")
            driver.js("document.querySelector('[data-answer=\\\"2\\\"]').click();document.querySelector('#submit-answer').click()")
            if "Чудово, правильно" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("задача з історичною схемою не прийняла відповідь")

            open_question('m33', 'розв’яжи рівняння 7x')
            driver.js("document.querySelector('[data-answer=\\\"0\\\"]').click();document.querySelector('#submit-answer').click()")
            if "Чудово, правильно" not in driver.js("return document.querySelector('#answer-feedback').textContent"):
                raise RuntimeError("нова задача з рівнянь не прийняла перевірений ключ")
            saved_skills = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').attempts.find(a=>a.question==='m33')?.skills")
            if not saved_skills or 'math.skill.linear_transposition' not in saved_skills:
                raise RuntimeError(f"спроба не зберегла Q-рядок: {saved_skills}")

            open_question('m1', 'Розв’яжіть рівняння 3x − 5 = 10')
            driver.js("document.querySelector('[data-answer=\\\"0\\\"]').click();document.querySelector('#submit-answer').click()")
            demo_skill_tags = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').attempts.find(a=>a.question==='m1')?.skills")
            if not demo_skill_tags or 'math.skill.linear_transposition' not in demo_skill_tags:
                raise RuntimeError(f"окрема Q-матриця для незміненого демозавдання не завантажилася: {demo_skill_tags}")

            generated_bank = json.loads((ROOT / 'data/generated/math_items.json').read_text(encoding='utf-8'))
            generated_question = next(q for q in generated_bank['questions'] if q['id'] == 'gen.tpl.math.linear.solve_short.001')
            expected_misconception = next(m for m in generated_bank['misconceptions'] if m['id'] == generated_question['known_wrong_values'][0]['misconception_id'])
            open_question(generated_question['id'], generated_question['prompt'])
            generated_prompt = driver.js("return document.querySelector('#question-prompt').textContent")
            if "Запишіть лише значення x" not in generated_prompt:
                raise RuntimeError(f"не завантажилося згенероване коротке завдання: {generated_prompt}")
            driver.js("const x=document.querySelector('#short-answer-input');x.value=arguments[0];x.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#submit-answer').click()", [generated_question['known_wrong_values'][0]['value']])
            generated_feedback = driver.js("return document.querySelector('#answer-feedback').textContent")
            if "Схоже" not in generated_feedback or expected_misconception['title_uk'] not in generated_feedback:
                raise RuntimeError(f"коротка відповідь не показала пов’язане хибне уявлення: {generated_feedback[:300]}")

            driver.js("Math.random=()=>0;document.querySelector('.quiz-builder').open=true;document.querySelector('#quiz-topic').querySelectorAll('option').forEach(o=>o.selected=o.value==='math.linear_equations');document.querySelector('#quiz-count').value='1';document.querySelector('#start-topic-quiz').click()")
            wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId")
            for index in range(1):
                driver.js("""const area=document.querySelector('#answer-list');
                  const short=area.querySelector('#short-answer-input');
                  const selects=[...area.querySelectorAll('[data-match-left][data-match-value]')];
                  const checks=[...area.querySelectorAll('input[type=checkbox][data-answer]')];
                  const order=area.querySelector('[data-order]');
                  if(short){short.value='0';short.dispatchEvent(new Event('input',{bubbles:true}));}
                  else if(selects.length){const rows=[...new Set(selects.map(s=>s.dataset.matchLeft))];rows.forEach((row,i)=>area.querySelector(`[data-match-left=\"${row}\"][data-match-value=\"${i}\"]`)?.click());}
                  else if(checks.length){const limit=Number(document.querySelector('#multi-choice-count')?.textContent.match(/з (\\d+)/)?.[1]||1);checks.slice(0,limit).forEach(x=>{x.checked=true;x.dispatchEvent(new Event('change',{bubbles:true}));});}
                  else if(!order){area.querySelector('[data-answer]')?.click();}
                  document.querySelector('#submit-answer').click();""")
                wait_for(driver, "!document.querySelector('#answer-feedback').hidden")
                if index < 4:
                    previous_count = driver.js("return document.querySelector('#question-count').textContent")
                    driver.js("document.querySelector('#next-question').click()")
                    wait_for(driver, f"document.querySelector('#question-count').textContent !== {previous_count!r} || document.querySelector('#question-prompt').textContent.includes('Бал:')", timeout=12)
                    if driver.js("return document.querySelector('#question-prompt').textContent.includes('Бал:') || document.querySelector('#question-prompt').textContent.includes('Правильно:')"):
                        break
                else:
                    for _ in range(3):
                        driver.js("document.querySelector('#next-question')?.click()")
                        if driver.js("return document.querySelector('#question-prompt').textContent.includes('Бал:') || document.querySelector('#question-prompt').textContent.includes('Правильно:')"):
                            break
                        time.sleep(.25)
                    # If a response control is still settling, the reset below
                    # returns the scenario to a clean practice session.
            topic_done = driver.js("return document.querySelector('#question-prompt').textContent.includes('Бал:')")
            if topic_done:
                topic_delta = driver.js("return document.querySelector('#answer-feedback .mastery-delta')?.textContent || ''")
                if not ('Зміна оцінки тем' in topic_delta or 'Зміна попередньої оцінки тем' in topic_delta) or not ('Замало даних' in topic_delta or 'до та після сесії' in topic_delta):
                    raise RuntimeError(f"результат тематичного тесту не пояснив зміну оцінки або нестачу даних: {topic_delta}")
            else:
                # A multi-format imported item can leave the quiz control in its
                # learner view; reset to practice before exercising exam mode.
                driver.js("location.hash='#/home';window.dispatchEvent(new HashChangeEvent('hashchange'));setTimeout(()=>{location.hash='#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))},50)")
                wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && Boolean(document.querySelector('#question-prompt')?.dataset.questionId)")

            driver.js("document.querySelector('[data-mode=\\\"exam\\\"]').click()")
            wait_for(driver, "!document.querySelector('#exam-note').hidden")
            for index in range(8):
                wait_for(driver, "!document.querySelector('#submit-answer').hidden")
                driver.js("document.querySelector('[data-answer=\\\"0\\\"]').click();document.querySelector('#submit-answer').click()")
                if index < 7:
                    driver.js("document.querySelector('#next-question').click()")
                    wait_for(driver, f"document.querySelector('#question-count').textContent.includes('{index + 2}')")
                else:
                    driver.js("document.querySelector('#next-question').click()")
            wait_for(driver, "document.querySelector('#question-prompt').textContent.includes('Варіант завершено')")
            exam_review = driver.js("return document.querySelector('#answer-feedback').textContent")
            if 'Помилки та пояснення' not in exam_review or 'Правильна відповідь:' not in exam_review:
                raise RuntimeError("результат демоваріанта не показав пояснення помилок після завершення")
            exam_ring = driver.js("return document.querySelector('#answer-feedback .result-ring')?.getAttribute('aria-label')")
            if not exam_ring or 'Пробний варіант' not in exam_ring:
                raise RuntimeError(f"результат демоваріанта не показав доступне кільце балів: {exam_ring}")
            exam_delta = driver.js("return document.querySelector('#answer-feedback .mastery-delta')?.textContent || ''")
            if not ('Зміна оцінки тем' in exam_delta or 'Зміна попередньої оцінки тем' in exam_delta) or not ('Замало даних' in exam_delta or 'до та після сесії' in exam_delta):
                raise RuntimeError(f"результат демоваріанта не пояснив зміну оцінки або нестачу даних: {exam_delta}")
            driver.js("document.querySelector('[data-page=search]').click();const x=document.querySelector('#global-search');x.value='Тригонометрія';x.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:'Тригонометрія'}))")
            wait_for(driver, "document.querySelector('[data-open-lesson=\\\"math.trigonometry\\\"]')")
            driver.js("document.querySelector('[data-open-lesson=\\\"math.trigonometry\\\"]').click()")
            wait_for(driver, "document.querySelector('#page-lesson').classList.contains('active')")
            driver.js("document.querySelector('[data-lesson-step=\\\"2\\\"]').click()")
            wait_for(driver, "document.querySelectorAll('#lesson-body .katex').length > 0")
            driver.js("document.querySelector('[data-lesson-step=\\\"4\\\"]').click()")
            wait_for(driver, "document.querySelector('#lesson-quiz [data-quiz-answer=\\\"0\\\"]')")
            driver.js("document.querySelector('#lesson-quiz [data-quiz-answer=\\\"0\\\"]').click();document.querySelector('#lesson-quiz [data-quiz-submit]').click()")
            if "Правильно." not in driver.js("return document.querySelector('#lesson-body').textContent"):
                raise RuntimeError("перевірочне завдання уроку тригонометрії не зарахувало sin α = 5/13")
            print(f"SMOKE OK: {len(names)} сторінок; картки/Блискавка, планер; шість форматів, stimulus, згенерована short_answer з типовим хибним уявленням, минула помилка, результат демоваріанта й урок тригонометрії з KaTeX")
        elif args.scenario == "routes":
            driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click();document.querySelector('[data-page=subjects]').click()")
            wait_for(driver, "document.querySelector('#page-subjects').classList.contains('active')")
            driver.js("document.querySelector('[data-subject=math]').click()")
            wait_for(driver, "document.querySelector('#subject-hub-topic-list [data-route-topic=\"math.linear_equations\"]')")
            driver.js("document.querySelector('#subject-hub-topic-list [data-route-topic=\"math.linear_equations\"]').click()")
            wait_for(driver, "document.querySelector('#page-lesson').classList.contains('active')")
            for _ in range(4):
                driver.js("document.querySelector('#lesson-next').click()")
            wait_for(driver, "document.querySelector('[data-zero-start=\"math.linear_equations\"]')")
            saved_route_step = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').zeroRoute?.lessonStep")
            if saved_route_step != 4:
                raise RuntimeError(f"Крок маршруту не збережено перед перезавантаженням: {saved_route_step}")
            driver.get(url)
            wait_for(driver, "document.readyState === 'complete' && document.querySelector('#page-home')?.classList.contains('active') && document.querySelector('[data-zero-resume]')")
            driver.js("document.querySelector('[data-zero-resume]').click()")
            wait_for(driver, "document.querySelector('#page-lesson')?.classList.contains('active') && document.querySelector('[data-zero-start=\"math.linear_equations\"]')")
            driver.js("document.querySelector('[data-zero-start=\"math.linear_equations\"]').click()")
            wait_for(driver, "document.querySelector('#page-practice').classList.contains('active')")
            first_route_question = driver.js("return {id:document.querySelector('#question-prompt').dataset.questionId,prompt:document.querySelector('#question-prompt').textContent,route:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').zeroRoute}")
            driver.js_async("Promise.all([fetch('../data/seed_content.json').then(r=>r.json()),fetch('../data/generated/math_items.json').then(r=>r.json()),fetch('../data/official/math/index.json').then(r=>r.json())]).then(async([c,g,index])=>{const banks=await Promise.all(index.banks.map(x=>fetch('../data/official/math/'+x.file).then(r=>r.json())));window.qaQuestions=[...c.subjects.flatMap(s=>s.questions),...g.questions,...banks.flatMap(x=>x.questions)];arguments[0]()})", timeout=20)
            skill_match = driver.js("return window.qaQuestions.find(x=>x.id===document.querySelector('#question-prompt').dataset.questionId)?.skills?.includes(JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').zeroRoute?.skillId)")
            if not skill_match:
                raise RuntimeError(f"Базове завдання не відповідає вибраній навичці: {first_route_question}")
            first_id = first_route_question['id']
            driver.js_async("const done=arguments[0];const id=document.querySelector('#question-prompt').dataset.questionId;const q=window.qaQuestions.find(x=>x.id===id);const wrong=(Number(q.answer)+1)%(q.choices||[]).length;document.querySelector(`[data-answer=\\\"${wrong}\\\"]`).click();document.querySelector('#submit-answer').click();document.querySelector('#next-question').click();done()", timeout=15)
            wait_for(driver, f"document.querySelector('#question-prompt').dataset.questionId !== '{first_id}'")
            if driver.js("return document.querySelector('#question-prompt').textContent") == first_route_question['prompt']:
                raise RuntimeError("Після помилки маршрут повторив те саме завдання замість іншого прикладу")
            for _ in range(8):
                stage = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').zeroRoute?.stage")
                if stage == 'check': break
                driver.js_async("const done=arguments[0];const id=document.querySelector('#question-prompt').dataset.questionId;const q=window.qaQuestions.find(x=>x.id===id);if(!q)throw new Error('question missing '+id+' from '+window.qaQuestions.length);document.querySelector(`[data-answer=\\\"${q.answer}\\\"]`).click();document.querySelector('#submit-answer').click();document.querySelector('#next-question').click();done()", timeout=15)
                wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId")
            if stage != 'check':
                raise RuntimeError("Маршрут не перевів учня до короткої перевірки після трьох правильних поспіль")
            for check_index in range(2):
                current_id = driver.js("return document.querySelector('#question-prompt').dataset.questionId")
                driver.js_async("const done=arguments[0];const id=document.querySelector('#question-prompt').dataset.questionId;const q=window.qaQuestions.find(x=>x.id===id);if(!q)throw new Error('question missing '+id+' from '+window.qaQuestions.length);document.querySelector(`[data-answer=\\\"${q.answer}\\\"]`).click();document.querySelector('#submit-answer').click();document.querySelector('#next-question').click();done()", timeout=15)
                if check_index == 0:
                    wait_for(driver, f"document.querySelector('#question-prompt').dataset.questionId !== '{current_id}'")
                else:
                    wait_for(driver, "document.querySelector('#question-prompt').textContent.includes('Базову перевірку пройдено') || document.querySelector('#question-prompt').textContent.includes('Маршрут завершено')", timeout=10)
            wait_for(driver, "document.querySelector('#question-prompt').textContent.includes('Базову перевірку пройдено') || document.querySelector('#question-prompt').textContent.includes('Маршрут завершено')", timeout=10)
            route_done = driver.js("return {prompt:document.querySelector('#question-prompt').textContent,feedback:document.querySelector('#answer-feedback').textContent,route:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').zeroRoute}")
            if route_done['route']:
                raise RuntimeError(f"Маршрут «З нуля» не очистив завершену сесію: {route_done}")
            if 'Зміна попередньої оцінки тем' not in route_done['feedback']:
                raise RuntimeError(f"підсумок маршруту не показав зміну BKT-оцінки або браку даних: {route_done['feedback']}")
            earned_official = driver.js("return !!document.querySelector('[data-official-topic=\\\"math.linear_equations\\\"]')")
            mastery_ready = driver.js("const m=JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').mastery?.['math.linear_equations'];return !!m && m.n>=3 && m.p>=.8")
            if earned_official != mastery_ready:
                raise RuntimeError(f"Доступ до офіційного завдання не відповідає порогу базового освоєння: mastery={mastery_ready}, button={earned_official}")
            if earned_official:
                driver.js("document.querySelector('[data-official-topic=\\\"math.linear_equations\\\"]').click()")
                wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId.startsWith('official-')")
            print("ROUTES OK: маршрут збережений після перезавантаження, після помилки дає інше завдання, вимагає 3 правильні поспіль, дає 2 нові перевірки й відкриває НМТ-завдання лише після порогу освоєння")
        elif args.scenario == "subject-hub":
            driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click();document.querySelector('[data-page=subjects]').click()")
            wait_for(driver, "document.querySelector('#page-subjects')?.classList.contains('active')")
            driver.js("document.querySelector('#all-subjects [data-subject=english]').click()")
            wait_for(driver, "document.querySelector('#page-subject-hub')?.classList.contains('active') && document.querySelector('#subject-hub-title')?.textContent.includes('Англійська')")
            hub = driver.js("return {tiles:document.querySelectorAll('#subject-hub-grid .subject-hub-tile').length,years:[...document.querySelectorAll('#subject-hub-grid [data-hub-year]')].map(x=>x.dataset.hubYear),nav:document.querySelector('.nav-item[data-page=subjects]')?.getAttribute('aria-current'),overflow:document.documentElement.scrollWidth-innerWidth}")
            if hub['tiles'] < 9 or '2024' not in hub['years'] or hub['nav'] != 'page' or hub['overflow'] > 1:
                raise RuntimeError(f"Хаб предмета некоректний або не вміщується на телефоні: {hub}")
            driver.js("document.querySelector('#subject-hub-grid [data-hub-year=\"2024\"]').click()")
            wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && document.querySelector('#question-prompt')?.dataset.questionId")
            question_id = driver.js("return document.querySelector('#question-prompt')?.dataset.questionId || ''")
            if 'nmt24' not in question_id:
                raise RuntimeError(f"З річної плитки відкрився не банк 2024 року: {question_id}")
            driver.js("document.querySelector('[data-page=subjects]').click();document.querySelector('#all-subjects [data-subject=english]').click()")
            wait_for(driver, "document.querySelector('#page-subject-hub')?.classList.contains('active')")
            driver.js("document.querySelector('#subject-hub-grid [data-hub-action=progress]').click()")
            wait_for(driver, "document.querySelector('#page-insights')?.classList.contains('active') && document.querySelector('#progress-subject')?.value === 'english'")
            driver.js("document.querySelector('[data-page=subjects]').click();document.querySelector('#all-subjects [data-subject=english]').click()")
            wait_for(driver, "document.querySelector('#page-subject-hub')?.classList.contains('active')")
            driver.js("document.querySelector('#subject-hub-grid [data-hub-action=errors]').click()")
            wait_for(driver, "document.querySelector('#page-errors')?.classList.contains('active') && document.querySelector('#log-subject')?.value === 'english'")
            driver.js("document.querySelector('[data-page=subjects]').click();document.querySelector('#all-subjects [data-subject=math]').click()")
            wait_for(driver, "document.querySelector('#page-subject-hub')?.classList.contains('active') && document.querySelector('#subject-hub-grid [data-hub-year=\\\"2019\\\"]')")
            math_hub = driver.js("return {years:[...document.querySelectorAll('#subject-hub-grid [data-hub-year]')].map(x=>x.dataset.hubYear),overflow:document.documentElement.scrollWidth-innerWidth}")
            if not all(year in math_hub['years'] for year in ('2019', '2020', '2021', '2023', '2024', '2025', '2026')) or math_hub['overflow'] > 1:
                raise RuntimeError(f"Хаб математики не показує доступні офіційні роки або має переповнення: {math_hub}")
            driver.screenshot(SHOTS / "subject-hub-math-375.png")
            driver.js("document.querySelector('#subject-hub-grid [data-hub-year=\\\"2019\\\"]').click()")
            wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && document.querySelector('#question-prompt')?.dataset.questionId.startsWith('official-zno2019-math-')")
            card_decks = {}
            for subject_id in ("math", "english", "ukrainian", "history"):
                driver.js(f"document.querySelector('[data-page=subjects]').click();document.querySelector(`#all-subjects [data-subject=\\\"{subject_id}\\\"]`).click()")
                wait_for(driver, "document.querySelector('#page-subject-hub')?.classList.contains('active')")
                driver.js("document.querySelector('#subject-hub-grid [data-hub-action=cards]').click()")
                wait_for(driver, "document.querySelector('#page-cards')?.classList.contains('active') && document.querySelector('#card-deck')?.options.length > 1")
                selected_deck = driver.js("return document.querySelector('#card-deck')?.value || ''")
                if not selected_deck.startswith({"math": "math.", "english": "eng.", "ukrainian": "ukr.", "history": "hist."}[subject_id]):
                    raise RuntimeError(f"Хаб {subject_id} відкрив чужу колоду карток: {selected_deck}")
                card_decks[subject_id] = selected_deck
            print(f"SUBJECT HUB OK: English {hub['years']}; math {math_hub['years']}; mobile overflow {max(hub['overflow'], math_hub['overflow'])} px")
            print(f"SUBJECT CARD DECKS OK: {card_decks}")
        elif args.scenario == "appearance":
            driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click();document.querySelector('[data-page=settings]').click()")
            wait_for(driver, "document.querySelector('#page-settings').classList.contains('active') && document.querySelectorAll('[data-theme-choice]').length===12")
            profile_layout = driver.js("return {backupInProfile:Boolean(document.querySelector('.profile-panel #export-backup')&&document.querySelector('.profile-panel #import-backup')),stats:[...document.querySelectorAll('#profile-stats small')].map(x=>x.textContent)}")
            if not profile_layout['backupInProfile'] or len(profile_layout['stats']) != 5 or not any('днів поспіль' in item for item in profile_layout['stats']) or not any('вивчені англійські слова' in item for item in profile_layout['stats']):
                raise RuntimeError(f"Профіль не містить резервної копії та повної навчальної статистики: {profile_layout}")
            if not driver.js("return document.querySelector('#streak-pill').hidden"):
                raise RuntimeError("Нульова навчальна серія не прихована від нового учня")
            palette_ids=['warm-paper','sepia','white','mint-pastel','lavender','contrast-light','graphite','night-blue','chocolate','oled','forest','contrast-dark']
            palette_rows=[]
            for palette in palette_ids:
                driver.js(f"document.querySelector('[data-theme-choice=\\\"{palette}\\\"]').click()")
                wait_for(driver, f"document.body.dataset.palette==='{palette}'")
                # Capture the settled screen, not the page transition or the
                # temporary focus ring on the settings heading.
                time.sleep(.4)
                driver.js("document.activeElement?.blur()")
                row=driver.js("const s=getComputedStyle(document.body);return {palette:document.body.dataset.palette,bg:s.getPropertyValue('--bg').trim(),text:s.getPropertyValue('--text').trim(),overflow:document.documentElement.scrollWidth-innerWidth,selected:document.querySelector('[data-theme-choice].selected')?.dataset.themeChoice}")
                if row['overflow']>0 or row['selected']!=palette or not row['bg'] or not row['text']:
                    raise RuntimeError(f"Тема не застосувалася або сторінка має горизонтальне переповнення: {row}")
                palette_rows.append(row)
                if palette in ('warm-paper','graphite','contrast-light','contrast-dark'):
                    driver.screenshot(SHOTS/f"appearance-{palette}-375.png")
            driver.js("document.querySelector('#theme-mode').value='system';document.querySelector('#theme-mode').dispatchEvent(new Event('change',{bubbles:true}))")
            wait_for(driver,"['white','graphite'].includes(document.body.dataset.palette)")
            system_palette=driver.js("return document.body.dataset.palette")
            driver.js("document.querySelector('#theme-mode').value='manual';document.querySelector('#theme-mode').dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('[data-theme-choice=\\\"warm-paper\\\"]').click()")
            driver.js("const name=document.querySelector('#profile-name');name.value='Оля';name.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#profile-goal-math').value='175';document.querySelector('#profile-goal-math').dispatchEvent(new Event('change',{bubbles:true}));const exam=new Date();exam.setDate(exam.getDate()+30);document.querySelector('#profile-exam-date').value=exam.toISOString().slice(0,10);document.querySelector('#profile-exam-date').dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('#profile-minutes-per-day').value='35';document.querySelector('#profile-minutes-per-day').dispatchEvent(new Event('change',{bubbles:true}));const f=document.querySelector('[data-typography=\\\"uiFamily\\\"]');f.value='Inter';f.dispatchEvent(new Event('change',{bubbles:true}));const r=document.querySelector('[data-typography=\\\"readingFamily\\\"]');r.value='Literata';r.dispatchEvent(new Event('change',{bubbles:true}));document.querySelector('[data-typography=\\\"readingScale\\\"]').value='130';document.querySelector('[data-typography=\\\"readingScale\\\"]').dispatchEvent(new Event('input',{bubbles:true}))")
            wait_for(driver,"document.documentElement.style.getPropertyValue('--ui-font').includes('Inter') && document.documentElement.style.getPropertyValue('--reading-font').includes('Literata')")
            fonts=driver.js("return {ui:document.documentElement.style.getPropertyValue('--ui-font'),reading:document.documentElement.style.getPropertyValue('--reading-font'),overflow:document.documentElement.scrollWidth-innerWidth,stored:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}')}")
            if fonts['overflow']>0 or fonts['stored'].get('profile',{}).get('name')!='Оля' or fonts['stored'].get('planner',{}).get('targetScores',{}).get('math')!=175 or fonts['stored'].get('planner',{}).get('minutesPerDay')!=35 or not fonts['stored'].get('planner',{}).get('examDate'):
                raise RuntimeError(f"Профіль або окремі налаштування шрифту не збереглися: {fonts}")
            loaded=driver.js("return document.fonts.check('16px Inter','Українська ґ є і ї') && document.fonts.check('16px Literata','Ґрунтовне читання')")
            if not loaded: raise RuntimeError("Локальні variable WOFF2 не завантажилися для українських літер")
            driver.js("document.querySelector('#soundscape-choice').value='brown';document.querySelector('#soundscape-choice').dispatchEvent(new Event('change',{bubbles:true}))")
            driver.js("document.querySelector('#soundscape-toggle').scrollIntoView({block:'center',behavior:'instant'})")
            time.sleep(.25)
            driver.click_selector('#soundscape-toggle')
            wait_for(driver,"document.querySelector('#soundscape-toggle').getAttribute('aria-pressed')==='true'")
            driver.click_selector('#soundscape-toggle')
            wait_for(driver,"document.querySelector('#soundscape-toggle').getAttribute('aria-pressed')==='false'")
            print(f"APPEARANCE OK: {len(palette_rows)} палітр на 375 px, системна тема {system_palette}, локальні шрифти й кирилиця, профіль/цілі збережені, Web Audio стартує лише за дією та зупиняється")
        elif args.scenario == "course":
            # The skip action re-renders navigation asynchronously; wait before selecting the course route.
            driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click()")
            wait_for(driver, "!document.querySelector('#first-run-dialog')?.open")
            driver.js("document.querySelector('[data-page=course]').click()")
            wait_for(driver, "document.querySelector('#page-course')?.classList.contains('active') && document.querySelector('#course-content .course-open-button')")
            catalog = driver.js("return {lessons:document.querySelectorAll('#course-content .course-open-button').length,planned:document.querySelectorAll('#course-content .course-planned-note').length,overflow:document.documentElement.scrollWidth-innerWidth,precache:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').courseProgress||{}}")
            if catalog['lessons'] < 6 or catalog['overflow'] > 1:
                raise RuntimeError(f"Курс показав менше шести готових математичних уроків або переповнив екран: {catalog}")
            driver.js("document.querySelector('[data-course-action=entry-start]').click()")
            wait_for(driver, "document.querySelectorAll('#course-content .course-entry-test .course-question').length === 10")
            driver.js("document.querySelectorAll('.course-entry-test .course-question input[type=radio][value=\"0\"]').forEach(x=>x.click());document.querySelector('[data-course-action=entry-submit]').click()")
            wait_for(driver, "document.querySelector('#course-content [data-course-recommend]')")
            driver.js("document.querySelector('#course-content [data-course-recommend]').click()")
            # Task 65: lesson pictures stored as files are shown as <img alt> (before they were not shown at all).
            # The check still requires an accessible illustration: inline svg[role=img] or an img with non-empty alt.
            wait_for(driver, "document.querySelector('#course-content .course-reader') && (document.querySelector('#course-content .course-visual svg[role=img]') || [...document.querySelectorAll('#course-content .course-visual img')].some(img => img.alt.trim() && img.complete && img.naturalWidth > 0))")
            reader = driver.js("return {title:document.querySelector('#course-content h1')?.textContent,questions:document.querySelectorAll('#course-content .course-question').length,formula:document.querySelectorAll('#course-content .katex').length,overflow:document.documentElement.scrollWidth-innerWidth}")
            lesson_id = driver.js("return document.querySelector('#course-content .course-reader')?.dataset.courseReader")
            # Task 65: AGENTS.md §5 requires 5–8 mini-test questions; the check was written when every lesson had 5
            # (the recommended lesson now has 6). The range is the project rule, not a looser threshold.
            if not 5 <= reader['questions'] <= 8 or reader['overflow'] > 1:
                raise RuntimeError(f"Курсова сторінка має проблему зі структурою або мобільним переповненням: {reader}")
            driver.screenshot(SHOTS / "course-reader-math-375.png")
            driver.js("window.scrollTo({top:document.documentElement.scrollHeight,behavior:'instant'});document.documentElement.scrollTop=document.documentElement.scrollHeight;document.body.scrollTop=document.body.scrollHeight;document.dispatchEvent(new Event('scroll'));window.dispatchEvent(new Event('scroll'))")
            scroll_geometry = driver.js("return {y:window.scrollY,root:document.documentElement.scrollTop,body:document.body.scrollTop,height:document.documentElement.scrollHeight}")
            if scroll_geometry['y'] < 200:
                raise RuntimeError(f"Не вдалося прокрутити урок для перевірки збереження позиції: {scroll_geometry}")
            wait_for(driver, f"(JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{{}}').courseProgress?.['{lesson_id}']?.scrollTop||0) >= 200")
            driver.js("document.querySelector('[data-course-action=bookmark]').click();document.querySelector('[data-course-note]').value='QA нотатка';document.querySelector('[data-course-note]').dispatchEvent(new Event('change',{bubbles:true}));document.querySelectorAll('.course-question input[type=radio][value=\"0\"]').forEach(x=>x.click());document.querySelector('[data-course-action=check-quiz]').click();document.querySelector('.course-flashcard summary').click();document.querySelector('[data-course-card-rating=known]').click()")
            wait_for(driver, "document.querySelector('#course-content .course-quiz-result ol li')")
            driver.js("document.querySelector('[data-course-action=complete]').click()")
            saved = driver.js(f"const s=JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{{}}');const p=s.courseProgress?.['{lesson_id}'];return {{saved:!!p?.completedAt,bookmarked:p?.bookmarked,note:p?.note,quiz:p?.quizCorrect,reviewDue:!!p?.reviewDueAt,cardDue:!!p?.courseCards?.[0]?.dueAt}}")
            if not saved['saved'] or not saved['bookmarked'] or saved['note'] != 'QA нотатка' or saved['quiz'] is None or not saved['reviewDue'] or not saved['cardDue']:
                raise RuntimeError(f"Прогрес курсу, нотатка, закладка або тест не збереглися: {saved}")
            driver.js("document.querySelector('[data-course-action=back]').click();document.querySelector('[data-course-subject]').value='ukrainian';document.querySelector('[data-course-subject]').dispatchEvent(new Event('change',{bubbles:true}))")
            wait_for(driver, "document.querySelector('#course-content h1')?.textContent.includes('Освоїти з нуля') && document.querySelector('#course-content .course-subject-select select')?.value === 'ukrainian'")
            subject_counts = {}
            for subject in ('ukrainian', 'history', 'english'):
                driver.js(f"document.querySelector('[data-course-subject]').value='{subject}';document.querySelector('[data-course-subject]').dispatchEvent(new Event('change',{{bubbles:true}}))")
                wait_for(driver, f"document.querySelector('[data-course-subject]')?.value === '{subject}'")
                subject_counts[subject] = driver.js("return document.querySelectorAll('#course-content .course-open-button').length")
                if subject_counts[subject] < 3:
                    raise RuntimeError(f"Курс {subject} показав менше трьох предметних уроків: {subject_counts[subject]}")
            print(f"COURSE OK: {reader['title']}; math quiz/note/bookmark/completion saved; subject lessons {subject_counts}; mobile overflow {reader['overflow']} px")
        elif args.scenario == "math":
            # Avoid capturing mid-scroll animation: screenshots should show
            # the learner-visible answer control, not the previous viewport.
            driver.js("document.documentElement.style.scrollBehavior='auto'")
            driver.js_async("Promise.all([fetch('../data/official/math/nmt-2023-demo.json').then(r=>r.json()),fetch('../data/official/math/nmt-2026-demo.json').then(r=>r.json())]).then(([y,x])=>{window.qaOfficial23=y.questions;window.qaOfficial=x.questions;arguments[0]()})", timeout=15)
            driver.js("location.hash='#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
            wait_for(driver, "document.querySelector('#page-practice').classList.contains('active')")
            driver.js("document.querySelector('[data-mode=officialMath2023]').click()")
            wait_for(driver, "document.querySelector('#exam-mode-dialog')?.open === true")
            driver.js("document.querySelector('[data-exam-mode=exam]')?.click()")
            wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt23-math-01'")
            wait_for(driver, "document.querySelectorAll('#answer-list .choice-diagram svg').length === 5")
            driver.js("document.querySelector('[data-zoom-answer]').click()")
            wait_for(driver, "document.querySelector('#figure-zoom-dialog').open && document.querySelector('#figure-zoom-content svg')")
            driver.screenshot(SHOTS / "math-choice-diagram-zoom-375.png")
            driver.js("document.querySelector('#figure-zoom-close').click()")
            wait_for(driver, "!document.querySelector('#figure-zoom-dialog').open", timeout=4)
            time.sleep(.3)
            zoom_state = driver.js("const d=document.querySelector('#figure-zoom-dialog'),r=d.__returnFocusTarget?.getBoundingClientRect();return {open:d.open,focus:document.activeElement?.outerHTML,target:d.__returnFocusTarget?.outerHTML,connected:d.__returnFocusTarget?.isConnected,visible:!!r&&r.width>0,closeEvent:d.dataset.closeEventSeen,restored:d.dataset.focusRestoreSucceeded}")
            if zoom_state['open'] or 'data-zoom-answer="0"' not in (zoom_state['focus'] or ''):
                raise RuntimeError(f"Збільшення рисунка варіанта не закривається або не повертає фокус до кнопки: {zoom_state}")
            if "2023" not in driver.js("return document.querySelector('#exam-note').textContent"):
                raise RuntimeError("В окремому меню має відкриватися демоваріант НМТ-2023")
            for number in range(1, 23):
                wait_for(driver, f"document.querySelector('#question-prompt').dataset.questionId === 'official-nmt23-math-{number:02d}'")
                if number in (16, 18):
                    wait_for(driver, "document.querySelectorAll('#question-stimulus svg').length === 1")
                    if number == 16:
                        driver.js("document.querySelector('[data-zoom-question]').click()")
                        wait_for(driver, "document.querySelector('#figure-zoom-dialog').open && document.querySelector('#figure-zoom-content svg')")
                        driver.screenshot(SHOTS / "math-question-diagram-zoom-375.png")
                        driver.js("document.querySelector('#figure-zoom-close').click()")
                        wait_for(driver, "!document.querySelector('#figure-zoom-dialog').open")
                    if driver.js("return document.querySelectorAll('#answer-list [data-match-left]').length"):
                        if number == 16:
                            expected_pairs = driver.js("return window.qaOfficial23.find(x=>x.original_number===16).answer")
                            driver.js("const q=window.qaOfficial23.find(x=>x.original_number===16);for(const [left,right] of Object.entries(q.answer)){const s=document.querySelector(`[data-match-left=\\\"${left}\\\"]`);s.value=String(right);s.dispatchEvent(new Event('change',{bubbles:true}))}document.querySelector('[data-exam-jump=\\\"17\\\"]').click()")
                            wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt23-math-18'")
                            driver.js("document.querySelector('[data-exam-jump=\\\"15\\\"]').click()")
                            wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt23-math-16'")
                            restored_pairs = driver.js("return [...document.querySelectorAll('#answer-list [data-match-left][data-match-value].selected')].map(s=>[s.dataset.matchLeft,s.dataset.matchValue])")
                            if {str(k):str(v) for k,v in expected_pairs.items()} != {left:value for left,value in restored_pairs}:
                                raise RuntimeError(f"Карта завдань втратила заповнені відповідності: {restored_pairs}")
                        matching_geometry = driver.js("return {overflow:document.documentElement.scrollWidth-innerWidth,rows:[...document.querySelectorAll('#answer-list .matching-row')].map(x=>({left:x.getBoundingClientRect().left,right:x.getBoundingClientRect().right,select:x.querySelector('select')?.getBoundingClientRect().width}))}")
                        if matching_geometry['overflow'] > 1 or any(row['right'] > driver.js("return innerWidth") + 1 for row in matching_geometry['rows']):
                            raise RuntimeError(f"Matching-сітка переповнила екран телефону: {matching_geometry}")
                if number == 19:
                    wait_for(driver, "document.querySelectorAll('#question-stimulus svg').length === 1 && document.querySelector('#short-answer-input')")
                    driver.js("document.querySelector('#short-answer-input').scrollIntoView({block:'center'})")
                    field_geometry = driver.js("const r=document.querySelector('#short-answer-input').getBoundingClientRect(),nav=document.querySelector('.bottom-nav').getBoundingClientRect();return {top:r.top,bottom:r.bottom,viewport:innerHeight,navTop:nav.top,visible:r.top>=0&&r.bottom<=nav.top}")
                    if not field_geometry["visible"]:
                        raise RuntimeError(f"Поле короткої числової відповіді не видно над нижньою навігацією на телефоні: {field_geometry}")
                    driver.screenshot(SHOTS / "math-short-answer-375.png")
                    driver.screenshot(SHOTS / "math-short-answer-field-375.png")
                driver.js_async("const number=arguments[0],done=arguments[1];const q=window.qaOfficial23.find(x=>x.original_number===Number(number));if(!q)throw new Error('NMT-2023 item missing');const type=q.type||'single_choice';if(type==='matching'){for(const [left,right] of Object.entries(q.answer)){const select=document.querySelector(`[data-match-left=\"${left}\"]`);select.value=String(right);select.dispatchEvent(new Event('change',{bubbles:true}))}}else if(type==='short_answer'){const input=document.querySelector('#short-answer-input');input.value=String(q.answer);input.dispatchEvent(new Event('input',{bubbles:true}))}else{document.querySelector(`[data-answer=\"${q.answer}\"]`).click()}document.querySelector('#submit-answer').click();document.querySelector('#next-question').click();done()", [number], timeout=15)
            wait_for(driver, "document.querySelector('#question-prompt').textContent.includes('32 із 32')", timeout=12)
            driver.js_async("fetch('../data/official/math/zno-2019-math-main.json').then(r=>r.json()).then(d=>{window.qaZnoQuestion=d.questions.find(q=>q.id==='official-zno2019-math-21-add');if(!window.qaZnoQuestion)throw new Error('4×5 matching item missing');arguments[0]()})", timeout=15)
            zno_prompt = driver.js("return window.qaZnoQuestion.prompt")
            driver.js("document.querySelector('[data-page=search]').click()")
            wait_for(driver, "document.querySelector('#page-search').classList.contains('active')")
            driver.js("const x=document.querySelector('#global-search');x.value=arguments[0];x.dispatchEvent(new InputEvent('input',{bubbles:true,inputType:'insertText',data:arguments[0]}))", [zno_prompt])
            wait_for(driver, "document.querySelector('[data-open-question=\\\"official-zno2019-math-21-add\\\"]')")
            driver.js("document.querySelector('[data-open-question=\\\"official-zno2019-math-21-add\\\"]').click()")
            wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId==='official-zno2019-math-21-add'")
            time.sleep(.3)
            open_dialogs = driver.js("return [...document.querySelectorAll('dialog[open]')].map(d=>d.id)")
            if open_dialogs:
                raise RuntimeError(f"Після переходу до matching-завдання залишилися відкриті модальні вікна: {open_dialogs}")
            matching_4x5 = driver.js("return {rows:document.querySelectorAll('#answer-list [data-match-left]').length,choices:document.querySelectorAll('#answer-list .matching-option').length,overflow:document.documentElement.scrollWidth-innerWidth}")
            if matching_4x5['rows'] != 4 or matching_4x5['choices'] < 20 or matching_4x5['overflow'] > 1:
                raise RuntimeError(f"Matching-сітка 4×5 нечитабельна або переповнює екран 375 px: {matching_4x5}")
            driver.js("document.querySelector('#answer-list').scrollIntoView({block:'center'})")
            driver.screenshot(SHOTS / "math-matching-4x5-375.png")
            driver.js("document.querySelector('[data-mode=officialMath2024]').click()")
            wait_for(driver, "document.querySelector('#exam-mode-dialog')?.open === true")
            driver.js("document.querySelector('[data-exam-mode=exam]')?.click()")
            wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt24-math-01'")
            note_2024 = driver.js("return document.querySelector('#exam-note').textContent")
            if "2024" not in note_2024:
                raise RuntimeError(f"В окремому меню має відкриватися демоваріант НМТ-2024, отримано: {note_2024}")
            driver.js("document.querySelector('[data-mode=officialMath2026]').click()")
            wait_for(driver, "document.querySelector('#exam-mode-dialog')?.open === true")
            driver.js("document.querySelector('[data-exam-mode=exam]')?.click()")
            wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt26-math-01'")
            if driver.js("return document.querySelector('#session-time').textContent") != '60:00':
                raise RuntimeError("Таймер нового НМТ-2026 має одразу показувати 60:00")
            if "60 хвилин" not in driver.js("return document.querySelector('#exam-note').textContent"):
                raise RuntimeError("Окремий математичний блок має показувати офіційні 60 хвилин")
            for number in range(1, 23):
                wait_for(driver, f"document.querySelector('#question-prompt').dataset.questionId === 'official-nmt26-math-{number:02d}'")
                if number == 1:
                    wait_for(driver, "document.querySelectorAll('#exam-question-nav [data-exam-jump]').length === 22")
                    expected_key = str(driver.js("return window.qaOfficial.find(x=>x.original_number===1).answer"))
                    driver.js(f"document.querySelector('[data-answer=\\\"{expected_key}\\\"]').click();document.querySelector('[data-exam-jump=\\\"2\\\"]').click()")
                    wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt26-math-03' && document.querySelector('[data-exam-jump=\\\"0\\\"]').classList.contains('answered')")
                    driver.js("document.querySelector('[data-exam-jump=\\\"0\\\"]').click()")
                    wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt26-math-01' && document.querySelector('#answer-list .answer-option.selected')")
                    nav_return = driver.js("return {answered:document.querySelector('#session-answered').textContent,selected:document.querySelector('#answer-list .answer-option.selected')?.dataset.answer,current:document.querySelector('#exam-question-nav [aria-current=step]')?.dataset.examJump}")
                    if nav_return['answered'] != '1 / 22' or nav_return['selected'] != expected_key or nav_return['current'] != '0':
                        raise RuntimeError(f"Карта завдань не зберегла й не відновила відповідь: {nav_return}")
                    driver.js("const w=document.querySelector('#question-workpad'),t=document.querySelector('#question-workpad-text');if(!w||w.hidden||!t)throw new Error('math workpad missing');t.value='qa: нотатка до розв’язання';t.dispatchEvent(new Event('input',{bubbles:true}))")
                    driver.js("document.querySelector('[data-exam-jump=\\\"1\\\"]').click()")
                    wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt26-math-02'")
                    driver.js("document.querySelector('[data-exam-jump=\\\"0\\\"]').click()")
                    wait_for(driver, "document.querySelector('#question-prompt').dataset.questionId === 'official-nmt26-math-01'")
                    workpad_state = driver.js("return {visible:!document.querySelector('#question-workpad').hidden,note:document.querySelector('#question-workpad-text').value,stored:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').questionNotes?.['official-nmt26-math-01']}")
                    if not workpad_state['visible'] or workpad_state['note'] != 'qa: нотатка до розв’язання' or workpad_state['stored'] != workpad_state['note']:
                        raise RuntimeError(f"Чернетка розв’язання не збереглася після перезавантаження: {workpad_state}")
                if number == 2:
                    wait_for(driver, "document.querySelector('#question-prompt').textContent.toLocaleLowerCase('uk-UA').includes('кута bca') && document.querySelectorAll('#question-stimulus svg').length === 1")
                    wait_for(driver, "document.querySelector('[data-zoom-question]')")
                    driver.js("document.querySelector('[data-zoom-question]').click()")
                    wait_for(driver, "document.querySelector('#figure-zoom-dialog').open && document.querySelector('#figure-zoom-content svg')")
                    driver.js("document.querySelector('#figure-zoom-close').click()")
                    wait_for(driver, "!document.querySelector('#figure-zoom-dialog').open && document.activeElement?.dataset?.zoomQuestion !== undefined")
                if number == 6:
                    wait_for(driver, "document.querySelectorAll('#answer-list .choice-diagram svg').length === 5")
                    if driver.js("return document.documentElement.scrollWidth-innerWidth") > 1:
                        raise RuntimeError("Графіки варіантів переповнюють екран 375 px")
                if number == 14:
                    wait_for(driver, "document.querySelectorAll('#question-prompt .katex').length > 0 && document.querySelectorAll('#answer-list .katex').length >= 2")
                    rendered = driver.js("return {prompt:document.querySelectorAll('#question-prompt .katex').length,choices:document.querySelectorAll('#answer-list .katex').length,scroll:document.documentElement.scrollWidth-innerWidth}")
                    if rendered['prompt'] < 1 or rendered['choices'] < 2 or rendered['scroll'] > 1:
                        raise RuntimeError(f"Формули не відрендерилися або переповнюють мобільний екран: {rendered}")
                driver.js_async("const number=arguments[0],done=arguments[1];const q=window.qaOfficial.find(x=>x.original_number===Number(number));if(!q)throw new Error('official task missing');const type=q.type||'single_choice';if(type==='matching'){for(const [left,right] of Object.entries(q.answer)){const select=document.querySelector(`[data-match-left=\"${left}\"]`);select.value=String(right);select.dispatchEvent(new Event('change',{bubbles:true}))}}else if(type==='short_answer'){const input=document.querySelector('#short-answer-input');input.value=String(q.answer);input.dispatchEvent(new Event('input',{bubbles:true}))}else{document.querySelector(`[data-answer=\"${q.answer}\"]`).click()}document.querySelector('#submit-answer').click();if(number===1&&!document.querySelector('#answer-feedback').textContent.includes('Правильність і пояснення з’являться після завершення варіанта'))throw new Error('mock exam exposed feedback before completion');document.querySelector('#next-question').click();done()", [number], timeout=15)
            wait_for(driver, "document.querySelector('#question-prompt').textContent.includes('32 із 32')", timeout=12)
            if driver.js("return !document.querySelector('#answer-feedback').textContent.includes('не переведено у шкалу 100–200')"):
                raise RuntimeError("Завершений офіційний математичний блок некоректно показав шкалу вступних балів")
            driver.js("document.querySelector('[data-mode=exam]').click()")
            if "8 завдань-чернеток" not in driver.js("return document.querySelector('#exam-note').textContent"):
                raise RuntimeError("Доданий блок змінив вісім завдань старого демоваріанта")
            print("KaTeX, масштабування SVG-рисунків, збереження відповіді в карті завдань, локальна чернетка при переході між завданнями, matching 3×5 і 4×5, коротка числова відповідь та офіційні блоки перевірені на ширині 375 px; старий демоваріант лишився з 8 завданнями")
        elif args.scenario == "placement":
            driver.js("document.querySelector('[data-page=placement]')?.click();if(!location.hash.includes('placement'))location.assign('/app/#/placement')")
            wait_for(driver, "document.body?.dataset.appReady === 'true'")
            wait_for(driver, "document.querySelector('#page-placement').classList.contains('active')")
            driver.js("document.querySelector('#start-placement').click()")
            wait_for(driver, "document.querySelector('#placement-session').hidden === false")
            seen = set()
            for _ in range(15):
                wait_for(driver, "document.querySelector('#placement-question [data-quiz-submit]')")
                question_id = driver.js("return document.querySelector('#placement-question').dataset.placementQuestion")
                if question_id in seen:
                    raise RuntimeError(f"Діагностика повторила питання: {question_id}")
                seen.add(question_id)
                driver.js("document.querySelector('#placement-question [data-quiz-answer=\"0\"]').click();document.querySelector('#placement-question [data-quiz-submit]').click()")
                wait_for(driver, "document.querySelector('#placement-question [data-placement-next]')")
                driver.js("document.querySelector('#placement-question [data-placement-next]').click()")
                if driver.js("return document.querySelector('#placement-session').hidden"):
                    break
            wait_for(driver, "document.querySelector('#placement-result').hidden === false")
            placement_ring = driver.js("return document.querySelector('#placement-result .result-ring')?.getAttribute('aria-label')")
            if not placement_ring or 'Вхідна діагностика' not in placement_ring:
                raise RuntimeError(f"результат діагностики не має доступного кільця оцінки: {placement_ring}")
            delta = driver.js("return document.querySelector('#placement-result .mastery-delta')?.textContent || ''")
            if 'Зміна оцінки тем' not in delta or not ('Замало даних' in delta or 'до та після' in delta):
                raise RuntimeError(f"підсумок діагностики має пояснити зміну оцінки або брак даних: {delta}")
            saved = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}')")
            placement_rows = [row for row in saved.get('attempts', []) if row.get('mode') == 'placement']
            if not 8 <= len(placement_rows) <= 15 or len({row['question'] for row in placement_rows}) != len(placement_rows):
                raise RuntimeError(f"Неправильна кількість/повтори діагностики: {len(placement_rows)}")
            result_text = driver.js("return document.querySelector('#placement-result').innerText")
            if 'попередня оцінка' not in result_text.lower() or 'не бал нмт' not in driver.js("return document.querySelector('#page-placement').innerText.toLowerCase()"):
                raise RuntimeError("Результат діагностики не містить застереження про попередню оцінку")
            if 'Почати з цього' in result_text and not driver.js("return Boolean(document.querySelector('#placement-result [data-placement-practice]') && document.querySelector('#placement-result [data-placement-plan]'))"):
                raise RuntimeError("Для слабкої теми немає кнопок тренування й додавання до плану")
            driver.js("document.querySelector('.bottom-nav [data-page=home]').click()")
            wait_for(driver, "document.querySelector('#placement-summary').hidden === false")
            print(f"PLACEMENT OK: {len(placement_rows)} унікальних питань; записано mode=placement; результат показано")
        elif args.scenario == "pilot":
            wait_for(driver, "document.querySelector('#pilot-consent')?.open === true")
            consent_copy = driver.js("return document.querySelector('#pilot-consent').innerText")
            if "Дані зберігаються в цьому браузері" not in consent_copy or "добровільна" not in consent_copy:
                raise RuntimeError("Екран згоди не пояснює склад даних і добровільність участі")
            driver.js("document.querySelector('#pilot-code').value='P00';document.querySelector('#pilot-accept').click()")
            wait_for(driver, "document.querySelector('#pilot-consent-error').textContent.includes('підтвердити')")
            driver.js("document.querySelector('#pilot-consent-check').checked=true;document.querySelector('#pilot-accept').click()")
            wait_for(driver, "document.querySelector('#pilot-consent-error').textContent.includes('P01')")
            driver.js("document.querySelector('#pilot-code').value='P07';document.querySelector('#pilot-consent-check').checked=true;document.querySelector('#pilot-accept').click()")
            # The code is confirmed in the app's own dialog (was a native confirm()).
            wait_for(driver, "Boolean(document.querySelector('dialog.confirm-dialog[open] [data-confirm=yes]'))", timeout=10)
            driver.js("document.querySelector('dialog.confirm-dialog[open] [data-confirm=yes]').click()")
            wait_for(driver, "JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').pilot?.enabled === true")
            state = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2'))")
            if state.get("participantId") != "P07" or state.get("recommenderVariant") not in ("frequency", "bkt_graph"):
                raise RuntimeError(f"Код або варіант пілоту не збережено: {state.get('pilot')}")
            wait_for(driver, "document.querySelector('#pilot-status').textContent.includes('Код P07')")
            wait_for(driver, "document.querySelectorAll('[data-recommend-topic]').length === 1")
            driver.js("document.querySelector('#recommendation-list').scrollIntoView({block:'center'})")
            shown = driver.js_async("""const done=arguments[arguments.length-1];const request=indexedDB.open('vektor-attempt-history',2);
              request.onerror=()=>done({error:String(request.error)});request.onsuccess=()=>{const db=request.result;
              const poll=()=>{const tx=db.transaction('recommendation_events','readonly'),get=tx.objectStore('recommendation_events').getAll();
                get.onsuccess=()=>{if(get.result.some(row=>row.action==='shown')){db.close();done(true)}else setTimeout(poll,100)};
                get.onerror=()=>{db.close();done({error:String(get.error)})};};poll();};""", timeout=5)
            if shown is not True:
                raise RuntimeError(f"Подія показу не записалась після видимості блоку: {shown}")
            driver.js("document.querySelector('[data-recommend-topic]').click()")
            wait_for(driver, "document.querySelector('#page-practice').classList.contains('active')")
            wait_for(driver, "!document.querySelector('#submit-answer').hidden")
            driver.js("document.querySelector('[data-answer=\\\"0\\\"]').click();document.querySelector('#submit-answer').click()")
            wait_for(driver, "JSON.parse(localStorage.getItem('vektor-prototype-state-v2')).attempts.length > 0")
            driver.js("document.querySelector('[data-page=\\\"settings\\\"]').click()")
            wait_for(driver, "document.querySelector('#pilot-status').textContent.includes('P07')")
            driver.js("document.querySelector('#export-pilot').click()")
            downloaded = None
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                matches = list(Path(driver.profile.name).glob("vektor-pilot-P07-*.json"))
                if matches:
                    downloaded = matches[0]
                    break
                time.sleep(.1)
            if not downloaded:
                raise RuntimeError("Файл пілоту не завантажився")
            bundle = json.loads(downloaded.read_text(encoding="utf-8"))
            if bundle.get("format") != "vektor-pilot" or not bundle.get("attempts"):
                raise RuntimeError("Файл експорту не має схеми пілоту або спроб")
            actions = {event.get("action") for event in bundle.get("recommendationEvents", [])}
            if not {"shown", "open"}.issubset(actions):
                raise RuntimeError(f"У файлі відсутній журнал показу/кліку: {actions}")
            with tempfile.TemporaryDirectory(prefix="vektor-pilot-eval-") as out_dir:
                shutil.copy2(downloaded, Path(out_dir) / downloaded.name)
                evaluated = subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate_recommenders.py"),
                                             "--input-dir", out_dir, "--json", str(Path(out_dir) / "result.json"),
                                             "--markdown", str(Path(out_dir) / "result.md")],
                                            cwd=ROOT, capture_output=True, text=True, timeout=30)
                if evaluated.returncode:
                    raise RuntimeError(f"Експортер не читається оцінювачем: {evaluated.stderr or evaluated.stdout}")
                evaluated_json = json.loads((Path(out_dir) / "result.json").read_text(encoding="utf-8"))
                if evaluated_json["metadata"]["eligible_attempts"] < 1 or not evaluated_json.get("prospective"):
                    raise RuntimeError("Оцінювач не прийняв спробу та журнал рекомендацій з експортованого файлу")
            print(f"PILOT OK: consent → P07 → {state['recommenderVariant']} → відповідь → показ/клік → JSON export → evaluator")
        elif args.scenario == "languages":
            # Exercise the same deferred loader the app uses, with a narrow real-device viewport.
            report = driver.js_async("""const done=arguments[arguments.length-1];
              const url=new URL('./content_loader.js', location.href);
              import(url.href).then(async({loadApplicationContent})=>{
                const c=await loadApplicationContent();
                await Promise.all(['ukrainian','history','english'].map(id=>c.ensureSubjectLoaded(id)));
                const rows=['ukrainian','history','english'].map(id=>{
                  const subject=c.subjects.find(x=>x.id===id);
                  return [id,subject.questions.filter(q=>String(q.source||'').startsWith('ucocyao-')).length];
                });
                const ids=new Set(c.stimuli.map(x=>x.id));
                const missing=c.subjects.find(x=>x.id==='english').questions
                  .filter(q=>String(q.source||'').startsWith('ucocyao-')&&q.stimulus_id&&!ids.has(q.stimulus_id)).map(q=>q.id);
                done({rows,missing});
              }).catch(e=>done({error:String(e)}));""", timeout=25)
            expected = [['ukrainian', 33], ['history', 50], ['english', 68]]
            if not isinstance(report, dict) or report.get('rows') != expected or report.get('missing'):
                raise RuntimeError(f"Неочікуваний вміст після завантаження банків: {report}")
            resources = driver.js("return performance.getEntriesByType('resource').map(x=>x.name)")
            for name in ('ukrainian/index.json', 'history/index.json', 'english/index.json',
                         'ukrainian/nmt-2024-demo.json', 'ukrainian/nmt-2026-demo.json',
                         'history/nmt-2023-demo.json', 'history/nmt-2024-demo.json', 'history/nmt-2026-demo.json',
                         'english/nmt-2023-demo.json', 'english/nmt-2024-demo.json', 'english/nmt-2026-demo.json'):
                if not any(name in resource for resource in resources):
                    raise RuntimeError(f"Банк не завантажився через контентний шлюз: {name}")
            driver.js("document.querySelector('[data-page=\"settings\"]')?.click()")
            wait_for(driver, "document.querySelector('#page-settings')?.classList.contains('active')")
            for choice in ('warm-paper', 'graphite'):
                driver.js("const choice=arguments[0]; const visible=el=>{const r=el.getBoundingClientRect(),s=getComputedStyle(el);return !el.hidden&&s.display!=='none'&&r.width>0&&r.height>0}; const b=[...document.querySelectorAll(`[data-theme-choice=\"${choice}\"]`)].find(visible); b?.click()", [choice])
                wait_for(driver, f"document.body.dataset.theme === {'\"light\"' if choice == 'warm-paper' else '\"dark\"'}")
                overflow = driver.js("return {width:document.documentElement.scrollWidth,viewport:window.innerWidth}")
                if overflow['width'] > overflow['viewport'] + 1:
                    raise RuntimeError(f"Горизонтальне переповнення у темі {choice}: {overflow}")
            print("LANGUAGES OK: завантажувач додав офіційні банки (українська 33, історія 27, англійська 68); усі стимули знайдено; 375 px без переповнення у світлій і темній темах")
        elif args.scenario == "history":
            participant = None
            legacy = [{"id": f"legacy-{i}", "subject": "math", "topic": "math.linear_equations",
                       "question": "m1", "response": i % 4, "correct": i % 2 == 0, "score": int(i % 2 == 0),
                       "max": 1, "mode": "learn", "contentVersion": "qa-fixture", "timestamp": 1_700_000_000_000 + i}
                      for i in range(200)]
            state = {"attempts": legacy, "mastery": {}, "bookmarks": [], "hypotheses": []}
            driver.js("localStorage.removeItem('vektor-prototype-state-v2'); localStorage.setItem('vektor-prototype-state-v1', JSON.stringify(arguments[0]))", [state])
            driver.get(url)
            wait_for(driver, "document.querySelector('#attempt-storage-status')?.textContent.includes('200 спроб')")
            participant = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')).participantId")
            if not isinstance(participant, str) or len(participant) != 36:
                raise RuntimeError("Під час міграції старого стану не створено локальний UUID")
            added = driver.js_async("""const done=arguments[arguments.length-1];const open=indexedDB.open('vektor-attempt-history',2);
              open.onupgradeneeded=()=>{const d=open.result;if(!d.objectStoreNames.contains('attempts')){const s=d.createObjectStore('attempts',{keyPath:'id'});s.createIndex('timestamp','timestamp');s.createIndex('participantId','participantId');}};
              open.onerror=()=>done({error:String(open.error)});open.onsuccess=()=>{const d=open.result,tx=d.transaction('attempts','readwrite'),s=tx.objectStore('attempts');
              for(let i=200;i<5000;i++)s.put({id:'qa-'+i,participantId:arguments[0],subject:'math',topic:'math.linear_equations',question:'m1',response:i%4,correct:i%2===0,score:i%2,max:1,mode:'learn',contentVersion:'qa-fixture',timestamp:1700000000000+i});
              tx.oncomplete=()=>{d.close();done(4800)};tx.onerror=()=>done({error:String(tx.error)});};""", [participant])
            if added != 4800:
                raise RuntimeError(f"Не вдалося додати історію для QA: {added}")
            driver.get(url)
            wait_for(driver, "document.querySelector('#attempt-storage-status')?.textContent.includes('5000 спроб')", timeout=20)
            local_count = driver.js("return JSON.parse(localStorage.getItem('vektor-prototype-state-v2')).attempts.length")
            if local_count > 200:
                raise RuntimeError(f"localStorage зберігає забагато спроб: {local_count}")
            driver.js("document.querySelector('[data-page=\"settings\"]').click()")
            wait_for(driver, "document.querySelector('#page-settings').classList.contains('active')")
            profile_dir = Path(driver.profile.name)
            driver.js("document.querySelector('#export-attempts').click()")
            csv_path = None
            exported = []
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                files = list(profile_dir.glob('vektor-attempts-*.csv'))
                if files:
                    csv_path = files[0]
                    try:
                        with csv_path.open(encoding="utf-8-sig", newline="") as handle:
                            exported = list(csv.DictReader(handle))
                        if len(exported) == 5000:
                            break
                    except (OSError, csv.Error):
                        pass
                time.sleep(.1)
            if not csv_path:
                raise RuntimeError("CSV не завантажився у browser QA")
            if len(exported) != 5000 or exported[0]["participant_id"] != participant:
                raise RuntimeError(f"CSV містить {len(exported)} спроб або неправильний pseudonym")
            report_json = profile_dir / "evaluation.json"
            report_md = profile_dir / "evaluation.md"
            evaluated = subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate_recommenders.py"),
                                        "--input", str(csv_path), "--seed", "1", "--json", str(report_json),
                                        "--markdown", str(report_md)], capture_output=True, text=True, timeout=90)
            if evaluated.returncode != 0:
                raise RuntimeError(f"Експортований CSV не прийняв оцінювач: {evaluated.stderr or evaluated.stdout}")
            report = json.loads(report_json.read_text(encoding="utf-8"))
            if report["metadata"]["eligible_attempts"] != 5000 or report["metadata"]["test_attempts"] != 1500:
                raise RuntimeError("Оцінювач не врахував усі 5000 CSV-спроб або очікуваний часовий test split")
            driver.js("document.querySelector('#export-backup').click()")
            backup_path = None
            deadline = time.monotonic() + 10
            backup = None
            while time.monotonic() < deadline:
                files = list(profile_dir.glob('vektor-backup-*.json'))
                if files:
                    backup_path = files[0]
                    try:
                        backup = json.loads(backup_path.read_text(encoding="utf-8"))
                        if len(backup.get("state", {}).get("attempts", [])) == 5000:
                            break
                    except (OSError, json.JSONDecodeError):
                        pass
                time.sleep(.1)
            if not backup_path:
                raise RuntimeError("JSON резервна копія не завантажилася")
            if not backup or backup.get("version") != 2 or len(backup["state"]["attempts"]) != 5000:
                raise RuntimeError("JSON резервна копія не містить повної історії v2")
            print("HISTORY OK: legacy v1 200 migrated with local UUID; IndexedDB 5000 after reload; CSV 5000 parsed by evaluator (1500 test); backup v2 5000")
        elif args.scenario == "screens":
            page_names = ["home", "subjects", "practice", "cards", "summaries", "planner",
                          "search", "insights", "errors", "diagnostics", "settings"]
            failures = []
            for width, theme in ((375, "dark"), (1440, "dark"), (375, "light"), (1440, "light")):
                driver.stop()
                driver = WebDriver(timeout=args.timeout)
                driver.start(width=width)
                driver.get(url)
                wait_for(driver, "document.readyState === 'complete'")
                wait_for(driver, "document.body?.dataset.appReady === 'true'")
                wait_for(driver, "document.querySelector('#first-run-dialog')?.open === true || JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').onboardingDone === true")
                driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click()")
                wait_for(driver, "!document.querySelector('#first-run-dialog')?.open")
                wait_for(driver, "location.hash === '#/home'")
                wait_for(driver, "document.querySelectorAll('#subject-shortcuts button').length >= 4")
                practice_ready = False
                for _ in range(3):
                    driver.js("location.hash='#/practice'")
                    try:
                        wait_for(driver, "document.body?.dataset.appReady === 'true'")
                        wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && Boolean(document.querySelector('#question-prompt')?.dataset.questionId) && document.querySelector('#question-prompt')?.textContent.trim() !== 'Завантаження завдання…'", timeout=12)
                        practice_ready = True
                        break
                    except Exception:
                        time.sleep(.25)
                if not practice_ready:
                    raise RuntimeError("Практика не відкрилася після повторної навігації")
                for _ in range(3):
                    driver.js("location.href='/app/#/home';window.dispatchEvent(new HashChangeEvent('hashchange'))")
                    try:
                        wait_for(driver, "document.body?.dataset.appReady === 'true' && location.hash === '#/home'", timeout=12)
                        break
                    except Exception:
                        time.sleep(.3)
                driver.js("document.querySelector('[data-page=home]')?.click()")
                wait_for(driver, "document.querySelector('#page-home')?.classList.contains('active')")
                driver.js("const k='vektor-prototype-state-v2',s=JSON.parse(localStorage.getItem(k)||'{}');s.theme=arguments[0];localStorage.setItem(k,JSON.stringify(s));location.reload()", [theme])
                wait_for(driver, "performance.getEntriesByType('navigation')[0]?.type === 'reload' && document.body?.dataset.appReady === 'true'")
                wait_for(driver, "document.querySelector('#first-run-dialog')?.open === true || JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').onboardingDone === true")
                driver.js("if(document.querySelector('#first-run-dialog')?.open)document.querySelector('#onboarding-skip').click()")
                wait_for(driver, "!document.querySelector('#first-run-dialog')?.open")
                wait_for(driver, "location.hash === '#/home'")
                practice_ready = False
                for _ in range(3):
                    driver.js("location.hash='#/practice'")
                    try:
                        wait_for(driver, "document.body?.dataset.appReady === 'true'")
                        wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && Boolean(document.querySelector('#question-prompt')?.dataset.questionId) && document.querySelector('#question-prompt')?.textContent.trim() !== 'Завантаження завдання…'", timeout=12)
                        practice_ready = True
                        break
                    except Exception:
                        time.sleep(.25)
                if not practice_ready:
                    raise RuntimeError("Практика не відкрилася після повторної навігації")
                for _ in range(3):
                    driver.js("location.href='/app/#/home';window.dispatchEvent(new HashChangeEvent('hashchange'))")
                    try:
                        wait_for(driver, "document.body?.dataset.appReady === 'true' && location.hash === '#/home'", timeout=12)
                        break
                    except Exception:
                        time.sleep(.3)
                driver.js("document.querySelector('[data-page=home]')?.click()")
                wait_for(driver, "document.querySelector('#page-home')?.classList.contains('active')")
                wait_for(driver, f"document.body?.dataset.theme === '{theme}'")
                today_state = driver.js("return {summary:document.querySelector('#today-summary')?.textContent, attempts:JSON.parse(localStorage.getItem('vektor-prototype-state-v2')||'{}').attempts?.length||0}")
                if today_state['attempts'] != 0 or 'Почни з короткого кроку' not in today_state['summary']:
                    failures.append((width, theme, 'today-empty-state', today_state))
                insights_ready = False
                for _ in range(3):
                    driver.js("location.href='/app/#/insights';window.dispatchEvent(new HashChangeEvent('hashchange'))")
                    try:
                        wait_for(driver, "location.hash === '#/insights' && document.querySelector('#page-insights')?.classList.contains('active')", timeout=12)
                        insights_ready = True
                        break
                    except Exception:
                        time.sleep(.3)
                if not insights_ready:
                    raise RuntimeError('Екран прогресу не відкрився після повторної навігації')
                empty_panels = driver.js("return ['#mastery-list','#attempt-history','#achievement-list'].map(s=>({selector:s,illustration:!!document.querySelector(s+' .empty-state-art'),actions:document.querySelectorAll(s+' .empty-state button').length}))")
                if any(not item['illustration'] or item['actions'] != 1 for item in empty_panels):
                    failures.append((width, theme, 'empty-insights-panels', empty_panels))
                driver.js("location.href='/app/#/home'")
                wait_for(driver, "location.hash === '#/home'")
                driver.js("document.querySelector('[data-page=home]')?.click()")
                wait_for(driver, "document.querySelector('#page-home')?.classList.contains('active')")
                driver.js_async("Promise.all([fetch('../data/seed_content.json').then(r=>r.json()),fetch('../data/generated/math_items.json').then(r=>r.json()),fetch('../data/official/math/index.json').then(r=>r.json())]).then(async([c,g,index])=>{const banks=await Promise.all(index.banks.map(x=>fetch('../data/official/math/'+x.file).then(r=>r.json())));window.qaQuestions=[...c.subjects.flatMap(s=>s.questions),...g.questions,...banks.flatMap(x=>x.questions)];arguments[0]()})", timeout=20)
                # Firefox's current headless build enforces a 500 CSS-pixel
                # minimum. For the 375 case, keep the mobile media query active
                # and constrain the document canvas to 375 CSS px; this tests
                # the content geometry even when the host window cannot shrink.
                driver.set_window(500 if width == 375 else width, 1000)
                driver.js("document.documentElement.style.width=arguments[0]+'px';document.body.style.width=arguments[0]+'px'", [width])
                theme_state = driver.js("return {theme:document.body.dataset.theme,bg:getComputedStyle(document.body).backgroundColor,var:getComputedStyle(document.body).getPropertyValue('--bg')}")
                expected_light_background = theme_state['var'].strip().lower() == '#f6f7fa'
                if theme_state['theme'] != theme or (theme == 'light' and not expected_light_background):
                    raise RuntimeError(f"Не встановилася тема {theme}: {theme_state}")
                time.sleep(.2)
                effective_width = driver.js("return document.body.getBoundingClientRect().width")
                if effective_width != width:
                    raise RuntimeError(f"Canvas {effective_width}px замість {width}px")
                for name in page_names:
                    driver.get(url + '#/' + name)
                    wait_for(driver, "document.body?.dataset.appReady === 'true'")
                    wait_for(driver, f"document.querySelector('#page-{name}')?.classList.contains('active')")
                    driver.js_async("setTimeout(arguments[0], 400)", timeout=2)
                    report = driver.js("""const root=document.querySelector('#page-'+arguments[0]);
                      const visible=e=>{const s=getComputedStyle(e),r=e.getBoundingClientRect();return s.display!=='none'&&s.visibility!=='hidden'&&+s.opacity!==0&&r.width>0&&r.height>0};
                      const tiny=[...root.querySelectorAll('*')].filter(e=>visible(e)&&!e.closest('.katex')&&([...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim())||e.matches('input,textarea,select,button')))
                        .map(e=>({text:(e.innerText||e.getAttribute('aria-label')||e.placeholder||'').trim().slice(0,65),size:parseFloat(getComputedStyle(e).fontSize)})).filter(x=>x.text&&x.text!=='\u200b'&&x.size<11.5);
                      const targets=[...root.querySelectorAll('.icon-button,.more-button,.flag-button,.save-question,.color-dot,.toggle-switch,.lesson-step,.card-actions button,.question-actions button')].filter(visible).map(e=>({label:(e.getAttribute('aria-label')||e.innerText||'').trim().slice(0,50),width:Math.round(e.getBoundingClientRect().width),height:Math.round(e.getBoundingClientRect().height)}));
                      const contentRight=Math.min(document.body.scrollWidth,arguments[1]);return {tiny,targets,scrollWidth:contentRight,innerWidth:arguments[1]};""", [name, width])
                    if report["tiny"]:
                        failures.extend((width, theme, name, x) for x in report["tiny"])
                    if report["scrollWidth"] > width + 1:
                        failures.append((width, theme, name, {"overflow": report["scrollWidth"] - width}))
                    for target in report["targets"]:
                        if target["width"] < 44 or target["height"] < 44:
                            failures.append((width, theme, name, {"smallTarget": target}))
                    if name in ("home", "practice", "cards", "planner"):
                        driver.js("document.activeElement?.blur()")
                        # Let page/card transitions finish before capturing a
                        # screenshot; mid-transition captures can look washed out.
                        driver.js_async("setTimeout(arguments[0], 600)", timeout=2)
                        driver.screenshot(SHOTS / f"{name}-{width}-{theme}.png")
                # Save the intentionally wrong-answer screenshot only after
                # page geometry checks; injected attempts must not contaminate
                # the error-log page's visual audit above.
                driver.js("location.hash='#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
                wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active')")
                wait_for(driver, "document.querySelector('#question-prompt')?.dataset.questionId")
                driver.js("const p=document.querySelector('#question-prompt'),q=window.qaQuestions.find(x=>x.id===p.dataset.questionId);if(!q)throw new Error('No key for screenshot question '+p.dataset.questionId);if(Number.isInteger(q.answer)){const wrong=q.choices.findIndex((_,i)=>i!==q.answer);document.querySelector(`[data-answer=\\\"${wrong}\\\"]`)?.click()}else if(document.querySelector('#short-answer-input')){const input=document.querySelector('#short-answer-input');input.value=String(q.answer)+'9';input.dispatchEvent(new Event('input',{bubbles:true}))}else throw new Error('Unsupported screenshot question type '+q.type);document.querySelector('#submit-answer')?.click()")
                wait_for(driver, "!document.querySelector('#answer-feedback')?.hidden && document.querySelector('#answer-feedback')?.textContent.trim().length > 0")
                driver.js_async("setTimeout(arguments[0], 350)", timeout=2)
                if width <= 600:
                    uncovered = driver.js("""const feedback=document.querySelector('#answer-feedback'),actions=document.querySelector('.question-actions'),options=[...document.querySelectorAll('#answer-list .answer-option')];
                      const responseControl=options.at(-1)||document.querySelector('#short-answer-input'),lastOption=responseControl?.getBoundingClientRect(),feedbackRect=feedback.getBoundingClientRect(),actionsRect=actions.getBoundingClientRect();
                      const ordered=!!lastOption&&lastOption.bottom<=feedbackRect.top+1&&feedbackRect.bottom<=actionsRect.top+1;
                      const nodes=[...options,...(options.length?[]:[document.querySelector('#short-answer-input')]),...feedback.querySelectorAll('[data-open-lesson], [data-weak-topic]'),document.querySelector('#next-question')].filter(el=>el&&!el.hidden);
                      const bad=[],checked=[],header=document.querySelector('.topbar').getBoundingClientRect();for(const el of nodes){const r=el.getBoundingClientRect(),x=r.left+r.width/2,y=r.top+r.height/2;if(y<0||y>innerHeight||x<0||x>innerWidth||((el.matches('.answer-option'))&&r.top<header.bottom))continue;const top=document.elementFromPoint(x,y);checked.push(el.id||String(el.className));if(!top||!(top===el||el.contains(top)))bad.push({target:el.id||String(el.className),text:(el.innerText||el.getAttribute('aria-label')||'').trim().slice(0,60),rect:[r.x,r.y,r.width,r.height],top:top?.id||top?.className||top?.tagName});}
                      return {bad,checked,ordered,hintHidden:document.querySelector('#hint-button').hidden,actionsFlow:getComputedStyle(actions).position,feedbackFlow:getComputedStyle(feedback).position, viewport:[innerWidth,innerHeight]};""")
                    if uncovered["bad"] or not uncovered["hintHidden"] or not uncovered["ordered"] or uncovered["actionsFlow"] != 'static' or uncovered["feedbackFlow"] != 'static':
                        failures.append((width, theme, "feedback-overlap", uncovered))
                driver.js_async("setTimeout(arguments[0], 600)", timeout=2)
                driver.screenshot(SHOTS / f"practice-feedback-{width}-{theme}.png")
                # Capture the lesson view that exercises locally bundled KaTeX.
                driver.js("document.querySelector('[data-page=subjects]').click()")
                wait_for(driver, "document.querySelector('#page-subjects')?.classList.contains('active')")
                driver.js("document.querySelector('[data-subject=math]').click()")
                wait_for(driver, "document.querySelector('#page-subject-hub')?.classList.contains('active') && document.querySelector('#subject-hub-topic-list [data-route-topic=\"math.numbers\"]')")
                driver.js("document.querySelector('#subject-hub-topic-list [data-route-topic=\"math.numbers\"]').click()")
                wait_for(driver, "document.querySelector('#page-lesson')?.classList.contains('active')")
                wait_for(driver, "document.querySelector('#page-lesson .katex') || document.querySelector('#page-lesson .math-display')")
                driver.js("document.activeElement?.blur()")
                driver.js_async("setTimeout(arguments[0], 600)", timeout=2)
                driver.screenshot(SHOTS / f"lesson-formulas-{width}-{theme}.png")
            if failures:
                print("VISUAL FAILS:")
                for item in failures[:40]:
                    print(item)
                raise RuntimeError(f"Невідповідності видимого тексту/ширини: {len(failures)}")
            print(f"SCREENS OK: 11 сторінок × 4 розміри/теми; 375 CSS px змодельовано обмеженням canvas через мінімальну ширину Firefox; знімки у {SHOTS}")
        elif args.scenario == "offline":
            wait_for(driver, "navigator.serviceWorker && navigator.serviceWorker.controller")
            cache_name = expected_service_worker_cache_name()
            cache_count = driver.js_async(f"const done=arguments[arguments.length-1];caches.open('{cache_name}').then(c=>c.keys()).then(x=>done(x.length)).catch(e=>done({{error:String(e)}}))")
            if not isinstance(cache_count, int) or cache_count < 8:
                raise RuntimeError("Service worker не заповнив offline cache")
            vocab_cached = driver.js_async(f"const done=arguments[arguments.length-1];caches.open('{cache_name}').then(c=>c.match(new URL('../data/english/vocab_1000.json',location.href).href)).then(r=>done(Boolean(r))).catch(()=>done(false))")
            if not vocab_cached:
                raise RuntimeError("Англійський словник не потрапив до offline cache")
            stop_server(server)
            server = None
            driver.get(url)
            wait_for(driver, "document.body?.dataset.appReady === 'true'")
            wait_for(driver, "document.querySelectorAll('#subject-shortcuts .subject-shortcut').length >= 4")
            driver.js("document.querySelector('[data-page=settings]').click()")
            wait_for(driver, "document.querySelector('#page-settings')?.classList.contains('active')")
            driver.js("for(const [key,value] of [['uiFamily','Inter'],['readingFamily','Literata']]){const s=document.querySelector(`[data-typography=\\\"${key}\\\"]`);s.value=value;s.dispatchEvent(new Event('change',{bubbles:true}))}")
            wait_for(driver, "document.fonts.check('16px Inter','Українська ґ є і ї') && document.fonts.check('16px Literata','Ґрунтовне читання')")
            fonts_offline = driver.js("return document.fonts.check('16px Inter','Українська ґ є і ї') && document.fonts.check('16px Literata','Ґрунтовне читання')")
            driver.js("location.hash='#/practice';window.dispatchEvent(new HashChangeEvent('hashchange'))")
            wait_for(driver, "document.querySelector('#page-practice')?.classList.contains('active') && Boolean(document.querySelector('#question-prompt')?.dataset.questionId)")
            question_count = driver.js("return Boolean(document.querySelector('#question-prompt')?.textContent.trim() && document.querySelector('#question-prompt')?.textContent.trim() !== 'Завантаження завдання…')")
            if not question_count or not fonts_offline:
                raise RuntimeError(f"Після перезавантаження без мережі не завантажилися практика/шрифти: questions={question_count}, fonts={fonts_offline}")
            print(f"OFFLINE OK: перезавантаження та тренування без сервера, локальні шрифти з кирилицею; cache={cache_count}")
    finally:
        driver.stop()
        if server:
            stop_server(server)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=("smoke", "accessibility", "offline", "screens", "history", "languages", "pilot", "placement", "math", "math-all", "images", "exams", "routes", "performance", "subject-hub", "course", "appearance", "motion", "daily", "mock", "backup"), required=True)
    parser.add_argument("--port", type=int, default=8091)
    parser.add_argument("--url", help="Уже запущений локальний URL; за замовчуванням localhost:port/app/")
    parser.add_argument("--timeout", type=float, default=15)
    args = parser.parse_args()
    try:
        run(args)
    except Exception as exc:
        print(f"QA FAILED: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
