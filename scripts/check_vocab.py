#!/usr/bin/env python3
"""Structural/quality gate for the progressively curated English vocabulary set."""
from __future__ import annotations
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VOCAB_PATH = ROOT / 'data/english/vocab_1000.json'
SEED_PATH = ROOT / 'data/seed_content.json'
TOKEN = re.compile(r"(?<![A-Za-z])([A-Za-z]+(?:['’-][A-Za-z]+)?)(?![A-Za-z])")
SUPPORTED_TOPICS = {'education', 'work', 'travel', 'health', 'technology', 'society', 'environment', 'science'}


def validate_vocab(vocab: dict, source_ids: set[str]) -> list[str]:
    errors: list[str] = []
    if vocab.get('format') != 'vektor-english-vocabulary' or vocab.get('version') != 1:
        errors.append('невідома схема словника')
    words = vocab.get('words')
    if not isinstance(words, list):
        return errors + ['words має бути списком']
    ids: set[str] = set()
    lemmas: set[str] = set()
    english_examples: set[str] = set()
    ukrainian_examples: set[str] = set()
    topic_counts: dict[str, int] = {}
    for i, row in enumerate(words, 1):
        label = str(row.get('id', f'рядок {i}'))
        word = row.get('word')
        if not isinstance(word, str) or not word.strip(): errors.append(f'{label}: порожнє слово')
        elif word.casefold() in lemmas: errors.append(f'{label}: повтор леми {word}')
        else: lemmas.add(word.casefold())
        if label in ids: errors.append(f'{label}: повторний ID')
        ids.add(label)
        if row.get('pos') not in {'noun', 'verb', 'adjective', 'adverb', 'preposition', 'pronoun', 'determiner', 'conjunction', 'auxiliary', 'phrase'}:
            errors.append(f'{label}: некоректна частина мови')
        ua = row.get('ua')
        if not isinstance(ua, list) or not ua or any(not isinstance(x, str) or not x.strip() for x in ua): errors.append(f'{label}: немає українського значення')
        if row.get('level') not in {'A2', 'B1', 'B2'}: errors.append(f'{label}: некоректний рівень')
        if row.get('status') != 'draft' or row.get('reviewed_at') is not None: errors.append(f'{label}: словник має лишатися draft')
        source = row.get('source')
        if source not in source_ids: errors.append(f'{label}: джерело не знайдено ({source})')
        if source == 'owner-hmt-notes-2026' and row.get('also_in_owner_material') is not True:
            errors.append(f'{label}: матеріал власника не позначено also_in_owner_material')
        rank = row.get('freq_rank')
        freq_source = row.get('frequency_source')
        if rank is not None and (not isinstance(rank, int) or rank < 1 or freq_source not in source_ids): errors.append(f'{label}: некоректний частотний ранг/джерело')
        if rank is None and freq_source is not None: errors.append(f'{label}: rank source вказано без рангу')
        example = row.get('example_en')
        if not isinstance(example, str) or len(example.split()) < 4: errors.append(f'{label}: надто короткий англійський приклад')
        else:
            normalized_example = ' '.join(example.casefold().split())
            if normalized_example in english_examples:
                errors.append(f'{label}: повтор англійського прикладу')
            english_examples.add(normalized_example)
            valid_forms = {str(word).casefold(), *(str(x).casefold() for x in row.get('forms', []))}
            if not any(token.casefold() in valid_forms for token in TOKEN.findall(example)):
                errors.append(f'{label}: приклад не містить лему або задекларовану форму')
        if not isinstance(row.get('example_ua'), str) or not row['example_ua'].strip(): errors.append(f'{label}: немає перекладу прикладу')
        else:
            normalized_translation = ' '.join(row['example_ua'].casefold().split())
            if normalized_translation in ukrainian_examples:
                errors.append(f'{label}: повтор українського перекладу прикладу')
            ukrainian_examples.add(normalized_translation)
        topic = row.get('topic')
        if not isinstance(topic, str) or not topic: errors.append(f'{label}: тема відсутня')
        elif topic not in SUPPORTED_TOPICS: errors.append(f'{label}: невідома тема колоди ({topic})')
        else: topic_counts[topic] = topic_counts.get(topic, 0) + 1
    for topic, count in topic_counts.items():
        if count < 4: errors.append(f'{topic}: для cloze-вправи потрібно щонайменше 4 слова, зараз {count}')
    target = vocab.get('target_count', 1000)
    if not isinstance(target, int) or target < 1: errors.append('target_count має бути додатним цілим числом')
    return errors


def main() -> int:
    vocab = json.loads(VOCAB_PATH.read_text(encoding='utf-8'))
    seed = json.loads(SEED_PATH.read_text(encoding='utf-8'))
    source_ids = {row.get('id') for row in seed.get('sources', [])}
    errors = validate_vocab(vocab, source_ids)
    if errors:
        print('\n'.join(f'ERROR: {error}' for error in errors))
        return 1
    count = len(vocab['words'])
    print(f'OK: {count}/{vocab.get("target_count", 1000)} слів; {len({x["word"].casefold() for x in vocab["words"]})} унікальних лем; усі картки валідні й draft')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
