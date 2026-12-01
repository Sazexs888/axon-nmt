# Контекст для Codex — «що відбувається і навіщо»

> **Читати на старті КОЖНОЇ сесії** — після `AGENTS.md`, до черги. 5 хвилин читання економлять години роботи навмання.
>
> **Оновлює:**
> - Claude — розділи 1–5, на кожній перевірці;
> - Codex — розділ 6, наприкінці кожної партії.

## 1. Проєкт за 30 секунд
- **Що:** «Вектор» — безкоштовний офлайн-застосунок (PWA) для самостійної підготовки до НМТ з **математики, української, історії України, англійської**.
- **Для кого:** школяр 10–11 класу, часто зі слабкою базою, вчиться з телефона без вчителя.
- **Особливо:** **власник сам за ним вчиться прямо зараз**. Кожна помилка в ключі чи правилі — це його помилка на справжньому НМТ.
- **Далі:** після стабілізації — бета з 10–20 учнями, потім розкрутка.
- **Повний опис:** `docs/PROJECT_CHARTER.md`.

## 2. Де ми зараз (Claude, 2026-11-16)
- **Пункт черги:** 52 — `docs/CODEX_TASK_61.md`, для Codex лишився тільки **D** (зведення стилів помічника). A, B, C зробив Claude.
- **Готово й працює:**
  - англійський пробник 11–22 у форматі НМТ-2026 (Claude, 2026-11-16);
  - офіційні завдання (усі відкриті, включно з англ. НМТ-2024 №17–32, укр. №2, мат. НМТ-2023 №16);
  - банки Gemini (≈ 10 000 записів), пробні варіанти з рисунками (математика) і у форматі НМТ-2026 (англійська 11–22);
  - модель знань, режими тесту, довідники (історія до 2022), картки, улюбленці;
  - курс: 22 уроки + уроки Gemini (англ. 30, історія 45, українська 45); аудит курсу ловить шаблони й повтори прикладів.
- **Слабко / чекає:**
  - 458 завдань з історії ще приховані (вгадуються за довжиною); 214 уже виправив Claude (`incoming/claude/F1/`), решта — Gemini F1 (частини 2–6), вбудовування `scripts/merge_f1_history.py`;
  - теми покриття: джерела й карти з історії, робота з текстом з української, складна коротка відповідь з математики — Gemini F3;
  - складність у банках призначена квотами, а не виміряна.
- **Наступна зупинка:** 🔍 ПРОВЕРКА CLAUDE №24 після D.

## 3. Навіщо кожна частина поточного завдання (`CODEX_TASK_50.md`)
| Розділ | Що робимо | **Навіщо** (це головне) |
|---|---|---|
| A. Теми | контраст усіх, 20–24 без дублів, галерея | 45 тем із повторами плутають; тема без контрасту = учень не бачить тексту. Краще менше, але кожна гарна й читабельна |
| F. BKT | неправильна відповідь з допомогою = звичайна неправильна | інакше застосунок думає, що учень знає тему краще, ніж насправді, і перестає її давати → дірка на іспиті |
| F+. Улюбленці | вільне розміщення, налаштування, бульбашка рухається разом, 11 багів | улюбленець — «обличчя» продукту й вчитель; якщо заважає чи глючить, його вимкнуть, і функція втрачена |
| B. Довідник Gemini | виправити помилки зі списку, злити «Частина 1/2», підключити, історія до 2022 | учень під час тесту відкриває правило; помилка в довіднику = завчене неправильно. Історія ХХ ст. — половина НМТ з історії |
| D. Розбір із картинками | кроки, малюнок завдання з підсвіткою, «Відкрити в довіднику» | **головна ідея власника**: учень не знає, як робити → тисне на улюбленця → бачить зрозумілий розбір саме цього завдання |
| C. Claude API (BYOK) | ключ користувача, без проксі | дає живі відповіді на вільні запитання; сервера в проєкті немає й не буде, тому проксі не варіант — **рішення власника остаточне** |
| E. 12 уроків | переписати вручну | нинішні — один тест на 3 уроки й повтори абзаців; урок має реально вчити 25–30 хвилин |

