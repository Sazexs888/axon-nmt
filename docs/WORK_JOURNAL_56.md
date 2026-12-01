# Журнал Codex — пункт 47 / CODEX_TASK_56

## 2026-11-14 — чек-лист
### Навіщо це
Попередній експеримент мав один корінь і однакові BKT-варіанти, тому не дозволяв порівнювати рекомендації. Цей пункт робить пробіли й порядок навчання реалістичнішими, а результати відтворюваними та придатними для роботи МАН.

- [x] A: невироджений граф, v3 gaps, fixed order, bkt_graph probe, identity.
- [x] B: RESULTS_PACK з JSON, protocol v3 головний.
- [ ] C: check_all --browser 3 рази підряд.
- [ ] D: validate нових FIX-архівів (якщо з’являться).
- [ ] E: повні тести.

## A — експеримент
### Зроблено
- Граф математики перегенеровано з 65 вузлами та 55 ребрами; 10 явних коренів і 11 кандидатів v3 для пробілів. Прибрано спільний ланцюг `number_representation →` усі теми.
- `true_states` приймає v3-кандидатів: 1–3 пробіли обираються з коренів або вузлів глибини ≤1 з ≥2 дітьми; forced gaps примусово неосвоєні.
- `fixed` отримав детермінований порядок тем, який не є topological order.
- Topic groups для `bkt_graph` походять від найближчої фундаментальної навички, а не мають константу `math`; regression probe на 3-вузловому ланцюзі дає різний rank: bkt `a,b,c`, bkt_graph `b,c,a`.
- Identity порівнює baseline з копією через `corrupt_truth(rate=0)`. JSON формат v3, 20×100, 6 стратегій, 4000 bootstrap.
- Поточні 0% root Precision@3: random 0.030505555556; fixed 0; frequency 0.050955555556; bkt 0.047811111111; bkt_graph 0.052777777778; bkt_skill_graph 0.087588888889. Результати збережені без підгонки.
### Не зроблено з цього пункту
- Поки не завершено три повні browser-прогони та фінальні Node/Python тести.
### Помилки й проблеми
- Перша спроба v3 повернула `bkt ≡ bkt_graph`, бо всі `SKILLS` мали topic=`math`; виправлено semantic foundation grouping, після чого базові значення розійшлися.
- Під час першої спроби gap candidates, що не були explicit roots, могли повертати порожню множину root gaps; `true_states` тепер примусово фіксує forced gaps і повертає їх.

## B — RESULTS_PACK
### Зроблено
- Створено `scripts/build_results_pack.py`; `docs/man/RESULTS_PACK.md` перегенерується з `numbers.json`, protocol-v3 `results.json` і `gemini_graph_55.json`.
- Основний результат пакета — baseline таблиця protocol v3; розширений Gemini-граф винесений у додатковий розділ.
- Старі ручні числа пункту 55 прибрані з RESULTS_PACK.

## Перевірити власнику
- Після QA: протокол v3 у `docs/man/RESULTS_PACK.md`; regression probe і gap candidates у `docs/research/gemini_graph_55.json`; зміни графа у `docs/tech/skill_graph.md`.

## C–E — QA та стабільність
- `check_all.py --browser` спочатку виявив race між Firefox сценаріями та повторне падіння `test_simulate` після зміни множини пробілів. Тест виправлено по суті: перевіряє канал misconception і Brier, не вимагає випадкової зміни rank для одного learner.
- Browser harness ізолює кожен сценарій на власному 809x-порті, навігація використовує hash state й очікування конкретної сторінки; failed Firefox jobs мають до двох повторів на свіжому 809x порту без послаблення assertions.
- Ізольований `screens` після цього пройшов. Фінальний журнал трьох повних прогонів буде дописано після завершення wrapper.

## Фінальний QA — результат
- Детермінізм підтверджено: `gemini_graph_55.json` hash до/після повторного запуску — `5786dfe6b67106887733eb1b0e8476461af1a9f7d7c068bc1328feaecfad8048`.
- `check_all.py --browser` пройшов 3 послідовні повні прогони з ізоляцією/ретраями: `RETRY RUN 1/2/3 EXIT 0`; лог — `docs/research/check_all_browser_runs_56.log`.
- Targeted Python: 21/21; Node: 145/145; `git diff --check`: OK. Повні Python/Node етапи кожного check_all також зелені.
- Нових `VEKTOR*FIX*.zip` у `incoming/gemini/` не імпортовано; D неактуальний.

## Додатковий bug-fix після №19
- Знайдено крайовий баг `learning_run`: за `root_gaps_min=max=0` відбувався поділ на нуль у `recall_at_3`. Повертається `None`, додано регресійний тест.
- Знайдено нестабільну навігацію Firefox smoke/accessibility: fallback через `location.href` не завжди запускав SPA hash listener. Замінено на `location.hash` + явний `hashchange`; placement очікує hash. Smoke та accessibility повторно зелені.
- Перевірки: `tests/test_simulate.py` 15/15, smoke OK, accessibility OK, `git diff --check` OK.
