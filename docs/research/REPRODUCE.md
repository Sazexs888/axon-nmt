# Відтворення дослідницьких артефактів

Усі симульовані результати — синтетичні, не містять даних учнів. Для повторення повного прогону (20 seeds × 200 синтетичних учнів на seed, bootstrap=1000) виконай:

```bash
python3 scripts/simulate.py --config docs/sim/config.json --out docs/research/protocol-v3.1
python3 scripts/build_results_pack.py
# очікуваний SHA-256 docs/research/protocol-v3.1/results.json:
# f002eb22d50ec95eb80d9a081b83a38fbf099ac128f70b79b663038b71956828
```

Повний симулятор створює таблиці й SVG; `build_research_materials.py` будує реєстр чисел, PNG (300 dpi) та рисунок офіційного P-value проти модельної P(correct). Модельний прогноз використовує 5000 відтворюваних синтетичних профілів, Q-рядок кожного завдання та параметри slip/guess. Spearman з bootstrap CI описує лише узгодженість у малій вибірці n=22; це не IRT і не калібрування.

PNG рендеряться Firefox у висоту, що відповідає SVG-холсту, без зайвої нижньої області. Усі джерела, seed і параметри записані у `numbers.json`; дані не є результатами пілоту.

Прогін займає ≈11 хв на одному ядрі. Попередня публікація `protocol-v3-own-rank/` збережена для порівняння; відхилення v3.1 від неї описані в `docs/man/RESULTS_PACK.md` («Відтворюваність»).

## Навчання параметрів BKT (CODEX_TASK_63)

Протокол зафіксовано до запуску в `docs/research/bkt-fit/PROTOCOL.md`. Відтворення:

```text
py scripts/fit_bkt.py --recovery --seed 1 --out-dir docs/research/bkt-fit
```

Запускайте з кореня проєкту. Команда генерує recovery (EM і grid), синтетичне прогнозне порівняння п’яти моделей, JSON, звіт і дві SVG-фігури:

```bash
py scripts/fit_bkt.py --recovery --seed 1 --out-dir docs/research/bkt-fit
py scripts/build_results_pack.py
```

Після підтвердженого повного запуску повторний SHA-256 `docs/research/bkt-fit/results.json` має збігатися. Для перебудови прогнозного порівняння і звіту на вже отриманому recovery JSON (без повторного дорогого recovery) можна виконати `py scripts/fit_bkt.py --reuse-recovery --seed 1 --out-dir docs/research/bkt-fit`; фінальний артефакт усе одно відтворюється першою командою з нуля. Recovery синтетичний і не є даними учнів. Прогнозна синтетика генерується окремою BKT-моделлю: `simulate.py` моделює вибір рекомендацій, а не послідовності відповідей.

Стенд пілотного імпорту перевіряється так:

```bash
py scripts/build_pilot_fixture.py --out tests/fixtures/pilot_synthetic
py scripts/analyze_pilot.py --input-dir tests/fixtures/pilot_synthetic --out-dir docs/research/pilot-friends-synthetic --seed 1 --min-attempts 20
```

Отриманий звіт має бути позначений `СИНТЕТИЧНІ ДАНІ — НЕ РЕЗУЛЬТАТ ПІЛОТУ`.


Перевірено 25.11.2026 (протокол v1.2): SHA-256 `docs/research/bkt-fit/results.json` = `b662d931da9c47e6afe9f85ad31370b7567f52d31a5a0e211971054cae8a83c5`; повторний запуск дав ідентичний файл. Повний recovery (5 наборів × 9 клітинок × 20 seed) на 4 ядрах триває десятки хвилин.