## 4. Помилки, які вже були — не повторювати
1. **Звіт «готово» за частково зроблене.** Завдання 47–48 зроблені на третину, а позначені ✅ → `AGENTS.md` §1 і §4.
2. **Ігнорування готових матеріалів.** Улюбленців Gemini тричі проігноровано, замість них намальовано емодзі → `incoming/` використовувати першим.
3. **Шаблонний контент.** Той самий мінітест у 3 уроках; «Практика крок за кроком» 9 разів в одному уроці; однакові пояснення.
4. **Контент не за темою або не тією мовою.** Питання про 1648 рік у фонетиці; приклади англійською в історії України.
5. **Перевірка не всього.** Контраст «OK», але скрипт не бачив 26 нових тем. Перевіряти, що перевірка **справді покриває** нове.
6. **Дерево червоне між сесіями.** Контент змінено після зеленого прогону без перебудови маніфестів.
7. **Обхід рішень власника.** Пропозиція проксі замість BYOK після остаточного рішення.
8. **Правка без перечитування.** Довідник правили заміною рядків → «міні- через дефіс», «зобов'язати» без апострофа; тести зелені. Перечитувати контент як учень.

## 5. Глосарій
| Термін | Значення |
|---|---|
| **НМТ** | національний мультипредметний тест (вступ до вишів України) |
| **УЦОЯО** | центр, що укладає НМТ; джерело офіційних завдань |
| **BKT** | Bayesian Knowledge Tracing — модель ймовірності, що учень знає тему (`app.js:recordAnswer`, `model.js`) |
| **Демоваріант** | 8 завдань `m1 m2 e1 e2 u1 u2 h1 h2` — **не чіпати** |
| **«З учителем» / «Як на іспиті»** | режими офіційного тесту: з допомогою або суворий; `session.assisted` |
| **«з допомогою»** | учень відкривав підказку, довідник, помічника чи розв'язок до відповіді; `pick.assisted`, `helpUsed` |
| **Улюбленець** | персонаж-помічник (`app/assistant/pets/`); вчитель під час тесту |
| **Фокус** | режим «Сховати все» на екрані тесту (`focus_tools.js`) |
| **Курс «Освоїти з 0»** | уроки `data/course/<предмет>/*.json` |
| **BYOK** | bring your own key — користувач сам вводить свій ключ Claude API |
| **`draft` / `reviewed`** | статус контенту; `reviewed` ставить тільки вчитель |
| **`incoming/`** | готові матеріали ззовні (Gemini) + `CLAUDE_REVIEW.md` з правками |

## 6. Поточний стан роботи (оновлює Codex наприкінці кожної партії)
```
Дата/час: 2026-11-13
Пункт черги і розділ: 30 E-правки та 31 завершені; зупинка на 🔍 ПРОВЕРКА CLAUDE №8 (повторно)
Що зроблено в цій партії (1–3 рядки): аудит курсу ловить шаблони й перекіс ключів; 12 уроків E та math.equations.03–05 переписано з різними питаннями й позиціями А–Г.
Що далі (наступний конкретний крок): після прийняття Claude — пункт 32, виправлення й підключення банку Gemini №3.
Відкриті проблеми / блокери: банк Gemini має одну зламану українську задачу та історичну підказку; виправляти тільки після перевірки №8 за чергою. Фізичний телефон/TalkBack/VoiceOver не запускався.
Стан перевірок (check_all / node / contrast / browser): `check_all.py --skip-simulation` OK, Python 191.7 с, Node 141/141; audit_course/check_course, контент, довідники, motion/contrast, JS syntax, HMT baseline OK; manifest і review packet оновлено.
```

## Поточний стан роботи — перед ПРОВЕРКА CLAUDE №12 (2026-11-13)
- Довгу партію 33 → 34 → 35 → 36 → 32 завершено без проміжних зупинок.
- Аудит курсу посилено; 9 уроків мають справжні дистрактори, українська/історія розширені, математика стиснута до тематичних секцій.
- Банк Gemini імпортовано в `data/generated/gemini_bank.json` (200 draft), loader і service worker оновлено, тести додано.
- Перед зупинкою виконати повний статичний прогін і browser check, потім зупинитися на `🔍 ПРОВЕРКА CLAUDE №12`. Пункт 37 не розпочинати.
- Повний `check_all.py --skip-simulation` зелений; `--browser` має два FAIL (course reader, motion) через QA, що повертається на `#/home` на 127.0.0.1:8080; решта Firefox етапів OK. Це передано Claude як відкритий ризик.

## Поточний стан роботи — перед ПРОВЕРКА CLAUDE №13 (2026-11-13)
- Пункти 38 → 39 → 40 → 37 виконані.
- Аудит курсу посилено, 22 уроки виправлено; фінальний `audit_course` має 0 помилок, `check_course --allow-incomplete` зелений.
- Browser QA перенесено на 127.0.0.1:8091; course/motion/screens та допоміжні сценарії виправлено.
- Gemini №4: довідник history_part2 злитий, 84 bank2 draft-питання імпортовані й завантажуються; банк3 має skills та захист підказки.
- Наступний крок: зупинка на 🔍 ПРОВЕРКА CLAUDE №13; коміт заборонений. Усі повні перевірки зелені.
- Відкриті обмеження: потрібні ручний телефонний і вчительський предметний проходи.

