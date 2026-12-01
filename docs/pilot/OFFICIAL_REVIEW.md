# Перевірка офіційних завдань учителем

Це найважливіший крок перед тим, як роздавати «Вектор» учням: жодне завдання не стає «перевіреним» без учителя.

## Для вчителя (≈ 1–2 год на предмет)
1. Відкрий у браузері файл свого предмета (подвійним клацанням, інтернет не потрібен):
   - `docs/pilot/official_review_math.html` — 150 завдань;
   - `docs/pilot/official_review_ukrainian.html` — 60;
   - `docs/pilot/official_review_history.html` — 68;
   - `docs/pilot/official_review_english.html` — 68.
2. Для кожного завдання звір умову й **ключ** з оригіналом УЦОЯО (номер сторінки PDF указано), розгорни «Підказка, розбір…» і прочитай пояснення.
3. Познач **«ок»** або **«виправити»** (для «виправити» обов’язково напиши, що не так і як має бути). Позначки зберігаються в браузері — можна закрити й продовжити пізніше.
4. Натисни **«Завантажити CSV»** і передай файл власникові.

## Для власника
```bash
python3 scripts/import_official_review.py --subject history --file official_review_history.csv --reviewer "Ініціали вчителя" --date РРРР-ММ-ДД
python3 scripts/build_official_review.py
python3 scripts/check_all.py --skip-simulation
```
- «ок» → `status: reviewed`, `reviewed_at`, `reviewed_by`; зміст завдання не змінюється.
- «виправити» → завдання лишається `draft`, коментар — у `review_comment` і в `docs/REVIEW_FIXES.md` для Codex/Claude; після виправлення вчитель перевіряє його ще раз.
- **Увага:** частина регресійних тестів (наприклад, у `tests/test_math_topics_session29.py`, `tests/test_backend.py`) навмисно вимагає `status: draft` для офіційних завдань — щоб ШІ не міг сам поставити «перевірено». Після першого справжнього імпорту ці перевірки треба оновити до «draft або reviewed з `reviewed_by`» (як уже зроблено в `scripts/check_official_languages.py`).