Перевірено 25.11.2026, задача 65 (Windows 11, Python 3.13.17; еталон отримано раніше). Повний recovery з нуля: `py scripts/fit_bkt.py --recovery --seed 1 --out-dir tmp/bktrun_check`. Порівняння скриптом `py scripts/compare_bkt_recovery.py docs/research/bkt-fit/results.json <новий results.json>` (точна рівність чисел, без допуску): блок `recovery` **збігається повністю** (45 клітинок; SHA-256 канонічного JSON блоку `5a15fd974982b87b0748dfa0648165eefa8f2ea5cfe42e3e3b49ff76540a55e0` в обох). Увесь файл спершу відрізнявся лише кінцями рядків: на Windows `write_text` писав CRLF (SHA-256 `94874410557ce3946d14faba8aad959ac86bf170c2d6c385af434fe558b29a72`). **Виправлено**: `scripts/bkt_research.py` і `scripts/simulate.py` пишуть LF явно (`newline="\n"`). Після виправлення `--reuse-recovery` дав файл, ідентичний еталону: SHA-256 `b662d931da9c47e6afe9f85ad31370b7567f52d31a5a0e211971054cae8a83c5` в обох.

## Чутливість до λ, ваги графа й міток типових помилок (МАН, п. 3.3, додаток В) — 27.11.2026

`py scripts/research_graph_sensitivity.py --out docs/research/graph-sensitivity` — базовий сценарій протоколу v3.1 (той самий `docs/sim/config.json`), стратегія `bkt_skill_graph`, 20 seed × 200 учнів, змінюється один чинник за раз. Константи симулятора винесено в `GRAPH_DECAY`, `GRAPH_WEIGHT`, `TOPIC_STATE_WEIGHT`, `MISCONCEPTION_TRUTHFUL`; значення за замовчуванням збігаються з v3.1, що перевірено відбитком SHA-256 вибірки прогонів до й після рефакторингу (однаковий) і тестом `tests/test_graph_sensitivity.py` (вага 0 побітово дорівнює стратегії `bkt`). SHA-256 `results.json`: `de57eb810a12edfcda88ab8209714c1c7b87a8641831bb6b17461f832c734eb0`.

## Перевірка на реальних даних ASSISTments 2009–2010 (МАН, п. 3.5) — 27.11.2026

Дані не поширюються (умови ASSISTments): завантажити виправлену версію за посиланням зі сторінки набору (див. `docs/research/real-assistments/PROTOCOL.md`), SHA-256 файла `162ef8d2…e5da`, покласти в `tmp/external/assistments2009/skill_builder_corrected.csv`. Потім:
`py scripts/research_real_assistments.py --data tmp/external/assistments2009/skill_builder_corrected.csv --only r2` (≈ 1 хв), `... --only r1` (≈ 45 хв на одному ядрі), `py scripts/research_real_assistments_h2.py --data <той самий файл> --results docs/research/real-assistments/results_r1.json`. Тести: `tests/test_real_assistments.py`.

## Розширена перевірка графа, офлайн-оцінювання та темний «корінь-фронтир» (МАН, п. 3.3, 3.6, додатки Б, Д) — 29.11.2026

- Розширена перевірка 20 передумов (протокол `docs/research/real-assistments/PROTOCOL_R2_EXT.md`):
  `py scripts/research_real_assistments_r2_ext.py` → `docs/research/real-assistments/results_r2_extended.json` (SHA-256 `e0308e9c770ba1a13e0d8e7805a398c5eac1e6b67ef2a969a7857e9a0645ec4c`).
- Офлайн-оцінювання стратегій на реальних логах (протокол `docs/research/real-offline/PROTOCOL.md`):
  `py scripts/research_real_offline_recs.py` → `docs/research/real-offline/results.json` (SHA-256 `7139c47bd7ee3c0c91b4adb4f973e1374c5afb42d4e02c06554067c8ac68a403`).
- «Корінь-фронтир» на рівні 15 тем застосунку (протокол `docs/research/root-frontier/TOPIC_PREREG.md`, dev `101–110`, тест `401–420`):
  `py scripts/research_root_frontier_topics.py` → `docs/research/root-frontier/results_topics.json` (SHA-256 `e64d3de706a2e0b1b8577d7cbe3235e088cef29c4f7751d39e548d0d29dda975`).
- Автоматичні тести нових артефактів: `py -m pytest -q tests/test_real_offline_and_topics.py`.