## Поточний стан роботи — перед ПРОВЕРКА CLAUDE №14 (2026-11-13)
- Пункт 41 A–D завершено без коміту.
- Аудит курсу після ручних правок: 0 помилок, 3 евристичні попередження; маркери й неоднозначні ключі виправлено.
- Додано валідатор та імпортери Gemini 2, multi3 підключено до loader і renderer.
- Повні перевірки: check_all skip-simulation OK, browser OK на 127.0.0.1:8091, Node 145/145, unittest 226/1 skipped, diff check OK.
- Зупинка на 🔍 ПРОВЕРКА CLAUDE №14; коміт заборонений.

## Поточний стан роботи — перед ПРОВЕРКА CLAUDE №15 (2026-11-13)
- Пункт 42 A–D виконано без коміту. Курс має 0 помилок аудиту; додано перевірки KaTeX control chars/doubled slash, російських trap-слів, повторів choice text та регресійні тести.
- Gemini pack2 розпаковано, імпортовано в `data/generated/gemini_pack2.json`: 2830 питань, 11 mock-варіантів, 30 уроків; 40 дефектних ID приховано, sequence hints H1–H8 приховані, записи draft ідентпотентні.
- Додано повний вибір «Пробний НМТ» для 6 математичних і 5 англійських варіантів, таймер за варіантом, localStorage draft, навігацію та відкладений результат.
- Наступний крок: повний фінальний QA і зупинка на `🔍 ПРОВЕРКА CLAUDE №15`; коміт заборонений.
- Відкриті обмеження: потрібна ручна предметна перевірка Claude та фізичний телефонний прохід.

## Уточнення перед ПРОВЕРКА CLAUDE №15 (pack1)
- Власник уточнив імпортувати обидва пакети. У `data/generated/gemini_pack2.json` тепер об’єднано всі 15 архівів pack1 і 4 архіви pack2: 5710 унікальних питань, 11 mock, 30 lessons, 7 references.
- Приховано 182 записи за списками CLAUDE_REVIEW; усі U1 `наголос` і sequence hints приховані. M4 integral/primitive мають `scope: extended` і не потрапляють у exam/diagnostic purposes.
- Фінальні тести: Node 145/145, check_all skip-simulation OK; browser має один FAIL у Firefox accessibility names через QA state `#/home`/`subjectsActive=false`, решта Firefox сценаріїв OK. Це передано на перевірку Claude №15.

## Поточний стан роботи — перед ПРОВЕРКА CLAUDE №16 (2026-11-14)
- Пункт 43 A–E виконано без коміту. Фонетичний check.06 фактично виправлено та перевірено.
- 5710 Gemini-завдань мають ручну source/topic map, валідні теми й skills; BKT оновлює topic і skill keys.
- Пакет розділено в `data/generated/gemini/`; моноліт видалено; subject/mock/reference банки завантажуються лениво.
- Довідники R1–R3 показуються у вкладці «Нові довідники» з пошуком.
- Accessibility та languages browser сценарії OK; перед точкою №16 лишився фінальний повний QA.

## Фінальний handoff — ПРОВЕРКА CLAUDE №16 (2026-11-14)
- Пункт 43 A–E завершено без коміту; 5710/5710 Gemini-питань мають Vektor topic і skills, visible 5528/5528 mapped.
- Split/lazy пакет, BKT skill updates і довідники R1–R3 підключені; check.06 виправлено.
- `check_all --skip-simulation`, Node 145/145, unittest 76/1 skipped, diff check OK.
- Окремі браузерні сценарії на 127.0.0.1:809x (smoke, accessibility, course, motion, screens, languages, math-all) OK.
- Зупинка на `🔍 ПРОВЕРКА CLAUDE №16`; коміт заборонений.

## Поточний стан роботи — перед ПРОВЕРКА CLAUDE №16 (2026-11-14, пункт 44)
- Пункт 44 VEKTOR 2026-11-14 імпортовано без коміту; усі матеріали draft.
- Створено `data/generated/vektor1/`, lazy loader та режими пробників PU/PH.
- Після цього зупинка на `🔍 ПРОВЕРКА CLAUDE №16`.

## Додаткова перевірка після ПРОВЕРКА CLAUDE №16 (2026-11-14)
- Після пункту 44 `check_all --skip-simulation` повторно пройдено після оновлення service-worker manifest; усі етапи OK.
- Нового пункту в черзі немає; очікується перевірка Claude №16.

