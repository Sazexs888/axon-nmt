# Перевірка переліку 10 тестувальників

Стан на 9 листопада 2026 року. Автоматизовані перевірки наведені як свідчення конкретного сценарію; вони не замінюють погодження вчителя, екранного диктора чи фізичного телефону. Браузерні сценарії виконані в headless Firefox/WebDriver.

| Пункт | Стан | Перевірка / доказ |
|---|---|---|
| Журнал помилок для різних типів відповідей | ✅ | `tests/model.test.mjs`: `NMT response scoring supports single, multiple, matching, ordering, and short numeric answers`; `mistake aggregation separates topics and error types`; browser `history` PASS |
| Робота офлайн після першого завантаження | ✅ | `python3 scripts/qa_browser.py --scenario offline`: перезавантаження після зупинки сервера, service-worker cache=v49, питання доступне |
| Enter не пропускає розбір відповіді | ✅ | `scripts/qa_browser.py --scenario smoke`: у звичайному тренуванні Enter переходить лише після видимого розбору; перевірка уроку підтримує вибір 1–5 і Enter, а після відповіді Enter активує подальшу дію |
| Меню «Ще» відкриває розділи | ✅ | browser `smoke` проходить навігацію по всіх 12 сторінках |
| Імпорт пошкодженої резервної копії відхиляється | ✅ | `tests/model.test.mjs`: `backup validation rejects malformed data and accepts current local state` |
| Дві одночасні вкладки не гублять записи | ⚠️ | Є тест черги спроб під час повільного відкриття IndexedDB, але окремий сценарій із двома реальними вкладками не запускався |
| Демоваріант відновлюється після перезавантаження | ✅ | `tests/session_draft.test.mjs`: відновлення лише для того самого учасника, контенту й порядку питань; browser `routes` та `math` PASS |
| Код `P100` не перетворюється на `P10` | ✅ | `tests/model.test.mjs`: `validPilotCode('P100') === false`; browser `pilot` PASS |
| Рекомендація записується як показана лише при реальній видимості | ✅ | `tests/model.test.mjs`: тест `shouldRecordRecommendation`; browser `pilot` PASS |
| Освоєна тема виходить із топу до повтору | ✅ | `tests/model.test.mjs`: `mastered topics leave the top until 3, 7, then 14 day review is due` |
| Підсумок діагностики має наступні дії | ✅ | browser `placement` PASS: 15 унікальних завдань, збережений попередній результат та дії |
| Картки не витрачають ліміт до оцінювання | ✅ | `tests/model.test.mjs`: `card sessions enforce a daily new-card limit, resume pending cards, and count reviews separately` |
| «Обране» зберігає різні типи завдань | ✅ | `scripts/qa_browser.py --scenario smoke`: matching і short-answer зберігаються та повторно відкриваються у режимі «Обране» |
| Пошук нормалізує апострофи | ✅ | `tests/model.test.mjs`: `search normalizes apostrophes, tolerates one typo, finds cards, and filters by subject` |
| Світла тема має читабельний контраст | ✅ | `check_all.py` — contrast WCAG AA; browser `screens` PASS на 11 сторінках у чотирьох розмірах/темах |
| Skip-link працює з клавіатури | ⚠️ | Наявність і доступне ім'я перевіряє `tests/model.test.mjs`; повний ручний прохід із Tab/Enter не робився |
| Фокус після навігації переходить у правильний заголовок | ✅ | `scripts/qa_browser.py --scenario smoke` перевіряє `document.activeElement` після переходу на кожен із 12 розділів; у мобільному меню після закриття фокус також повертається до заголовка |
| Формули рендеряться в навчальних екранах | ✅ | `tests/math_render.test.mjs` перевіряє локальний KaTeX для learner-facing формул; browser `math` PASS на 375 px |
| Ілюстрації офіційних математичних завдань завантажуються | ✅ | browser `math` PASS; `scripts/import_official.py --check` підтверджує офіційні банки та посилання на локальні SVG |
| П'ять варіантів і matching-сітки 3×5/4×5 на телефоні | ✅ для headless-перевірки | `scripts/qa_browser.py --scenario math`: відповідності 3×5 із НМТ-2023 та 4×5 із ЗНО-2019 перевірені у 375 CSS px, без горизонтального виходу за край; фізичний телефон окремо не перевірявся |
| Кнопки й перемикачі мають ціль не менше 44×44 px | ✅ для перевірених екранів | `scripts/qa_browser.py --scenario screens` вимірює видимі іконки, кнопки відповіді/дій, прапорець, збереження, кольори, перемикачі та кроки уроку в 4 комбінаціях ширини/теми |

## Результат браузерного проходу

`python3 scripts/qa_owner.py`: smoke, pilot, placement, history, routes, math, offline — **7/7 PASS** (history пройшов повторну спробу). Після додавання тригонометрії `smoke` підтверджує рендер KaTeX і проходження перевірки уроку; `math` окремо пройшов на 375 px, старий демоваріант лишився на 8 питаннях. Додатковий повтор `python3 scripts/qa_browser.py --scenario screens`: **11 сторінок × 4 viewport/theme комбінації PASS**; 375 CSS px змодельовано canvas-обмеженням, бо headless Firefox не відкриває вікно вужче 500 px. Offline спершу виявив, що service worker не precache-ив два банки НМТ-2025; виправлено список `FILES`, cache — v49, повторний offline PASS після зупинки сервера й перезавантаження.

Залишилися три ручні перевірки: реальні дві одночасні вкладки, клавіатурний Tab/Enter на skip-link та перевірка екранним диктором/фізичним телефоном. Headless-геометрія змодельована 375 CSS px, бо поточний Firefox має мінімальну фізичну ширину 500 px.
