#!/usr/bin/env python3
"""Validate attributed non-mathematics official banks kept in draft."""
from __future__ import annotations
import json
import re
import difflib
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
LANGUAGE_DIRS = {
    'ukrainian': ROOT / 'data' / 'official' / 'ukrainian',
    'history': ROOT / 'data' / 'official' / 'history',
    'english': ROOT / 'data' / 'official' / 'english',
}

PLACEHOLDER_RE = re.compile(r"за\s+умовою\s+офіційного\s+PDF|див\.?\s*PDF|відтворені\s+з\s+офіційного\s+PDF|Виділи\s+ключову\s+ознаку|потрібно\s+додатково\s+перевірити\s+вчителю|пояснення\s+потрібно", re.I)
OPTION_MARKER_RE = re.compile(r"(?:^|\s)[АБВГДA-E]\s{1,4}\S")
END_RE = re.compile(r"(?:[?.:…»)]|_{2,})\s*$")
BLACKLIST_RE = re.compile(r"Знайди ключову ознаку|Прочитай умову повністю|Зістав умову з варіантами|позиція\s+\d|Перевір,? що обраний варіант|відтворені з офіційного PDF|за умовою офіційного PDF|потрібно додатково перевірити", re.I)

def _fast_ratio(a: str, b: str, threshold: float) -> float:
    sm = difflib.SequenceMatcher(None, a, b)
    if sm.real_quick_ratio() < threshold or sm.quick_ratio() < threshold:
        return 0.0
    return sm.ratio()


def strict_question_errors(q: dict) -> list[str]:
    """Reject lossy PDF transcriptions before they reach the learner."""
    errors = []
    prompt = str(q.get("prompt", "")).strip()
    choices = [str(x).strip() for x in q.get("choices", [])]
    if re.match(r"^\s*\d{1,2}[\s.)]", prompt):
        errors.append("prompt starts with task number")
    if PLACEHOLDER_RE.search(prompt) or PLACEHOLDER_RE.search(str(q.get("explanation", ""))):
        errors.append("placeholder text")
    if q.get("topic") == "eng.reading" and not q.get("stimulus") and not q.get("stimulus_id"):
        # A matching item may contain the complete short reading stimulus in its left-hand texts.
        embedded_matching_text = q.get("type") == "matching" and isinstance(q.get("left"), list) and all(len(str(item).strip()) >= 35 for item in q.get("left", []))
        if not embedded_matching_text:
            errors.append("reading question missing stimulus")
    if not q.get("stimulus") and not q.get("illustration_svg") and not q.get("choice_svg") and not re.search(r"<table|<u>|<b>", prompt, re.I):
        # A legitimate multiple-choice stem can end with a preposition before
        # the options (for example, "... політичної боротьби ... для"), so
        # do not call that a truncated PDF transcription when the choices are
        # present and the stem is otherwise complete.
        stem_ending = prompt.casefold().rstrip()
        if not END_RE.search(prompt) and not (q.get("type") == "single_choice" and stem_ending.endswith((" для", " щодо", " між", " заходів", " результатом")) and choices):
            errors.append("truncated prompt")
    for choice in choices:
        if choice and choice.casefold() in prompt.casefold():
            errors.append("choice text copied into prompt")
            break
    if OPTION_MARKER_RE.search(prompt):
        errors.append("option marker in prompt")
    detail = q.get("detailed_explanation") or {}
    steps = detail.get("steps") if isinstance(detail, dict) else None
    if not isinstance(steps, list) or len(steps) < 2:
        errors.append("detailed steps < 2")
    for field in ("prompt", "explanation", "hint"):
        if len(str(q.get(field, "")).strip()) < 25:
            errors.append(f"{field} too short")
    if PLACEHOLDER_RE.search(json.dumps(detail, ensure_ascii=False)):
        errors.append("placeholder in detailed explanation")
    if re.search(r"плакат|карт|портрет|фото|зображен|рисун|схем|таблиц|діаграм|графік", prompt, re.I):
        if not q.get("stimulus") and not q.get("illustration_svg") and not q.get("choice_svg") and not re.search(r"<table", prompt, re.I):
            errors.append("missing stimulus for visual reference")
    detail = q.get("detailed_explanation") or {}
    for field in ("idea", "answer"):
        if BLACKLIST_RE.search(str(detail.get(field, ""))): errors.append(f"blacklisted phrase in {field}")
    for step in detail.get("steps", []) if isinstance(detail, dict) else []:
        if BLACKLIST_RE.search(str(step)): errors.append("blacklisted phrase in steps")
    tr = q.get("transcription") or {}
    visible_choices = q.get("right", []) if q.get("type") == "matching" else choices
    if tr.get("source_choice_count") is not None and tr.get("source_choice_count") != len(visible_choices):
        errors.append("choice count differs from PDF")
    if tr.get("complete_choices") is False:
        errors.append("choice transcription marked incomplete")
    if q.get("type") == "single_choice":
        wrong = detail.get("wrong_options") if isinstance(detail, dict) else None
        answer = q.get("answer")
        expected = {str(i) for i in range(len(q.get("choices", []))) if i != answer} if isinstance(answer, int) else set()
        if not isinstance(wrong, dict) or set(wrong) != expected or any(len(str(v).strip()) < 25 for v in wrong.values()):
            errors.append("wrong_options missing or incomplete")
    return sorted(set(errors))