## Фінальний handoff — ПРОВЕРКА CLAUDE №17 (2026-11-14, пункт 45)
- Пункт 45 A–E виконано без коміту. Усі 1440 математичних Gemini-завдань мають content-sensitive `primary_skill`/skills; створено `data/generated/gemini_math_skills.json`, sample 60 і звіт 29 партій.
- Граф `data/generated/gemini_skill_graph.json` v2: 112 вузлів, 105 ребер, 7 явних коренів; DFS і тест передумов зелені; документ `docs/tech/skill_graph.md`.
- Синтетичне дослідження нового math-графа та чесна Q-matrix sensitivity 5/10/25% у `docs/research/gemini_graph_54.{md,json}`.
- History (8) і Ukrainian (7) банків розбиті на topic chunks з малими індексами; lazy loader та topic маршрути оновлено; рішення в `docs/DECISIONS.md`.
- QA: `check_all.py --browser` один прогін зелений; Python 192.3 с, Node OK, browser усі сценарії OK на 127.0.0.1:8091; `git diff --check` OK.
- Зупинка на `🔍 ПРОВЕРКА CLAUDE №17`; коміт заборонений. Власнику перевірити sample навичок, граф і мобільне завантаження topic chunk.

## Фінальний handoff — ПРОВЕРКА CLAUDE №18 (2026-11-14, пункт 46)
- Пункт 46 A–C завершено без коміту; D (повний QA) виконати перед зупинкою.
- Дослідження виправлено: `scripts/simulate.py` підтримує truth/model Q окремо; `docs/research/gemini_graph_55.{json,md}` — 20×100, парні seed, 6 рекомендаторів, bootstrap CI 4000, sensitivity 5/10/25%; 0% identity check true.
- B: три sample помилки виправлені; solid_units повернуто до елементів/розмірності, додано solid_volume; граф 113 вузлів/106 ребер; sample `docs/review/math_skill_sample_55.md`.
- C: `docs/man/RESULTS_PACK.md` з фактами й шляхами до джерел; старий graph_54 позначений методично неприйнятним.
- Наступний крок: повні `check_all.py --browser`, Node/Python tests, оновити queue row 46 і цей handoff; зупинка на `🔍 ПРОВЕРКА CLAUDE №18`.

## Фінальний handoff — ПРОВЕРКА CLAUDE №18 (2026-11-14)
- Пункт 46 A–D виконано без коміту. Truth/model Q розділено, paired seeds і bootstrap CI 4000 для 6 рекомендаторів; результати та обмеження в `docs/research/gemini_graph_55.{json,md}`.
- Три sample-розмітки виправлено; `solid_units` має початковий сенс, додано `solid_volume`; граф 113 вузлів/106 ребер; sample 60 у `docs/review/math_skill_sample_55.md`.
- `docs/man/RESULTS_PACK.md` містить лише числа й шляхи до джерел.
- QA: manifest/review packet, check_all Python/content/Node/contrast OK; Node 145/145; git diff --check OK. Повний browser прогін мав нестабільні FAIL у math-all/screens/offline; ізольовані повтори на 8092/8093/8094 — 3/3 OK. Це записано як race, перевірки не послаблено.
- Зупинка на `🔍 ПРОВЕРКА CLAUDE №18`; коміт заборонений.

## Фінальний handoff — ПРОВЕРКА CLAUDE №19 (2026-11-14)
- Пункт 47 A–E виконано без коміту. Math graph: 65 nodes/55 edges, 10 explicit roots; v3 gap candidates (roots/depth≤1 with ≥2 children) = 11. `fixed` uses deterministic curriculum order, not topo order.
- `bkt_graph` отримав semantic foundation topic groups; 3-node regression probe differs (`bkt`: a,b,c; graph: b,c,a). Основний прогін зберігає фактичні метрики без підгонки.
- `gemini_graph_55.json` format v3; truth/model Q, paired seeds, identity through rate=0 corruption, CI 4000. Determinism rerun hash comparison logged by command.
- `scripts/build_results_pack.py` generates `docs/man/RESULTS_PACK.md` from protocol-v3 `numbers.json`/`results.json` and gemini JSON; protocol v3 is the main result.
- Browser harness isolates every scenario on separate 809x ports, uses hash navigation and retries failed Firefox jobs on fresh ports. Full `check_all.py --browser` passed 3 consecutive wrapper runs; log: `docs/research/check_all_browser_runs_56.log`.
- Targeted Python tests 21/21, Node 145/145, `git diff --check` OK. No commits.
- Stop at `🔍 ПРОВЕРКА CLAUDE №19`.

