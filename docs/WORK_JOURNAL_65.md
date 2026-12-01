# Робочий журнал 65 — 25.11.2026 (виконує Claude Code на ноутбуці автора)

Завдання: `docs/CLAUDE_CODE_TASK_65.md`. Правила якості — `AGENTS.md`. Резервні копії змінених файлів лежать у `tmp/backup_65/`.

## 0. Підготовка середовища

**Навіщо.** На новому ноутбуці не було Node.js, Git, pytest, Firefox і geckodriver. Без них неможливо прогнати жодну перевірку з `AGENTS.md` §3.

- `winget` завис на завантаженні (UAC-вікно так і не з’явилося). Тому все поставлено **портативно в профіль користувача** `%LOCALAPPDATA%\Programs\dev-tools\`, без прав адміністратора:
  - Node.js v26.13.1 (zip з nodejs.org; SHA-256 збігся з `SHASUMS256.txt`);
  - geckodriver 0.37.1 (GitHub mozilla/geckodriver; SHA-256 збігся з digest релізу);
  - PortableGit 2.56.1 (GitHub git-for-windows; SHA-256 збігся; підпис Authenticode — Johannes Schindelin, Valid);
  - pytest 9.2.0 (`py -m pip install pytest`).
- Шляхи додано в PATH користувача (`node`, `geckodriver`, `PortableGit\cmd`).
- **Firefox**: мережа ноутбука скидала з’єднання (`ERR_CONNECTION_RESET`, curl 35/56). Інсталятор (97 МБ) докачується з перервами. Статус — див. розділ 1.
- Старий `docs/CODEX_TASK_65.md` за проханням автора прибрано з `docs/`; копія — `tmp/backup_65/CODEX_TASK_65.md`.

## Етап 1. Windows-перевірка

**Навіщо.** Проєкт переїхав на Windows-ноутбук, а всі перевірки писалися під Linux. Поки вони не зелені тут, автор не може сам перевірити жодну зміну, а «зелено» на Linux нічого не гарантує на ПК, де він працює. Firefox-прогін ще ніколи не запускався поза Linux.

### Що запускалось і що знайдено
1. **Node** (`node --test tests\*.test.mjs`): спершу 357/359. 2 тести викликали `python3`, а на Windows це заглушка Microsoft Store (exit 9009). → `tests/model.test.mjs` використовує `py` на Windows (`PYTHON` перевизначає); перевірки не змінено.
2. **pytest** (`py -m pytest -q tests`): перший прогін **завис назавжди**. Причина: `scripts/build_review_packet.py` передає сторінку в `node` через `subprocess.run(text=True)` без `encoding`. На Windows це cp1251, потік запису падає на «−», stdin не закривається, і node чекає вічно. Це стосувалося й `check_all` («review packet»). → `encoding="utf-8"` + `timeout=300`.
3. Далі 9 тестів упали:
   - 8 через cp1251 (тести читали файли й вивід дочірніх процесів без `encoding`) → `encoding="utf-8"` у `read_text()` і `subprocess.run(text=True)` (8 файлів тестів, лише кодування) + `tests/conftest.py` (UTF-8 для дочірніх процесів);
   - 1 `test_sim_reproducible`: SHA не збігався через CRLF, який пише `write_text` на Windows. Після нормалізації LF SHA точно дорівнює еталону → `newline="\n"` у `scripts/simulate.py` (і в `bkt_research.py`, див. етап 4).
4. **check_all**: дочірні процеси тепер завжди отримують UTF-8 (`PYTHONUTF8`, `PYTHONIOENCODING`, `encoding='utf-8'`). «visual audit» упав: у 55 SVG уроків був `<metadata>` із C2PA-маніфестом **«Anthropic Files»** (файли пройшли через файловий сервіс Claude під час перенесення на ноутбук). Крім цього блоку й атрибута `xmlns:c2pa` файли побайтово дорівнюють опублікованим → відновлено з опублікованого репозиторію (оригінали в `tmp/backup_65/svg_c2pa/`).
5. **check_all --browser (Firefox 161 + geckodriver 0.37.1)** — 9/10 сценаріїв OK з першого разу, зокрема **offline** (офлайн-перезавантаження після першого відкриття). «course reader» упав, і це виявився **справжній баг продукту**:
   - 70 із 77 уроків курсу мають ілюстрацію файлом (`visualization.asset`), але `app/course.js` показував лише процедурні фігури (`kind`). **Учні не бачили 70 ілюстрацій.** → `courseAssetUrl` (лише `data/course/<предмет>/visuals/*.svg`, шлях працює і під `/AXON/`) + `<img alt>` на світлій підкладці (SVG малюють чорним на прозорому й у темній темі були б невидимі). 2 тести в `tests/course_content.test.mjs` (перевіряють і те, що кожен файл існує та має alt);
   - у 3 уроках читання (`eng.reading.01–03`) шлях вів на неіснуючий `assets/course/english-reading.svg` → виправлено на їхні власні SVG (назви збігаються з темами);
   - сценарій QA очікував лише вбудований `svg[role=img]` і рівно 5 питань. Тепер він приймає й `img` з непорожнім alt, який справді завантажився, і 5–8 питань, як вимагає `AGENTS.md` §5. Причину записано коментарем у `scripts/qa_browser.py`.
6. **start_axon.bat**: запуск на `localhost:8080` заблоковано правилом не чіпати сховище власника (`AGENTS.md` §7). Той самий сервер (`py scripts\serve.py`) перевірено на ізольованому 8094: `/app/`, `sw.js`, `seed_content.json`, маніфест → 200 з правильними MIME. Офлайн-сценарій перевірив Firefox (п. 5). **Автору: двічі клацнути `start_axon.bat`, вимкнути Wi-Fi, перезавантажити сторінку.**
7. **Знайдено й виправлено мною ж:** мої перші патчі через Python `write_text` перетворили відредаговані файли на CRLF. Повернуто LF (дифи з резервними копіями — лише задумані зміни). CRLF у файлах від 23.11 (`LESSON_REVIEW_PACKET.md` тощо) — не мої; генератори на Windows і далі пишуть CRLF, окрім `simulate.py`/`bkt_research.py`. Для публікації файли нормалізуються до LF.
8. Тест `test_pilot_scope_review` перезаписує `docs/pilot/math_lessons_graph_review.csv` прямо в репозиторії (побічний ефект тесту). Вміст той самий, не виправляв, записав.

## Етап 2. Пілот наживо

**Навіщо.** Пілот — єдине джерело реальних даних для МАН. Якщо учасник побачить незрозумілі числа, не зможе заповнити анкету на телефоні або застосунок мовчки «зависне» на слабкому інтернеті, дані не прийдуть. Тест мав пройти шлях учасника на справжньому сайті.

Повний чек-лист: `docs/pilot/LIVE_CHECK_2026-11.md`, скриншоти: `docs/screens/pilot-live/`.

### Зроблено
- P77 відхилено з людським текстом; P29: згода, 15 питань діагностики + 5 тренування = 20 відповідей, анкета SUS (бал 75), черга 0.
- Знайдено й виправлено з тестами 4 проблеми:
  1. лічильник «надіслано (21)» при «20 відповідей» (рахував службовий запис сесії як відповідь) → `describeCloudStatus` у `app/pilot_cloud.js`, підрахунок за таблицями, правильні відмінки (3 нові тести);
  2. анкета SUS на 375 px: кнопки обрізані, системна біла рамка, два вкладені скроли, legend перетинав рамку, цілі 39 px → стилі `dialog#pilot-sus` (проміряно: кнопки видно, цілі 51×51);
  3. «німа» сторінка, коли модуль не довантажився (`ERR_CONNECTION_RESET`) → сторож у `app/prefetch.js` з кнопкою «Перезавантажити» (3 тести);
  4. `--exclude-codes P29,P30` у `scripts/pilot_cloud_export.py` (2 тести).

### Не зроблено з цього етапу
- **Офлайн-частина відповідей у пілоті наживо**: у вбудованому браузері немає перемикача Offline, а вимкнути мережу ноутбука не можна (обірветься зв’язок агента). Логіку черги покривають юніт-тести. Офлайн-перезавантаження самого застосунку перевіряю у Firefox (етап 1).
- **Кількість рядків P29 у Supabase** має підтвердити автор (service_role я не використовую). Очікувані числа — у `LIVE_CHECK_2026-11.md`.
- Виправлення ще не на сайті (буде після етапу 7).

### Помилки й проблеми, знайдені по ходу
- Профіль вбудованого браузера скинувся при перезапуску сесії агента, тому P29 входив двічі. Можливі 6 «зайвих» відповідей P29 у базі; їх однаково виключає `--exclude-codes`.
- Контент: «1/1» замість «1» у генерованому завданні на дроби; «прямокутник 12×12»; артефакт під `√3` у Chromium; «6 відповідей» проти «2 запитання» на екрані підсумків діагностики; «Тренувати 5 завдань» проти «до 15 завдань». Записано в `LIVE_CHECK_2026-11.md` і `docs/OWNER_NOTES.md`, не виправлено (поза пунктом).

## Етап 3. Швидкість першого запуску

**Навіщо.** Перше відкриття сайту — на телефоні учня й часто через мобільний інтернет. Якщо екран довго порожній, учень закриває вкладку, і пілот втрачає учасника. Треба виміряти, а не вгадувати, і нічого не зламати в офлайн-режимі.

### Вимірювання «до»
Lighthouse 12.8.2 (Chrome, headless, Mobile, simulated throttling), Performance + Best practices. Звіти: `docs/benchmarks/lighthouse-before/`. Таблиці надруковані `scripts/lighthouse_summary.py`:

| Ціль | Performance | FCP, мс | LCP, мс | TBT, мс | Speed Index, мс | Передано, КБ | Запитів |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pages (медіана; 3 прогони) | 57 (57 / 80 / 53) | 1560 | 3471 | 2411 (3376 / 128 / 2411) | 10921 | 441 | 77 |
| localhost з gzip (медіана; 5) | 49 (51 / 51 / 49 / 37 / 36) | 2682 | 4381 | 1772 | 4904 | 406 | 77 |

Best practices: 100 в усіх прогонах.

Стартові дані (`--resources`; медіана):

| Ціль | Файл | Передано, КБ | Розпаковано, КБ | Час, мс |
|---|---|---:|---:|---:|
| local | `data/seed_content.json` | 131.0 | 726.3 | 69 |
| local | `app/app.js` | 60.4 | 218.6 | 66 |
| pages | `data/seed_content.json` | 137.9 | 726.3 | 2013 (4386 / 2013 / 1712) |
| pages | `app/app.js` | 61.6 | 219.0 | 7773 (10820 / 7773 / 6445) |

Час на Pages — реальна мережа ноутбука (весь день `ERR_CONNECTION_RESET`). Це не властивість сайту, але показує, як застосунок поводиться на поганому зв’язку.

### Аналіз
- Ліниве завантаження вже зроблене раніше: KaTeX (269 КБ) вантажиться на першому екрані з формулою; банки предметів і Gemini-банки — при вході в предмет; SW реєструється після готовності застосунку й качає precache не більше ніж по 6 файлів. При старті йдуть лише `seed_content.json`, `official/math/index.json` і граф модулів (47 файлів, 589 КБ / 179 КБ gzip).
- TBT складається з однієї «Unattributable» задачі ≈0,6 с реального часу (×4 у симуляції) під час **першого кадру** статичної оболонки (у трейсі всередині лише мітки first paint). Перевірено дві гіпотези (див. `docs/benchmarks/lighthouse-after/README.md`):
  - B — пауза анімацій «атома» під модальним вікном + без `backdrop-filter` у підписах: ефекту немає → **відкочено**;
  - C (діагностика) — вимкнено всі `filter`/`backdrop-filter`: TBT у межах шуму → фільтри не причина; **відкочено**.
- На звичайному CPU в Chromium (вбудований браузер, Long Animation Frames API) довгих кадрів при старті **0**. Задача, ймовірно, — програмна композиція першого кадру (SwiftShader) великої сторінки (≈3400 DOM-елементів: усі екрани є в `index.html`). Скорочення DOM — велика переробка, не для цієї задачі.

### Висновок
**Покращення менше 10 % — оптимізацію не впроваджено.** Ризиковані зміни, що не дали ефекту, відкочено (`styles.css` побайтово = стан до експериментів). Офлайн-режим і precache не змінювалися. Рекомендація на майбутнє: не рендерити неактивні екрани в `index.html` одразу (менше DOM на першому кадрі) і повторити замір на реальному телефоні з GPU.

### Помилки й проблеми
- Перші заміри (17:20–17:35) зроблено, коли 6 процесів BKT завантажували CPU на 100 %. Вони недостовірні, відкладені в `tmp/lh_contaminated/`, у звіт не пішли.
- `py -m http.server` / `scripts/serve.py` віддають файли без стиснення (1669 КБ замість 441), тож локальні заміри без gzip непоказові (`tmp/lh_local_nogzip/`). Для локального виміру використано тимчасовий gzip-сервер (не входить у проєкт).

## Етап 4. Відтворюваність BKT recovery

**Навіщо.** У тексті МАН наведено числа відновлення параметрів. Якщо повторний запуск дає інші числа, рецензент може поставити під сумнів увесь розділ. Повний recovery раніше двічі обривався, тож його відтворюваність не була перевірена.

### Зроблено
- Повний прогін `py scripts/fit_bkt.py --recovery --seed 1 --out-dir tmp/bktrun_check` на Windows дійшов до кінця (≈30 хв, 6 процесів).
- Новий скрипт `scripts/compare_bkt_recovery.py` порівнює блок `recovery` точно, без допуску, і друкує SHA-256 (3 тести).
- Результат: **блок `recovery` збігається повністю** (45 клітинок, SHA канонічного JSON `5a15fd97…a55e0` в обох).
- Файл `results.json` спершу відрізнявся лише CRLF/LF: Windows-`write_text` пише CRLF. Виправлено `newline="\n"` у `scripts/bkt_research.py` (і в `scripts/simulate.py`, де через це падав `test_sim_reproducible`). Повторна перевірка (`--reuse-recovery`, новий код) → SHA-256 файла `b662d931…a83c5` = еталон.
- Записано: рядок у `docs/research/REPRODUCE.md`, датована поправка в `docs/research/bkt-fit/PROTOCOL.md`.

### Не зроблено
- Повний recovery з нуля **вдруге** з новим кодом не запускав: числа обчислюються тим самим кодом (правка торкається лише запису файла), а `--reuse-recovery` перевірив саме запис. Якщо потрібен ще один 30-хвилинний прогін, команда — у `REPRODUCE.md`.

## Етап 5. Пакет для вчителя

**Навіщо.** Усі уроки — чернетки ШІ. Поки вчитель їх не перевірив, кожна помилка в уроці — помилка учня на іспиті, а для МАН потрібна зовнішня експертна оцінка. Учитель має отримати зручний для друку документ, а його рішення мають повертатися в проєкт без ручного «переписування» статусів.

### Зроблено
- `scripts/build_teacher_packet.py` (новий; `build_review_packet.py` працює з `seed_content.json`, а нові уроки лежать у `data/course/*`, тому окремий генератор). Він створює:
  - `docs/review/TEACHER_PACKET_15.md` і `.docx` — 15 уроків: 6 з математики (квадратні рівняння, відсотки, степені й корені, Піфагор, прогресії, ймовірність); по 3 з української (наголос + нові «Пароніми», «Складнопідрядне речення»), історії (нові: Русь, Національно-визвольна війна, Українська революція) і англійської (читання + нові Present Perfect і артиклі). Для кожного уроку — мета, теорія, приклади, типові помилки, підсумок, мінітест із позначеним ключем і поясненнями для кожного хибного варіанта, поля «Вірно ☐ / Виправити ☐ / Коментар» біля уроку й біля кожного питання;
  - `TEACHER_PACKET_15_answers.csv` — бланк на 102 рядки (15 уроків + 87 питань).
- Формули перекладено з LaTeX у звичайний текст (`(−b±√D)/(2a)`, `sin²α`, `bₙ=b₁qⁿ⁻¹`); невідому команду залишено як є, тож нічого не губиться. Тест перевіряє, що в пакеті немає жодного `$` чи `\команди`.
- DOCX збирається без сторонніх бібліотек (python-docx не встановлено) і детерміновано, тож `--check` у `check_all` бачить застарілий пакет.
- `scripts/import_review.py --lessons` — єдиний шлях до `reviewed` для уроків курсу. Спершу перевіряється весь файл; урок стає `reviewed` (з `reviewed_at`, `reviewed_by`), лише коли все в ньому `ok`; для `fix` потрібен коментар, а урок лишається `draft`. Порожній бланк імпортувати не можна.
- `docs/TEACHER_REVIEW_GUIDE.md` — розділ «Пакет із 15 уроків»: як учитель відповідає, команда імпорту, що робить скрипт.
- Тести: `tests/test_teacher_packet.py` — 12 тестів + 12 підтестів.

### Припущення
- «Найчастіші теми НМТ» — моє судження за програмою й демоваріантами, а не підрахунок частот. Причину вибору кожного уроку видно в пакеті.
- Підпис учителя = ім’я в `--reviewer` + дата `--date`. Окремого криптопідпису немає.

## Етап 6. Дрібниці якості

**Навіщо.** Учні відкривають сайт із телефона, тож обрізана кнопка анкети чи карти означає втрачену відповідь. Згода — етичний документ дослідження: якщо вона розходиться з `PRIVACY.md`, учасник погоджується не на те, що реально відбувається. Биті посилання в README — перше, що бачать журі й учителі.

### Зроблено
- **Анкета SUS (375 px)** — виправлено (див. етап 2).
- **Карта знань (375 px)** перевірена на опублікованому сайті: горизонтальної прокрутки сторінки немає (ширина документа 375); граф шириною 482 px гортається у своєму контейнері `.km-scroll`; усі 16 інтерактивних елементів ≥ 40 px (`docs/screens/pilot-live/06-knowledge-map-375.jpg`). Змін не потрібно.
- **`check_contrast.py`**: усі пари в усіх темах проходять WCAG AA; `check_motion_css.py`: OK.
- **Згода ↔ PRIVACY.md.** Розбіжності: (а) згода не згадувала анкету SUS і технічний запис сесії (час згоди, версії, варіант алгоритму), а вони надсилаються; (б) згода казала «переглядає тільки керівник роботи», а `PRIVACY.md` — «читати може тільки дослідник». Обидва тексти приведено до одного переліку, читач — «дослідник». Додано тест, який перевіряє однаковий перелік в обох місцях.
- **README.** `scripts/check_readme_links.py` перевіряє Markdown-посилання й шляхи в бектиках, а також забороняє посилання на `docs/man`. Доданий у `check_all` (4 тести). У README битих посилань немає.

### Припущення
- Хто має доступ до бази, я не знаю напевно. Обрав формулювання з `PRIVACY.md` («дослідник»). **Автору: якщо доступ має й керівник, допишіть його в обидва тексти.**

## Етап 7. Публікація

## 26–27.11.2026 — етап 7, публікація
### Навіщо це
Учні відкривають сайт на GitHub Pages, а не ноутбук автора. Поки виправлення етапів 1–6 лежать лише в `C:\МАН`, учень бачить старий лічильник пілоту й уроки без ілюстрацій.

### Зроблено
- Автор погодив публікацію («Да, публикуй»). Клон `C:\AXON-repo` (окрема тека, у `C:\МАН` git не створювався). Після обриву сесії клон полагоджено на місці, бо видаляти теку в корені диска захист не дозволив.
- Коміт `4547056` «Task 65: pilot fixes, lesson illustrations, Windows checks, teacher packet»: 76 файлів, LF. Автор Sazexs888 з noreply-адресою.
  - Перед комітом перевірено: немає `docs/man`, `tmp/`, `.venv/`, `dist/`, `data/pilot/cloud/`; секретів немає; JWT у `app/pilot_config.js` має роль `anon`; усі 319 precache-файлів є; Node 368/368, `build_pages` OK.
- Push виконано у вкладці термінала автора; вхід у GitHub автор зробив сам через Git Credential Manager. Workflow «Deploy to GitHub Pages» для `4547056` — success.
- **Знайдено на опублікованому сайті:** ілюстрації уроків давали 404.
  - Причина: у Pages-збірці `data/` лежить усередині `app/`. `courseAssetUrl` збирав шлях як `` `../${path}` ``, а `build_static.py` переписує лише літерал `../data/` → `./data/`, тож цей рядок пропускав.
  - Виправлено: `app/course.js` тримає літерал `` `../data/course/${…}` `` з коментарем-причиною.
  - Тест `tests/test_backend.py` (статична збірка) перевіряє `./data/course/` у зібраному `course.js` і відсутність рядкових літералів `'../data/` / `"../data/` / `` `../data/ `` у кожному зібраному `.js`. Коментарі з `../data/` перевірка не чіпає: збірка їх не переписує, і вони нічого не завантажують.
  - Окремий коміт `5af2211` «Task 65: fix lesson illustration paths in Pages build» (3 файли). Workflow — success.
- Перевірено на https://sazexs888.github.io/AXON/app/ після `5af2211`:
  - `app/data/course/english/visuals/eng.reading.01.svg` і `…/math/visuals/math.equations.03.svg` — HTTP 200;
  - урок `eng.reading.01` у браузері показує `img.course-visual-img` (завантажено, naturalWidth > 0, alt заповнено);
  - `?pilot=1`: екран згоди містить новий текст «Читати їх може лише дослідник у закритій панелі бази».

### Не зроблено з цього етапу
- Рядок лічильника «Надіслано в базу дослідження: N відповідей» на живому сайті не побачено. Він з'являється лише після вступу в пілот із кодом і згодою, а це надіслало б тестовий запис у справжню базу дослідження. Це рішення автора; код покритий тестами `pilot_cloud.test.mjs`.

### Помилки й проблеми, знайдені по ходу
- Із фонової оболонки `git push` не може показати вікно входу («user interactivity has been disabled»), тому push запускався у вкладці термінала автора.
- Системний `gitconfig` PortableGit має `credential.helper=helper-selector`, і вікно вибору відкривалося при кожному push. Другий push виконано з `-c credential.helper= -c credential.helper=manager` (збережений вхід GCM, без нового введення).
- Повний `pytest -x` в одному з запусків завершився з exit 4. Повторний запуск: 279 passed + 1423 subtests, тобто це був збій запуску, а не тестів.
- У клоні немає теки `tmp/` (її немає в репозиторії), тому тест статичної збірки падає там з FileNotFoundError. Для прогону тека створювалась тимчасово. CI не запускає pytest, тож на workflow це не впливає.

### Перевірки
- `C:\МАН`: Node 368/368; pytest 279 passed + 1423 subtests; `check_all --skip-simulation` без FAIL; Pages-збірка на 127.0.0.1:8094 віддає ілюстрацію з кодом 200.
- Клон: Node 368/368, тест статичної збірки OK, `build_pages` OK. Workflow для `4547056` і `5af2211` — success.

## Фінальні перевірки (25.11.2026, після всіх змін)

- `node --test tests\*.test.mjs`: **368/368**.
- `py -m pytest -q tests`: **279 passed, 1423 subtests passed**.
- `py scripts\check_all.py --browser` (разом із симуляцією): **111 OK**, 0 FAIL, HMT baseline SKIP (теки HMT на ноутбуці немає). Firefox: smoke, accessibility, daily, course, motion, images, math-all, screens, performance, offline — усі OK.
- `check_contrast.py`: усі пари AA; `check_motion_css.py`: OK.
- Пошук секретів у файлах для публікації: справжніх ключів немає (лише слово `service_role` в інструкціях).

## Перевірити власнику на телефоні
- Блок «Дослідницький пілот» показує «Надіслано … N відповідей» (опубліковано в `4547056`; на живому сайті не перевірено, бо для цього треба вступити в пілот).
- Анкета SUS на телефоні: кнопки «Надіслати анкету / Пізніше» видно без прокрутки сторінки.
- Урок курсу (напр. «Правило суми й правило добутку») має ілюстрацію на світлій підкладці.
- `start_axon.bat` → вимкнути Wi-Fi → перезавантажити → урок, тренування, пробний тест, карта знань.

## Файли для публікації (етап 7)

Порівняно з опублікованою копією `ee85c2b` (`git clone --depth 1` у `tmp/axon_remote`, без урахування CRLF/LF). `+` — новий, `~` — змінений. `docs/LESSON_REVIEW_PACKET.md` відрізняється лише кінцями рядків, тому не включений. Не публікуються: `docs/man`, `tmp/`, `.venv/`, `dist/`, `data/pilot/cloud/`.

```
NEW 40
  + tests/boot_watchdog.test.mjs
  + tests/conftest.py
  + tests/test_check_readme_links.py
  + tests/test_teacher_packet.py
  + tests/test_compare_bkt_recovery.py
  + scripts/check_readme_links.py
  + scripts/build_teacher_packet.py
  + scripts/compare_bkt_recovery.py
  + scripts/lighthouse_summary.py
  + docs/WORK_JOURNAL_65.md
  + docs/CLAUDE_CODE_TASK_65.md
  + docs/pilot/LIVE_CHECK_2026-11.md
  + docs/review/TEACHER_PACKET_15.md
  + docs/review/TEACHER_PACKET_15.docx
  + docs/review/TEACHER_PACKET_15_answers.csv
  + docs/benchmarks/lighthouse-after/README.md
  + docs/screens/pilot-live\01-p77-rejected.jpg
  + docs/screens/pilot-live\02-fraction-1-over-1.png
  + docs/screens/pilot-live\03-sqrt3-render-artifact.png
  + docs/screens/pilot-live\04-pilot-block-20-answers.jpg
  + docs/screens/pilot-live\05-sus-375-after-fix.jpg
  + docs/screens/pilot-live\05-sus-375-before-fix.jpg
  + docs/screens/pilot-live\06-knowledge-map-375.jpg
  + docs/screens/pilot-live\07-course-illustration-375.png
  + docs/benchmarks/lighthouse-before\local-run1.json
  + docs/benchmarks/lighthouse-before\local-run2.json
  + docs/benchmarks/lighthouse-before\local-run3.json
  + docs/benchmarks/lighthouse-before\local-run4.json
  + docs/benchmarks/lighthouse-before\local-run5.json
  + docs/benchmarks/lighthouse-before\pages-run1.json
  + docs/benchmarks/lighthouse-before\pages-run2.json
  + docs/benchmarks/lighthouse-before\pages-run3.json
  + docs/benchmarks/experiments\B-pause-atom-under-modal\local-run1.json
  + docs/benchmarks/experiments\B-pause-atom-under-modal\local-run2.json
  + docs/benchmarks/experiments\B-pause-atom-under-modal\local-run3.json
  + docs/benchmarks/experiments\B-pause-atom-under-modal\local-run4.json
  + docs/benchmarks/experiments\B-pause-atom-under-modal\local-run5.json
  + docs/benchmarks/experiments\C-diagnostic-no-filters\local-run1.json
  + docs/benchmarks/experiments\C-diagnostic-no-filters\local-run2.json
  + docs/benchmarks/experiments\C-diagnostic-no-filters\local-run3.json
CHANGED 35
  ~ app/app.js
  ~ app/index.html
  ~ app/styles.css
  ~ app/pilot_cloud.js
  ~ app/prefetch.js
  ~ app/sw.js
  ~ app/course.js
  ~ tests/model.test.mjs
  ~ tests/pilot_cloud.test.mjs
  ~ tests/course_content.test.mjs
  ~ tests/test_pilot_cloud_export.py
  ~ tests/test_backend.py
  ~ tests/test_check_all.py
  ~ tests/test_freeze_pilot.py
  ~ tests/test_gemini_graph_54.py
  ~ tests/test_math_mock_figures.py
  ~ tests/test_pilot_scope_review.py
  ~ tests/test_research_55.py
  ~ scripts/check_all.py
  ~ scripts/import_review.py
  ~ scripts/pilot_cloud_export.py
  ~ scripts/build_review_packet.py
  ~ scripts/simulate.py
  ~ scripts/bkt_research.py
  ~ scripts/qa_browser.py
  ~ data/course/english/eng.reading.01.json
  ~ data/course/english/eng.reading.02.json
  ~ data/course/english/eng.reading.03.json
  ~ docs/PRIVACY.md
  ~ docs/TEACHER_REVIEW_GUIDE.md
  ~ docs/DECISIONS.md
  ~ docs/OWNER_NOTES.md
  ~ docs/TASK_QUEUE.md
  ~ docs/research/REPRODUCE.md
  ~ docs/research/bkt-fit/PROTOCOL.md
```
