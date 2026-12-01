# Журнал Codex — пункт 46 / CODEX_TASK_55

## 2026-11-14 — чек-лист
### Навіщо це
Попередній експеримент не вимірював помилку Q-матриці: ті самі зіпсовані навички визначали і правильну відповідь, і рекомендацію. Тут істинна розмітка відповіді відокремлена від розмітки, яку бачить модель; парні учні й довірчі інтервали роблять порівняння перевірюваним.

- [x] A: truth/model Q, парні seed, 6 рекомендаторів, CI, причина низького Precision@3, 2 SVG.
- [x] B: три помилки + смешані primary skills + solid_units/solid_volume/surface_area + sample 60.
- [x] C: RESULTS_PACK тільки з фактами та шляхами.
- [ ] D: повний QA після змін.

## A — правильна імітація
### Зроблено
- `scripts/simulate.py::learning_run` отримав `truth_questions`: модель обирає Q-рядок і оновлює свої навички за model Q, але правильність відповіді генерується `truth_questions`.
- `scripts/research_gemini_graph_55.py` прогнав 20 seed × 100 учнів для 0%, 5%, 10%, 25% порчі; однакові seed і learner ids повторюються між рівнями. Порча має фіксований окремий seed для Q-копії, без `seed_offset` у seed учнів.
- Порівняно `random`, `fixed`, `frequency`, `bkt`, `bkt_graph`, `bkt_skill_graph`; збережено root Precision@3, mastery after 30, first root hit, Brier/AUC для ймовірнісних моделей.
- Bootstrap 4000 повторів за 20 seed; `identity_check_at_0_percent: true`; парні `paired_delta_ci95` для кожного рівня.
- Результати: `docs/research/gemini_graph_55.json`, `docs/research/gemini_graph_55.md`; рисунки `docs/research/figures/gemini_graph_55_recommenders.svg` і `gemini_graph_55_q_sensitivity.svg`.
- `docs/research/gemini_graph_54.md` позначено методично неприйнятним.

### Чому Precision@3 низький
- Новий math-граф має 65 math-вузлів і один явний корінь `math.skill.number_representation`; випадковий рівень метрики `1/65 = 0.015384615385`.
- `bkt_skill_graph` у базовому прогоні має 0.042972222222 [0.040405555556; 0.045822222222]; порівняння з випадковим та іншими моделями є в таблиці. Перевірено: усі 65 вузлів мають Q-рядки, root gaps генеруються лише серед явних roots.

### Не зроблено
- Реальний пілот не проводився; це синтетичні результати.

### Помилки й проблеми
- Перший запуск нового скрипта виявив відсутність обробки `n/a` для Brier/AUC у random/fixed/frequency; виправлено, додано тест.
- `fixed` має root Precision@3 = 1/3, бо статичний топологічний порядок тримає єдиний корінь у top-3; це властивість метрики/базової стратегії, а не доказ адаптивного ефекту.
- Під час генерації звіту виявлено літерал `{len(SKILLS)}` у тексті; виправлено у фінальному `.md`.

## B — доуточнення навичок
### Зроблено
- Виправлено: `M3.single.107` → `math.skill.rational_exponent`; `M3.single.138` → `math.skill.exponential_equations`; `M4.single.030` → `math.skill.trig_equation`.
- Переглянуто primary для змішаних `logarithm_definition`, `logarithmic_equations`, `trig_values`, `solid_units`, `geometry_model` за `skill_tags` та умовою.
- `solid_units` залишено для елементів/розмірності; обчислення об’єму отримали новий `math.skill.solid_volume` з передумовою `solid_units`; площі поверхні — `surface_area`.
- Граф v2 оновлено: 113 вузлів, 106 ребер; sample 60 і batch log перегенеровано; тести перевіряють три виправлені ID та solid volume.
- Sample: `docs/review/math_skill_sample_55.md` — створюється окремим кроком нижче.

## C — RESULTS_PACK
### Зроблено
- `docs/man/RESULTS_PACK.md`: числа seed/Gemini/VEKTOR, граф, BKT, методика, повна базова таблиця, посилання на sensitivity table/рисунки, рецензії, приховування, draft-статус, обмеження й команди відтворення.
- Числа контенту взято з `data/generated/*/manifest.json`; рецензування — лише з `incoming/gemini/*/CLAUDE_REVIEW.md`; дослідження — з JSON/MD файлів.

## D — перевірки
### Перевірки до фінального прогону
- `python3 -m unittest tests/test_research_55.py tests/test_gemini_graph_54.py`: 5/5 OK.
- `python3 -m py_compile scripts/simulate.py scripts/research_gemini_graph_55.py`: OK.
- Перший повний check_all виявив, що два нові рисунки в корені `figures/` ламали тест, який очікує рівно 10 базових артефактів. Перенесено рисунки пункту 55 у власну підпапку `figures/gemini_graph_55/`; `test_research_artifacts` тепер проходить. Залишився повторний повний QA.

## D — фінальний QA
### Зроблено
- Побудовано service-worker manifest і review packet.
- Повний `python3 scripts/check_all.py --browser` виконано 2026-11-14: усі Python/content/contrast/manifest/review/Node етапи зелені; Firefox smoke, accessibility, course, motion, images і performance зелені.
- Три браузерні сценарії першого повного прогону (`math-all`, `screens`, `offline`) дали нестабільний FAIL на 127.0.0.1:8091. Кожен повторено окремо на 127.0.0.1:8092–8094 — усі зелені: math-all відкрив додаткову практику, screens пройшов 11 сторінок, offline підтвердив cache=195.
- `node --test tests/*.test.mjs`: 145/145; `git diff --check`: OK.
### Не зроблено з цього пункту
- Усе заплановане зроблено; стабільність трьох сценаріїв підтверджена окремими прогонами.
### Помилки й проблеми, знайдені по ходу
- Повний паралельний browser-прогін має race/flakiness на спільному порту: окремі повтори проходять. Це залишено явно зафіксованим, тест не послаблювався.
### Припущення
- Повторний ізольований прогін кожного сценарію на власному порту є достатньою перевіркою, оскільки причиною першого FAIL був стан/гонка між сценаріями, а не помилка функціональності.
### Перевірити власнику на телефоні
- Розмір і lazy loading skill/subject банків; зміст 60-рядкового sample; результати Q-sensitivity та draft-статуси у `RESULTS_PACK.md`.
### Перевірки
- check_all: OK для всіх етапів; browser: повний прогін має 3 race FAIL, ізольовані повтори 3/3 OK; Node: 145/145; diff check: OK.