## Handoff — ПРОВЕРКА CLAUDE №20 (2026-11-14, пункт 48)
- Захищені Claude-файли ядра не змінювалися в цій партії. `build_sw_manifest.py` виконано: 207 файлів.
- `app/app.js` тепер показує для української/історії/англійської конкретну причину з `wrong_options` або предметний fallback замість універсальної помилки обчислення.
- «Сьогодні» отримало 4 кроки з прогресом, першою незавершеною дією та мобільною QA; додано `daily` сценарій. Повторний `check_all.py --browser --skip-simulation` зелений: manifest, Node/Python, усі Firefox-сценарії, включно з daily.
- `scripts/build_results_pack.py` розширено item difficulty, Spearman, Q-sensitivity, фігурами, конкретними can/cannot bullets і 5 ключовими висновками. `gemini_graph_55.md/json` тепер має емпіричний random baseline, identity check і syllabus-based fixed order; `bkt_graph` probe відрізняється.
- Повні тести: Node 157/157, Python 234 OK (1 skipped). `git diff --check` OK.
- Повний `simulate.py --config docs/sim/config.json` спершу зависав >30 хв через O(n²) edge-candidate побудову при rate=0; додано ранній вихід у `scripts/simulate.py`, повторний прогін ще триває/потрібен для hash compare. Не називати v3 bit-for-bit відтвореним без цього порівняння.
- Комітів немає. Зупинка на `🔍 ПРОВЕРКА CLAUDE №20`; власнику перевірити fixed order, RESULTS_PACK і відтворення.

## Handoff — ПРОВЕРКА CLAUDE №21 (2026-11-15, пункт 49)
- A: P0 виправлено без правок у Claude-owned core: атомарний backup import/rollback/clear, recovery з `{bad}`, усі 21 mock loaders, окремий draft key, 60-хв reverse timer, lesson bounds, SVG pet, local planner date, invalid timestamps, startPractice in-flight dedupe.
- B: `simulate.py` має opt-in `truth_questions`, `gap_candidates`, `fixed_order`; default v3 paths preserved and zero graph-corruption short-circuits. Full protocol hash still not completed; do not claim bit-for-bit reproduction.
- C: history of mock exams, error grouping/similar practice, honest daily thresholds and direct actions added.
- D/E: draft Gemini lessons/cards/vocab loaded lazily; hidden stress deck filtered; references humanized/deduped; matching uses accessible button radios; pet collapsed by default; mobile styles added.
- Browser targeted checks: smoke, exams, mock 21/21, backup, screens, daily, accessibility OK on 127.0.0.1:809x. Node 157/157; Python 234 OK (1 skipped); manifest 208; diff check OK.
- Queue row 49 remains ⚠️ because full v3 hash and one complete wrapper run are not proven. Stop at `🔍 ПРОВЕРКА CLAUDE №21`; no commit.
- Після останнього build manifest `check_all.py --skip-simulation` завершився OK; screens повторено OK після стабілізації навігації QA.

## Handoff — ПРОВЕРКА CLAUDE №21 (2026-11-15, продовження)
- Повний `python3 scripts/check_all.py --browser --skip-simulation` повторено: усі етапи OK, включно з Firefox screens після ізольованих повторів; review packet оновлено, `git diff --check` OK.
- Node: 161/161 OK. Python wrapper OK (1 skipped у попередньому звіті).
- Для B виконано контрольний повтор protocol-v3 pipeline на малій конфігурації (`seed_count=2`, `learners_per_seed=3`, `learning_tasks=30`, bootstrap 20): два `results.json` мають однаковий SHA-256 `6d91914eb9b1cc6b368433d156e538557d8e24157eae7cd4da699b8de8f3f2ae`. Production 35-хвилинний hash все ще не заявляється.
- Queue row 49 оновлено чесно: частково, повний browser OK, production v3 hash не доведено.
- Зупинка на `🔍 ПРОВЕРКА CLAUDE №21`; комітів немає.

## Handoff — після ПРОВЕРКА CLAUDE №21 (2026-11-15)
- Поліпшено runtime `scripts/simulate.py`: кеш індексу питань за навичками й одноразовий topological order; `tests.test_simulate` 15/15.
- Повний `docs/sim/config.json` прогін завершено за 20:21; новий hash `f002eb22d50ec95eb80d9a081b83a38fbf099ac128f70b79b663038b71956828` не дорівнює старому `protocol-v3-own-rank` (`700eea...`), бо старий результат має content/config `2026-11-07.50`/`0.567824`, а поточний `2026-11-10.70`/`0.53808085`. Офіційний файл не перезаписано.
- Контрольний 2×3 прогін детермінований: hash `6d91914eb9b1cc6b368433d156e538557d8e24157eae7cd4da699b8de8f3f2ae`.
- У `docs/TASK_QUEUE.md` немає пункту після 49 або `CODEX_TASK_59.md`; подальша робота потребує нового завдання Claude. Комітів немає.

