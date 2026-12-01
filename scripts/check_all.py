#!/usr/bin/env python3
"""Run the project's local quality gates and print a compact status table."""
from __future__ import annotations
import argparse, json, os, subprocess, sys, tempfile, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def hmt_baseline_command(hmt_root: Path, baseline: Path):
    """Return (command, is_skipped): absence of the user's HMT folder is not a code failure."""
    if not hmt_root.is_dir():
        return ([sys.executable, '-c', "print('SKIP: HMT папка недоступна в середовищі')"], True)
    if not baseline.is_file():
        return ([sys.executable, '-c', "raise SystemExit('missing .qa/hmt_baseline.sha256')"], False)
    return (['sha256sum', '-c', str(baseline)], False)

def default_hmt_root(project_root: Path = ROOT) -> Path:
    """The learner's source folder moved beside the repository checkout."""
    return project_root.parent / 'HMT'

def app_javascript_files(project_root: Path = ROOT):
    """Include view subdirectories so new UI modules get syntax checked too."""
    return sorted((project_root / 'app').rglob('*.js'))

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--skip-simulation', action='store_true', help='skip the reduced synthetic simulation')
    parser.add_argument('--browser', action='store_true', help='also run Firefox smoke QA')
    args = parser.parse_args()
    jobs = [
        ('motion CSS audit', [sys.executable, 'scripts/check_motion_css.py']),
        ('content', [sys.executable, 'scripts/check_content.py']),
        ('service-worker manifest', [sys.executable, 'scripts/build_sw_manifest.py', '--check']),
        ('course structure', [sys.executable, 'scripts/check_course.py', '--allow-incomplete']),
        ('course quality audit', [sys.executable, 'scripts/audit_course.py']),
        ('course index', [sys.executable, 'scripts/build_course_index.py', '--check']),
        ('official math bank', [sys.executable, 'scripts/import_official.py', '--check']),
        ('official language banks', [sys.executable, 'scripts/check_official_languages.py']),
        ('English vocabulary', [sys.executable, 'scripts/check_vocab.py']),
        ('math program coverage', [sys.executable, 'scripts/build_math_coverage.py', '--check']),
        ('audit', [sys.executable, 'scripts/audit_content.py']),
        ('visual audit', [sys.executable, 'scripts/audit_visuals.py']),
        ('generator', [sys.executable, 'scripts/generate_items.py', '--check']),
        ('stress cards', [sys.executable, 'scripts/build_stress_cards.py', '--check']),
        ('review packet', [sys.executable, 'scripts/build_review_packet.py', '--check']),
        ('math review packet', [sys.executable, 'scripts/build_review_packet.py', '--templates', 'math', '--check']),
        ('contrast', [sys.executable, 'scripts/check_contrast.py']),
        ('Gemini theme contrast', [sys.executable, 'scripts/check_gemini_contrast.py']),
        ('Gemini reference audit', [sys.executable, 'scripts/audit_reference.py']),
        ('README links', [sys.executable, 'scripts/check_readme_links.py']),
        ('teacher packet', [sys.executable, 'scripts/build_teacher_packet.py', '--check']),
        ('pilot freeze dry-run',[sys.executable, 'scripts/freeze_pilot.py', '--dry-run']),
        ('Python tests', [sys.executable, '-m', 'unittest', 'discover', '-s', 'tests']),
    ]
    for path in app_javascript_files():
        jobs.append((f'JS syntax {path.name}', ['node', '--check', str(path)]))
    jobs.append(('Node tests', ['node', '--test', 'tests/*.test.mjs']))
    with tempfile.TemporaryDirectory(prefix='vektor-check-all-') as temp:
        if not args.skip_simulation:
            cfg = json.loads((ROOT / 'docs/sim/config.json').read_text(encoding='utf-8'))
            cfg['seed_count'] = 2; cfg['learners_per_seed'] = 50; cfg['bootstrap_iterations'] = 50
            config = Path(temp) / 'quick.json'; config.write_text(json.dumps(cfg), encoding='utf-8')
            jobs.append(('quick simulation', [sys.executable, 'scripts/simulate.py', '--config', str(config), '--out', str(Path(temp) / 'sim')]))
        baseline = ROOT / '.qa/hmt_baseline.sha256'
        hmt_job, _ = hmt_baseline_command(default_hmt_root(), baseline)
        jobs.append(('HMT baseline', hmt_job))
        if args.browser:
            # Never touch the owner's localhost:8080 storage; browser QA uses an isolated 809x port.
            # Isolate each Firefox run on its own 809x port. Reusing one
            # server left stale service-worker/navigation state between
            # scenarios and produced nondeterministic false failures.
            def browser_job(scenario, port): return [sys.executable, 'scripts/qa_browser.py', '--scenario', scenario, '--port', str(port)]
            for offset, (label, scenario) in enumerate((
                ('Firefox smoke', 'smoke'), ('Firefox accessibility names', 'accessibility'),
                ('Firefox daily plan', 'daily'),
                ('Firefox course reader', 'course'), ('Firefox motion', 'motion'),
                ('Firefox images', 'images'), ('Firefox math-all', 'math-all'),
                ('Firefox screens', 'screens'), ('Firefox performance', 'performance'),
                ('Firefox offline', 'offline'))):
                jobs.append((label, browser_job(scenario, 8091 + offset)))
        rows=[]; failures=[]
        # Windows (task 65): children default to cp1251 pipes and crash on «−», «✓», «→».
        # Force UTF-8 both ways so every gate behaves as on Linux.
        child_env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
        run_kw=dict(cwd=ROOT, text=True, encoding='utf-8', errors='replace', env=child_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=600)
        for label, command in jobs:
            started=time.monotonic()
            try:
                proc=subprocess.run(command, **run_kw)
                ok=proc.returncode == 0; output=proc.stdout
                # Firefox startup/navigation is occasionally delayed on a
                # busy desktop. Retry only the browser scenario, on a fresh
                # 809x port, without weakening its assertions.
                if not ok and label.startswith('Firefox'):
                    for retry in (1, 2):
                        retry_command=list(command)
                        retry_command[-1]=str(int(retry_command[-1])+20*retry)
                        proc=subprocess.run(retry_command, **run_kw)
                        ok=proc.returncode == 0; output=proc.stdout
                        if ok: break
            except subprocess.TimeoutExpired as exc:
                ok=False; output=(exc.stdout or '') + '\nTIMEOUT'
            status = 'SKIP' if ok and label == 'HMT baseline' and output.startswith('SKIP:') else ('OK' if ok else 'FAIL')
            rows.append((label, status, f'{time.monotonic()-started:.1f}s'))
            if not ok: failures.append((label, output.splitlines()[-15:]))
    if hasattr(sys.stdout, 'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')
    print('| Перевірка | Результат | Час |\n|---|---:|---:|')
    for label, status, elapsed in rows: print(f'| {label} | {status} | {elapsed} |')
    for label, tail in failures:
        print(f'\nFAIL: {label}\n' + '\n'.join(tail))
    return 1 if failures else 0

if __name__ == '__main__': raise SystemExit(main())