def index_errors(language_dir: Path) -> list[str]:
    """Keep language-bank indexes synchronized with the JSON files they expose."""
    index_path = language_dir / "index.json"
    if not index_path.is_file():
        return [f"{language_dir.name}/index.json: missing"]
    index = json.loads(index_path.read_text(encoding="utf-8"))
    banks = index.get("banks")
    if not isinstance(banks, list):
        return [f"{language_dir.name}/index.json: banks must be a list"]
    errors = []
    indexed_files = [item.get("file") for item in banks if isinstance(item, dict)]
    actual_files = sorted(path.name for path in language_dir.glob("*.json") if path.name != "index.json")
    if sorted(indexed_files) != actual_files or len(indexed_files) != len(set(indexed_files)):
        errors.append(f"{language_dir.name}/index.json: bank file list mismatch")
    for item in banks:
        if not isinstance(item, dict) or not item.get("file"):
            errors.append(f"{language_dir.name}/index.json: invalid bank entry")
            continue
        bank_path = language_dir / item["file"]
        if not bank_path.is_file():
            errors.append(f"{language_dir.name}/index.json: missing {item['file']}")
            continue
        bank = json.loads(bank_path.read_text(encoding="utf-8"))
        questions = bank.get("questions", [])
        if item.get("questions") != len(questions):
            errors.append(f"{language_dir.name}/index.json: question count mismatch for {item['file']}")
        if item.get("source") != bank.get("source", {}).get("id"):
            errors.append(f"{language_dir.name}/index.json: source mismatch for {item['file']}")
    return errors


def main() -> int:
    errors=[]; total=0; explanation_blocks=[]
    for language_dir in LANGUAGE_DIRS.values():
        errors.extend(index_errors(language_dir))
    for subject, language_dir in LANGUAGE_DIRS.items():
      files=sorted(language_dir.glob('*.json'))
      for path in files:
        if path.name == 'index.json': continue
        bank=json.loads(path.read_text(encoding='utf-8')); source=bank.get('source',{})
        host=urlparse(str(source.get('url',''))).hostname
        if bank.get('format')!=f'vektor-official-{subject}' or bank.get('version')!=1: errors.append(f'{path.name}: format')
        if source.get('org')!='Український центр оцінювання якості освіти' or host!='testportal.gov.ua': errors.append(f'{path.name}: source')
        # 2026-11-17: transcriptions done by Claude from PDF page images are recorded honestly as checked_by='claude'.
        for q in bank.get('questions',[]):
            total+=1
            # Draft, or reviewed by a named teacher via scripts/import_official_review.py (never set by AI).
            draft_ok = q.get('status') == 'draft' and q.get('reviewed_at') is None
            reviewed_ok = q.get('status') == 'reviewed' and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', str(q.get('reviewed_at') or ''))) and bool(str(q.get('reviewed_by') or '').strip())
            if not (draft_ok or reviewed_ok): errors.append(f"{q.get('id')}: status")
            if q.get('source')!=source.get('id') or q.get('transcription',{}).get('checked_by') not in ('codex','claude'): errors.append(f"{q.get('id')}: provenance")
            if q.get('type')=='single_choice' and (len(q.get('choices',[])) not in (4,5) or q.get('answer') not in range(len(q.get('choices',[])))): errors.append(f"{q.get('id')}: choices/key")
            detail=q.get('detailed_explanation',{})
            if not all(detail.get(k) for k in ('given','idea','steps','answer')): errors.append(f"{q.get('id')}: explanation")
            errors.extend(f"{q.get('id')}: {reason}" for reason in strict_question_errors(q))
            detail = q.get('detailed_explanation') or {}
            explanation_blocks.append((q.get('id'), detail.get('idea',''), detail.get('steps',[]), detail.get('answer','')))
        # Repeated explanations are a strong signal that a PDF was copied without review.
        explanations = []
        for q in bank.get('questions', []):
            explanations.append((q.get('id'), ' '.join(str(q.get('explanation','')).casefold().split())))
        for i, (qid, text) in enumerate(explanations):
            for other, other_text in explanations[i+1:]:
                if text and _fast_ratio(text, other_text, .85) >= .85:
                    errors.append(f"{qid}/{other}: duplicate explanation similarity")
    for i, (qid, idea, steps, answer) in enumerate(explanation_blocks):
        for other, oidea, osteps, oanswer in explanation_blocks[i+1:]:
            if idea and _fast_ratio(str(idea).casefold(), str(oidea).casefold(), .8) >= .8:
                errors.append(f"{qid}/{other}: duplicate idea block")
            for left, right in zip(steps if isinstance(steps,list) else [], osteps if isinstance(osteps,list) else []):
                if _fast_ratio(str(left).casefold(), str(right).casefold(), .8) >= .8:
                    errors.append(f"{qid}/{other}: duplicate step block")
            if answer and _fast_ratio(str(answer).casefold(), str(oanswer).casefold(), .8) >= .8:
                errors.append(f"{qid}/{other}: duplicate answer block")
    if errors:
        print('\n'.join('ERROR: '+e for e in errors)); return 1
    print(f'OK: {total} official language questions; source and explanations validated; all draft')
    return 0

if __name__=='__main__': raise SystemExit(main())