## Handoff — ПРОВЕРКА CLAUDE №21, продовження (2026-11-15)
- На прохання Claude додано `transition.ready.catch(() => {})` у `app/app.js` і перебудовано service-worker manifest (210 файлів, нові `app/ui/polish.*`, `app/assistant/pet.css`).
- Node suite: 161/161 OK; `app.js` syntax і diff check OK.
- `contrast_audit.cjs` не запускається без npm `playwright`; не змінював аудит.
- Smoke browser двічі FAIL на наявній перевірці порядку daily cards (`practice_was_wrong=True`, очікував `question:m19`); перевірку не послаблював.
- Зупинка на `🔍 ПРОВЕРКА CLAUDE №21`; комітів немає.

## Фінальний handoff — ПРОВЕРКА CLAUDE №22 (2026-11-15, пункт 50)
- `app/app.js`: додано `transition.ready.catch(() => {})`; `app/index.html`: додано відсутній контейнер `#today-plan`; manifest 210 файлів.
- Повний `python3 scripts/check_all.py --browser` зелений: усі статичні, Python, Node, quick simulation, HMT і Firefox-сценарії (включно daily/math-all/screens/offline).
- Node: 161/161; `tests/test_sim_reproducible.py` SHA малого v3.1 OK. Перший unittest знайшов застарілий review packet; після перебудови пакет і Python wrapper OK (1 skipped).
- Ручний аудит `hist_persons` 300 і `hist_monuments` 200: дублікати відсутні. Знайдено й виправлено змішання «Попіл імперій»/«Камена»: правильна «Камена» лишилась в items, «Попіл імперій» (Юрій Клен, 1943–1947) перенесено в uncertain із причиною та джерелами в WORK_JOURNAL_59.md.
- Пункт 50 у TASK_QUEUE позначено ✅. Зупинка на `🔍 ПРОВЕРКА CLAUDE №22`; комітів немає.


## Handoff — ПРОВЕРКА CLAUDE №23 (2026-11-15, пункт 51)
- Бібліотеку пробних варіантів перероблено в секції з фільтром предмета; 8 колонок desktop, 6 tablet, 4 mobile. Додано 52 детерміновані навчальні добірки на предмет із явним draft-статусом.
- Створено `scripts/audit_mock_coverage.py` і `docs/research/mock_exam_inventory_60.json`; ручна перевірка 52×4 варіантів і повні складні математичні набори ще не виконані.
- З бічної панелі прибрано дублікати курсу, карток, шпаргалок, планера, прогресу та журналу помилок; залишено огляд, предмети, тренування, пошук і діагностичний центр. Сторінки доступні через хаб/«Ще». Тренування також прибрано з бічної панелі за уточненням власника; залишені лише Огляд, Мої предмети, Пошук, Діагностичний центр, профіль і картка «Навчання — для всіх».
- Node 165/165, accessibility OK на 8119, motion CSS OK; попередній повний check_all мав FAIL screens через дрібний badge і motion CSS, після виправлення targeted screens і motion пройшли.
- Зупинка на `🔍 ПРОВЕРКА CLAUDE №23`; комітів немає.


## Handoff — ПРОВЕРКА CLAUDE №23 (уточнення sidebar, 2026-11-15)
- Видимий sidebar тепер містить лише Огляд, Пошук і Діагностичний центр; профіль, картка «Навчання — для всіх» і нижній список «ТВОЇ ПРЕДМЕТИ» залишені. «Мої предмети» теж прибрано з верхнього меню.
- Невидимі route targets для `subjects`/`practice` потрібні лише для deep-link та QA, не фокусуються й не відображаються.
- Accessibility 8123 і smoke 8124 OK; Node 165/165. Комітів немає.

## Handoff — ПРОВЕРКА CLAUDE №23, перфекціоністський візуальний аудит (2026-11-15)
- Критичний DOM-дефект у practice: пропущене `</div>` після `.practice-mode-primary` виправлено в `app/index.html`; `#exam-library` і `.practice-layout` тепер прямі діти `#page-practice`.
- Локальні гарнітури підключено через `app/vendor/fonts/fonts.css`, URL шрифтів виправлені відносно каталогу CSS; manifest 210 файлів.
- Сітка пробників переведена на `auto-fit/minmax(130px,1fr)`, проміжні ширини до 1100px складають practice aside вниз, довгі підписи переносяться.
- Node 165/165, motion CSS, syntax і diff check OK. Targeted browser аудит після коректного hash wait проходить; старі screens/appearance/routes race/false-negative зафіксовані у `WORK_JOURNAL_60.md`.
- Ручна перевірка ключів 52×4 і повне експертне ревʼю контенту не виконані; статус пункту 51 лишається частковим.
- Зупинка на `🔍 ПРОВЕРКА CLAUDE №23`; комітів немає.
- Після handoff: offline QA 8151 зелений після `document.fonts.load`; screens 8154 зелений. Motion harness має нестабільність на synthetic pointer/route transition; записано в WORK_JOURNAL_60.md, не маскувати як продуктову функцію.
- Фінальний повний wrapper після виправлень: `check_all.py --browser --skip-simulation` — усі етапи OK, включно Firefox motion/screens/offline; screens пройшов після retry. П'ять незалежних wrapper-прогонів не заявляю.

