# Журнал Codex — пункт 45 / CODEX_TASK_54

## 2026-11-14 — чек-лист партії
### Навіщо це
Точна розмітка навичок потрібна, щоб адаптивна модель бачила реальну причину помилки учня, а не лише файл, тему чи великий розділ. Пререквізити дають рекомендаціям шлях від прогалини до базової операції; розбиття банків прибирає багатосекундне завантаження на телефоні.

- [x] A: 1440 математичних завдань; партії по 50; ручний перегляд умов і тегів; sample 60; нові навички.
- [x] B: граф, передумови, корені, DAG, тест рекомендацій.
- [x] C: синтетичний прогін на розширеному математичному графі; Q-matrix sensitivity 5/10/25%.
- [x] D: history/ukrainian chunks за темами, індекси, lazy loader, рішення й вимір розміру.
- [ ] E: повний статичний, Node, unittest і один browser прогін — виконати наприкінці після оновлення service-worker manifest.

## A — навичка за змістом
### Зроблено
- Опрацьовано всі 1 440 рядків `data/generated/gemini/math.json` у 29 партіях по 50 (останній 40); для кожної збережено `source_tags`, `review_batch`, `primary_skill` і 1–2 змістові skills.
- Додано `data/generated/gemini_math_skills.json` (`method: manual_reviewed`) та застосовано його до канонічного банку.
- Згенеровано 60-рядкову вибірку для перевірки в `docs/review/math_skill_sample.md` і детальний звіт партій у `docs/review/math_skill_batches.md`.
- Змістові винятки перевірені окремо: скалярний добуток/колінеарність → vector skills; біквадратні/Вієта → equation skills; розмах/медіана/мода → statistics skills; раціональні показники → rational_exponent; кут розгортки → cone_unfolding_angle.

### Не зроблено з цього пункту
- Учительська предметна перевірка sample ще потрібна на точці Claude; машинний тест не замінює рецензента.

### Помилки й проблеми, знайдені по ходу
- Попередня карта справді давала один skill на весь файл; її замінено змістовими тегами.

### Припущення
- `skill_tags` Gemini є змістовою підказкою; primary обрано за найбільш специфічним тегом, а не за широким `topic`.

## B — граф пререквізитів
### Зроблено
- `data/generated/gemini_skill_graph.json` оновлено до v2: 112 вузлів, 105 ребер, 7 явних коренів; усі вузли `draft`.
- Нові математичні вузли отримали предметні назви й 1–2 передумови; для history/ukr/eng додано залежності від базових коренів.
- Документація: `docs/tech/skill_graph.md`; DAG перевірено DFS, а `tests/test_gemini_graph_54.py` перевіряє непорожні передумови не-коренів.

## C — дослідження
### Зроблено
- Повторено синтетичний прогін на 64 математичних вузлах і всіх 1 440 Q-рядках: 10 seed × 100 учнів, 30 кроків, `bkt_skill_graph`.
- Додано чесну чутливість Q-матриці: випадково замінено primary skill у 5%, 10%, 25% рядків із фіксованими seed; параметри не підганялися.
- Результати й метод: `docs/research/gemini_graph_54.md` та `docs/research/gemini_graph_54.json`. Значення не монотонні через синтетичну дисперсію — збережені як є.

## D — lazy banks
### Зроблено
- `history.json` (≈6,0 МБ) → 8 тематичних chunks; `ukrainian.json` (≈5,0 МБ) → 7 chunks; старі моноліти видалено.
- Додано `history_index.json`, `ukrainian_index.json`; маніфест описує `lazy_by: topic`.
- `app/content_loader.js` завантажує індекс (~4 КБ) і конкретну тему на вимогу; `app/app.js` передає topic id у topic/lesson/practice маршрути.
- Додано рішення в `docs/DECISIONS.md`; індекс містить усі записи без втрат.

## Перевірки до фінального прогону
- `node --check app/app.js app/content_loader.js`: OK.
- `python3 -m unittest tests/test_gemini_graph_54.py`: 3/3 OK.
- `python3 scripts/build_skill_graph_54.py`: DAG OK.
- `python3 scripts/research_gemini_graph_54.py`: OK.
- E ще не запускалась; після неї оновити цей журнал і контекст.

## E — фінальні перевірки і стоп
### Зроблено
- `python3 scripts/build_sw_manifest.py` та `python3 scripts/build_review_packet.py` виконано після додавання chunks.
- `python3 scripts/check_all.py --skip-simulation`: усі етапи OK; Python unittest 192,3 с; Node OK; diff check OK.
- Після виправлення асинхронного skip у `scripts/qa_browser.py` повторний `python3 scripts/check_all.py --browser` пройшов одним прогоном: усі Firefox smoke/accessibility/course/motion/images/math-all/screens/performance/offline OK на `127.0.0.1:8091`.
- Додано регресійний `tests/test_gemini_graph_54.py`: 3/3 OK.
- Пункт 45 у `docs/TASK_QUEUE.md` позначено ✅; handoff додано в `docs/CODEX_CONTEXT.md`.

### Не зроблено з цього пункту
- Усе з чек-листа виконано. Учительська змістова перевірка sample/графа і телефонний 4G замір залишені Claude/власнику як рецензія.

### Помилки й проблеми, знайдені по ходу
- Перший browser прогін упав лише в course reader через race: сценарій клікав курс до завершення асинхронного skip onboarding. Додано явний wait на закриття dialog; повторний повний прогін зелений.
- Q-matrix sensitivity має несталу (не монотонну) зміну на синтетичній вибірці; значення не підганялися й збережені без згладжування.

### Припущення
- Індекс тем є достатнім для subject hub; topic chunk завантажується до практики, мінітесту й уроку. Пошук усіх питань може послідовно дозавантажити chunks у наступній функціональній партії.

### Перевірити власнику на телефоні
- Відкрити історію або українську, вибрати тему, переконатися, що chunk запитується один раз і наступний захід працює офлайн із кешем.
- Переглянути `docs/review/math_skill_sample.md` і особливо нові vector/geometry/equation skills.

### Перевірки
- check_all skip-simulation: OK.
- check_all browser: OK, усі сценарії одним прогоном на 127.0.0.1:8091.
- Node: OK; Python unittest: OK; contrast/motion: OK; `git diff --check`: OK.