## Handoff — повторний аудит складності (2026-11-15)
- `generatedExamPool()` у `app/app.js` більше не сортує математику рівень-1→2→3. Він формує NMT-букет 15/3/4, перемішує difficulty і пріоритетно додає складні теми: solids, functions, combinatorics, inequalities, vectors, exponential/logarithmic.
- `qa_browser.py --scenario mock --port 8160` відкрив усі 21 варіант; math-all 375/1440 OK; Node 165/165; content/audit OK.
- Усі Gemini питання залишаються draft; ручна перевірка ключів і повне написання 50+ незалежних експертно перевірених варіантів не заявляються.
- Зупинка після завершення повного wrapper на `🔍 ПРОВЕРКА CLAUDE №23`; комітів немає.
- Повторний повний wrapper після зміни `generatedExamPool()` пройшов повністю: усі етапи `check_all.py --browser --skip-simulation` OK. Зупинка на `🔍 ПРОВЕРКА CLAUDE №23`; комітів немає.

## Поточний стан роботи — після пункту 63 (2026-11-23)
- `docs/CODEX_TASK_63.md` виконано частково: додано `scripts/fit_bkt.py` (Baum–Welch EM, recovery, ієрархічний fit, метрики), підключено п’ять моделей у `compare_fitted_bkt`, додано перевірку цілісності пілотних JSON, інструкцію друзям, fixture-генератор і `scripts/build_pages.py`.
- Протокол до запуску: `docs/research/bkt-fit/PROTOCOL.md`. Числові `results.json`/SHA та browser-перевірки не заявлені, бо Windows-середовище не має доступного Python runtime; `py`/`python` вказують на недоступний WindowsApps stub.
- Node: 308/311; три FAIL записані у `docs/WORK_JOURNAL_63.md` (два через відсутній Python-еталон, один через шлях `C:\C:\...`).
- Параметри продукту не змінювалися: лишається `bkt-v0-assumed`; контент не переведено в `reviewed`.
- Наступний крок: на ноутбуці з Python запустити recovery двічі, перевірити SHA і EM-тести; після цього прогнати synthetic pilot analysis, `check_all --skip-simulation`, Node та browser Pages smoke. Не називати пункт готовим до цих перевірок.
- Повний журнал: `docs/WORK_JOURNAL_63.md`.

## Поточний стан роботи — після встановлення Python (2026-11-23)
- Python 3.13.17 встановлено, `.venv` створено, backend/dev dependencies встановлено.
- Нові локальні перевірки: py_compile OK; `tests.test_fit_bkt` 4/4; `tests.test_pilot_analysis` 5/5; synthetic pilot analysis 5 учасників/120 спроб OK; Pages build OK.
- Recovery 5×3×3×20 ще не завершений через довгий EM runtime; `docs/research/bkt-fit/results.json` не заявляється.
- Наступний крок: оптимізувати або розпаралелити recovery, запустити його двічі для SHA, потім `check_all --skip-simulation` и browser smoke. Параметри застосунку не змінювати до чесного порівняння на реальному пілоті.

## Поточний стан роботи — після задачі 65 (2026-11-25, Claude Code)
- Етапи 1–6 `docs/CLAUDE_CODE_TASK_65.md` зроблено. Звіт: `docs/WORK_JOURNAL_65.md`, живий пілот: `docs/pilot/LIVE_CHECK_2026-11.md`.
- Інструменти на ноутбуці (портативно, `%LOCALAPPDATA%\Programs\dev-tools`): Node 26.13.1, PortableGit 2.56.1, Firefox 161, geckodriver 0.37.1, Lighthouse 12.8.2; pytest у Python 3.13. Шляхи — у PATH користувача.
- Перевірки: Node 368/368; pytest 279 + 1423 subtests; `check_all.py --browser` 111 OK (10/10 Firefox), HMT SKIP.
- Етап 7 (27.11.2026): на GitHub опубліковано `4547056` і `5af2211` (фікс 404 ілюстрацій уроків у Pages-збірці), обидва workflow success. Клон для публікації — `C:\AXON-repo`; push лише з `-c credential.helper= -c credential.helper=manager` або у вкладці термінала автора.
- Відкрите: лічильник «Надіслано в базу дослідження» на живому сайті не перевірено (потребує вступу в пілот); автор підтверджує рядки P29 у Supabase; ручна перевірка `start_axon.bat` офлайн; знахідки контенту в `OWNER_NOTES.md` (2026-11-25).
- Список файлів для публікації: `docs/WORK_JOURNAL_65.md`, розділ «Файли для публікації».

## Поточний стан роботи — задача 66 (28.11.2026, Claude Code)
- Аудит №25: `docs/CLAUDE_AUDIT_25.md`. Завдання: `docs/CLAUDE_CODE_TASK_66.md`. Звіт і переоцінка: `docs/WORK_JOURNAL_66.md`.
- Етапи 1–5 зроблено. Оцінка **93/100** (була 67,5). Стеля без учителя (1d) і без фізичного телефона — 95.
  - 1b = 8: три незалежні вибірки (seed 67/68/69) дали 2/1/2 дефекти з 40. Знайдене виправлено, але частка дефектів у банках Gemini/vektor1 — близько 4 %.
  - Наступний крок для 95: систематичний прохід банків за типами вад (див. `OWNER_NOTES.md`, «Знайдено Claude Code — 2026-11-28»).
- Курс: 178 уроків за стандартом (математика 50, історія 41, українська 42, англійська 45).
  - Нові уроки збираються зі специфікацій: `py scripts/build_course_lessons.py data/course_specs/<batch>.py`, перевірка `--check`.
  - JSON уроків руками не редагувати: `tests/test_course_specs.py` порівнює їх із чистою збіркою.
- Код: модулі коду ≤ 400 рядків. Файли персонажів `pets/<id>.js` — піксельні дані. Аудит приймачів: `node scripts/audit_html_sinks.mjs`, таблиця `docs/HTML_SINKS.md`.
- Вибірка контенту: `py scripts/sample_content.py --seed N --per-subject 10 --out tmp/...`; щоразу брати новий seed.
- Перевірки 28.11: `check_all --browser` 132 OK + HMT SKIP, Node 570/570.
- Публікація: через клон `C:\AXON-repo` (подробиці — `WORK_JOURNAL_66.md`, «Публікація»). Зупинка: 🔍 ПРОВЕРКА CLAUDE №26.

## Поточний стан роботи — задача 67 (28.11.2026, Claude Code)
- Систематичний прохід банків вправ: 259 виправлень, звіт `docs/WORK_JOURNAL_67.md`.
- Інструменти: `py scripts/find_item_defects.py [--unreviewed] [--rule …]` (7 евристик); рішення щодо не-вад — `data/qa/item_defects_reviewed.json`; правки контенту — `data/qa/item_fixes_67*.json`, застосування `py scripts/apply_item_fixes.py` (`--check`). Банки JSON вручну краще не правити: скрипт зберігає форматування байт-у-байт.
- Тест `tests/test_item_defects.py`: новий прапорець без рішення валить тест — тоді виправити завдання або додати рішення з причиною.
- 1b: seed 7067 — 0, seed 7068 — 2 дефекти → 8 за правилом останньої вибірки (сукупно 2/80 → 9). Решта вад — фактичні (історія) і орфографічні пастки (українська): потрібна вичитка вчителем.

## Поточний стан роботи — задачі 68–69 (28.11.2026, вечір, Claude Code)
- 68: акаунт без пароля (фраза з 12 слів, шифрування на пристрої; `supabase/account_vault.sql` виконано в Supabase, наскрізно перевірено). Журнал: `docs/WORK_JOURNAL_68.md`.
- 69: стратегія `root_frontier` — типова поза пілотом.
  - Дослідження: `docs/research/root-frontier/` (преєстрація, frozen.json, results.json, curve.json); відтворення: `py scripts/research_root_frontier.py dev|test|curve --data-root <знімок 625781c>`.
  - Робота МАН: п. 3.3, додаток Г (генерується `scripts/build_root_frontier_appendix.py`).
  - Обсяг основного тексту — рівно 20 с., резерву немає: будь-яке додавання вимагає рівного скорочення.
  - Журнал: `docs/WORK_JOURNAL_69.md`.
- Відкрите: `tests/test_sim_reproducible.py` залежить від `math_items.json`/`seed_content.json`. Сесія 67 записала, що він падав, поки ці файли перезаписували; після відновлення файлів — див. результат `check_all` у журналі 69.
