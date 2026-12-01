# HTML-приймачі (`innerHTML`, `outerHTML`, `insertAdjacentHTML`) — аудит 28.11.2026

Задача 66, етап 3; правило AGENTS.md §6: дані контенту чи користувача потрапляють у HTML лише через екранування.

**Як отримано таблицю.** `node scripts/audit_html_sinks.mjs` розбирає всі модулі `app/` (без `vendor/` і `sw.js`) парсером acorn і для кожного приймача класифікує підстановки:
- `escaped` — `escapeHTML`/`escapeAttr`/`esc`;
- `number` — числові вирази;
- `literal` — рядкові літерали;
- `UNREVIEWED` — решта (локальні змінні, виклики помічників); їх **перевірено вручну**, вердикт — у стовпчику праворуч.

Підсумок: **126** приймачів у 30 файлах; автоматично класифіковано 43, вручну перевірено 83. **Неекранованих даних контенту чи користувача не знайдено.**

Окремо перевірено головний вектор — **імпорт резервної копії** (довільний JSON від користувача): `state_store.repairState` обмежує числові поля, акценти й шрифти — білими списками, колір акценту — регулярним виразом; рядки профілю обрізаються й ніде не підставляються в HTML без `escapeHTML`.

Посилено: `dom.js` `resultRing` тепер приводить `earned`/`maximum` до числа, бо вони підставляються в розмітку.

Тести, що вже перевіряють екранування: `tests/dom.test.mjs` (ID предметів і рекомендацій на межі атрибутів), `tests/course_content.test.mjs` (`courseAssetUrl` відкидає `javascript:` і чужі адреси), `tests/test_content_artifacts.py`.

| Файл | Приймачів | Вердикт ручної перевірки |
|---|---:|---|
| `app/views/dashboard.js` | 17 | Назви тем, предметів, причини рекомендацій — через `escapeHTML`/`escapeAttr`; без екранування лише числа (відсотки, лічильники, дельти) і константні підписи. Помічники `masteryDeltaMarkup`, `placementDeltaMarkup` прочитано: назви екрановані, решта — числа. |
| `app/cards.js` | 13 | Текст карток (`front`, `back`, приклад) — `escapeHTML` або `textContent`; без екранування лише лічильники гри (ходи, секунди, кількість), числа зі стану, обмежені `repairState`. |
| `app/app_practice_flow.js` | 11 | Числа балів і лічильники; підсумки — `resultRing` (числа приводяться `Number()`), `detailedMarkup`/`errorReviewMarkup` (екранують увесь текст). Збільшення рисунка отримує SVG лише після `safeInlineSvg` (білий список тегів і атрибутів). |
| `app/views/lesson.js` | 10 | Текст уроку проходить через `escapeHTML` (`paragraphs`), посилання на джерела будуються з екранованих полів; без екранування — номер кроку й константні підписи. |
| `app/ui/polish.js` | 8 | Іконки — константи модуля; заголовки й підписи тепер через `escapeHTML` (раніше назва кнопки з `textContent` поверталась у HTML неекранованою — виправлено). |
| `app/course.js` | 7 | Увесь текст уроку — `esc()`; `subjectId` проходить білий список `SUBJECTS`; без екранування — номери питань, кількості, лічильники. |
| `app/question_response.js` | 7 | Варіанти, стимули, підписи — `escapeHTML`; SVG — тільки після `safeInlineSvg`; індекси варіантів — числа. |
| `app/views/subjects.js` | 7 | Назви предметів і тем — `escapeHTML`; без екранування лише числа опанування й константні класи. |
| `app/views/progress.js` | 6 | Назви тем — `escapeHTML`; без екранування лише дати (`getDate()` тощо) і відсотки. |
| `app/app_exam.js` | 5 | Назви предметів — константи `EXAM_SUBJECT_LABELS`; назва пробника виводиться через `textContent`; кнопки навігації — номери питань; підсумок — `resultRing` і `masteryDeltaMarkup`. |
| `app/learning_tools.js` | 4 | Візуальні матеріали, шпаргалки, результати пошуку — `escapeHTML`; план — дати й хвилини (числа). |
| `app/app_events_study.js` | 3 | Списки предметів і тем у `<select>` — `escapeHTML`. |
| `app/views/knowledge_map.js` | 3 | Назви тем — `escapeHTML`/`escapeAttr`; статуси — константи `STATUS_LABEL`; решта — числа. |
| `app/app_events_delegated.js` | 2 | Дата з `toLocaleDateString` і числа таймера. |
| `app/app_navigation.js` | 2 | Копіює вже відмальований і екранований `#topic-list` (серіалізація DOM екранує текст повторно). |
| `app/app_reveal.js` | 2 | Пояснення — `escapeHTML(explanationText(...))`, `detailedMarkup`, `errorReviewMarkup`; бали — числа. |
| `app/app_screens.js` | 2 | Текст гіпотези — `escapeHTML`; `note` — константний рядок; `prereq.title` іде в `textContent`. |
| `app/placement_ui.js` | 2 | Назви тем — `escapeHTML`; відсотки й лічильники — числа. |
| `app/quiz.js` | 2 | Питання й варіанти — `escapeHTML`. |
| `app/views/diagnostics.js` | 2 | Гіпотези й назви тем — `escapeHTML`. |
| `app/views/error_log.js` | 2 | `fillSelect` і журнал помилок — `escapeHTML`. |
| `app/app.js` | 1 | `fillSelect` — `escapeHTML` для значень і підписів. |
| `app/appearance.js` | 1 | Числа профілю (дні, години, слова); колір акценту з профілю проходить `/^#[0-9a-f]{6}$/i`, шрифти — білий список. |
| `app/app_onboarding.js` | 1 | Повідомлення про помилку запуску — `escapeHTML(message)`. |
| `app/app_pilot_ui.js` | 1 | Анкета SUS: питання — константи `SUS_ITEMS` через `escapeHTML`, значення — числа. |
| `app/app_practice_start.js` | 1 | `emptyStateMarkup` (екранує всі аргументи). |
| `app/assistant/pets/vector_pet.js` | 1 | SVG спрайта — константи модуля (до 28.11 — у `pixel.js`). |
| `app/assistant/ui.js` | 1 | `id` і `label` — константи кнопок асистента. |
| `app/math_render.js` | 1 | Вихід KaTeX `renderToString` (`trust: false` за замовчуванням, текст екранує бібліотека). |
| `app/views/subject_hub.js` | 1 | Назва предмета — `escapeHTML`. |

## Усі приймачі

| Місце | Тип | Автокласифікація | Невизначені підстановки (перевірено вручну) |
|---|---|---|---|
| `app/app.js:366` | innerHTML | escaped |  |
| `app/app_events_delegated.js:129` | innerHTML | literal |  |
| `app/app_events_delegated.js:180` | innerHTML | UNREVIEWED | `new Date().toLocaleDateString('uk-UA', {weekday: 'short', day: 'numeri` |
| `app/app_events_study.js:47` | innerHTML | escaped |  |
| `app/app_events_study.js:49` | innerHTML | escaped |  |
| `app/app_events_study.js:53` | innerHTML | escaped |  |
| `app/app_exam.js:29` | innerHTML | markup-unreviewed | `ctx.EXAM_LIBRARY_GROUPS.map(group => { if (group.generated) { // 4×52 ` |
| `app/app_exam.js:158` | innerHTML | literal |  |
| `app/app_exam.js:162` | innerHTML | UNREVIEWED | `ctx.examNavOpen`; `answeredCount`; `ctx.questionPool.map((item, index) => { const answered = responseIsCom` |
| `app/app_exam.js:237` | innerHTML | literal |  |
| `app/app_exam.js:249` | innerHTML | UNREVIEWED | `resultRing(score, maxScore, 'Пробний варіант')`; `shortenedNote`; `ctx.masteryDeltaMarkup([...topicScores.keys()], ctx.session.started)`; `score`; `maxScore`; `selfScore`; `maxScore`; `assistedCount`; `countUk(skippedCount, FORMS.task)`; `examCompleteness`; `byTopic`; `countUk(skipped.length, FORMS |
| `app/app_navigation.js:14` | innerHTML | UNREVIEWED | `$('#topic-list').innerHTML` |
| `app/app_navigation.js:62` | innerHTML | UNREVIEWED | `$('#topic-list').innerHTML` |
| `app/app_onboarding.js:8` | innerHTML | escaped |  |
| `app/app_pilot_ui.js:130` | innerHTML | UNREVIEWED | `i`; `i`; `v`; `v`; `label` |
| `app/app_practice_flow.js:33` | innerHTML | literal |  |
| `app/app_practice_flow.js:54` | innerHTML | literal |  |
| `app/app_practice_flow.js:78` | insertAdjacentHTML | UNREVIEWED | `svg` |
| `app/app_practice_flow.js:163` | innerHTML | literal |  |
| `app/app_practice_flow.js:188` | innerHTML | literal |  |
| `app/app_practice_flow.js:191` | innerHTML | UNREVIEWED | `resultRing(earned, available, 'Тест за темою')`; `ctx.masteryDeltaMarkup([...byTopic.keys()], ctx.session.started)`; `breakdown`; `result.score`; `result.max`; `ctx.detailedMarkup(item)`; `ctx.errorReviewMarkup(item, pick ? response : null, result.score, resu` |
| `app/app_practice_flow.js:211` | innerHTML | UNREVIEWED | `earned`; `max`; `ctx.errorReviewMarkup(item, pick ? response : null, result.score, resu` |
| `app/app_practice_flow.js:236` | innerHTML | escaped |  |
| `app/app_practice_flow.js:246` | innerHTML | UNREVIEWED | `id`; `label` |
| `app/app_practice_flow.js:257` | innerHTML | literal |  |
| `app/app_practice_flow.js:266` | innerHTML | literal |  |
| `app/app_practice_start.js:191` | innerHTML | UNREVIEWED | `emptyStateMarkup( mode === 'mistakes' ? 'Немає помилок для повторення'` |
| `app/app_reveal.js:76` | innerHTML | escaped |  |
| `app/app_reveal.js:160` | innerHTML | UNREVIEWED | `assistanceLabel`; `ctx.detailedMarkup(ctx.currentQuestion)`; `result.score`; `result.max`; `assistanceLabel`; `followUp`; `ctx.errorReviewMarkup(ctx.currentQuestion, ctx.selectedAnswer, result.` |
| `app/app_screens.js:83` | innerHTML | UNREVIEWED | `countUk(last.answered ¦¦ 0, FORMS.task)`; `start3.map(escapeHTML)` |
| `app/app_screens.js:92` | innerHTML | escaped |  |
| `app/appearance.js:97` | innerHTML | UNREVIEWED | `streak`; `pluralUk(streak, ['день поспіль', 'дні поспіль', 'днів поспіль'])`; `hours`; `pluralUk(hours, ['година навчання', 'години навчання', 'годин навчання`; `completed`; `knownWords` |
| `app/assistant/pets/vector_pet.js:353` | innerHTML | UNREVIEWED | `defs`; `bodyMarkup` |
| `app/assistant/ui.js:8` | innerHTML | UNREVIEWED | `id`; `label` |
| `app/cards.js:91` | innerHTML | markup-unreviewed | `GROUPS.map(([group, label]) => { const ids = keys.filter(id => groupOf` |
| `app/cards.js:138` | innerHTML | UNREVIEWED | `moves`; `i`; `open.has(c.flashId)`; `matched.has(c.flashId)` |
| `app/cards.js:140` | innerHTML | UNREVIEWED | `seconds`; `moves`; `getState().cardGameBest.pairs` |
| `app/cards.js:154` | innerHTML | UNREVIEWED | `remaining`; `known`; `unknown` |
| `app/cards.js:158` | innerHTML | UNREVIEWED | `known`; `unknown` |
| `app/cards.js:158` | innerHTML | UNREVIEWED | `remaining`; `known`; `unknown` |
| `app/cards.js:162` | innerHTML | UNREVIEWED | `correct` |
| `app/cards.js:162` | innerHTML | UNREVIEWED | `index`; `correct` |
| `app/cards.js:180` | innerHTML | UNREVIEWED | `correct` |
| `app/cards.js:184` | innerHTML | UNREVIEWED | `asked` |
| `app/cards.js:195` | innerHTML | UNREVIEWED | `correct`; `asked` |
| `app/cards.js:207` | innerHTML | UNREVIEWED | `challenge.score` |
| `app/cards.js:208` | innerHTML | UNREVIEWED | `challenge.index` |
| `app/course.js:127` | innerHTML | literal |  |
| `app/course.js:128` | innerHTML | literal |  |
| `app/course.js:154` | innerHTML | UNREVIEWED | `id`; `TITLES[id]`; `entrySummary`; `complete`; `total`; `pending`; `pluralUk(pending, ['урок можна продовжити', 'уроки можна продовжити', `; `duePanel`; `total`; `pluralUk(total, ['готовий урок', 'готові уроки', 'готових уроків'])`; `OF_SUBJECT[subjectId]`; `cards` |
| `app/course.js:174` | innerHTML | UNREVIEWED | `p.bookmarked`; `visual`; `theory`; `dates`; `stimulus`; `examples`; `traps`; `questions`; `summary`; `cards` |
| `app/course.js:191` | innerHTML | UNREVIEWED | `pluralUk(entryItems.length, ['запитання', 'запитання', 'запитань'])`; `OF_SUBJECT[subjectId]`; `index`; `index`; `i` |
| `app/course.js:242` | innerHTML | UNREVIEWED | `correct` |
| `app/course.js:281` | innerHTML | UNREVIEWED | `correct`; `(q.explanation?.steps ¦¦ []).map(esc)` |
| `app/learning_tools.js:21` | innerHTML | UNREVIEWED | `lessonOrPracticeButton(t, 'Відкрити повний урок')`; `emptyStateMarkup('Шпаргалок за запитом не знайдено', 'Спробуй назву те` |
| `app/learning_tools.js:26` | innerHTML | UNREVIEWED | `pinned.has(v.id)` |
| `app/learning_tools.js:41` | innerHTML | markup-unreviewed | `plan.map((day, index) => { const date = new Date(); date.setHours(0, 0` |
| `app/learning_tools.js:61` | innerHTML | UNREVIEWED | `emptyStateMarkup(query.trim() ? 'Нічого не знайдено' : 'Знайди потрібн` |
| `app/math_render.js:62` | innerHTML | UNREVIEWED | `katexApi.renderToString(tex, {throwOnError: true, output: 'htmlAndMath` |
| `app/placement_ui.js:26` | innerHTML | literal |  |
| `app/placement_ui.js:65` | innerHTML | UNREVIEWED | `resultRing(current.correct, current.answered, 'Вхідна діагностика')`; `placementDeltaMarkup(current)`; `recommendations`; `row.observed`; `pluralUk(row.observed, ['запитання', 'запитання', 'запитань'])`; `row.observed`; `pluralUk(row.observed, ['запитання', 'запитання', 'запитань'])`; `current.answ |
| `app/question_response.js:33` | innerHTML | UNREVIEWED | `svg` |
| `app/question_response.js:37` | innerHTML | literal |  |
| `app/question_response.js:39` | innerHTML | literal |  |
| `app/question_response.js:70` | innerHTML | UNREVIEWED | `legend`; `String(i + 1)`; `right.map((option, j) => { const value = String(j), checked = String(s` |
| `app/question_response.js:110` | innerHTML | UNREVIEWED | `position`; `position` |
| `app/question_response.js:127` | innerHTML | UNREVIEWED | `limit`; `index` |
| `app/question_response.js:139` | innerHTML | markup-unreviewed | `(item.choices ¦¦ []).map((choice, index) => { const svg = safeInlineSv` |
| `app/quiz.js:7` | innerHTML | UNREVIEWED | `i`; `(/^eng/.test(question.subjectId ¦¦ topicById(question.topic)?.subjectI`; `i` |
| `app/quiz.js:46` | innerHTML | UNREVIEWED | `detailedMarkup(question)`; `extra`; `errorReviewMarkup(question, chosen, 0, 1, previousAttempts)`; `extra` |
| `app/ui/polish.js:84` | innerHTML | UNREVIEWED | `icon(meta.icon)` |
| `app/ui/polish.js:126` | innerHTML | literal |  |
| `app/ui/polish.js:137` | innerHTML | escaped |  |
| `app/ui/polish.js:163` | innerHTML | literal |  |
| `app/ui/polish.js:201` | innerHTML | escaped |  |
| `app/ui/polish.js:258` | insertAdjacentHTML | literal |  |
| `app/ui/polish.js:270` | innerHTML | UNREVIEWED | `tab.id`; `tab.id`; `icon(tab.icon)`; `tab.label` |
| `app/ui/polish.js:368` | innerHTML | UNREVIEWED | `c` |
| `app/views/dashboard.js:50` | innerHTML | UNREVIEWED | `icons[i]` |
| `app/views/dashboard.js:68` | innerHTML | UNREVIEWED | `emptyStateMarkup('Поки немає наступного кроку', 'Кілька відповідей доп` |
| `app/views/dashboard.js:136` | innerHTML | literal |  |
| `app/views/dashboard.js:138` | innerHTML | UNREVIEWED | `resultRing(correct, total, 'Коротка перевірка')`; `masteryDeltaMarkup([route?.topicId], route?.startedAt ¦¦ ctx.session.s` |
| `app/views/dashboard.js:193` | innerHTML | UNREVIEWED | `row.done`; `row.total` |
| `app/views/dashboard.js:215` | innerHTML | literal |  |
| `app/views/dashboard.js:221` | innerHTML | literal |  |
| `app/views/dashboard.js:230` | innerHTML | literal |  |
| `app/views/dashboard.js:238` | innerHTML | literal |  |
| `app/views/dashboard.js:250` | innerHTML | UNREVIEWED | `date`; `index` |
| `app/views/dashboard.js:287` | innerHTML | markup-unreviewed | `activity.weekSeconds.map((seconds, index) => { const height = seconds ` |
| `app/views/dashboard.js:291` | innerHTML | escaped |  |
| `app/views/dashboard.js:295` | innerHTML | UNREVIEWED | `todayMinutes`; `goal`; `goal` |
| `app/views/dashboard.js:296` | innerHTML | UNREVIEWED | `learned`; `checked`; `ctx.state.minutes` |
| `app/views/dashboard.js:326` | innerHTML | markup-unreviewed | `dailySteps.map((step, index) => { const action = step.action.page ? `d` |
| `app/views/dashboard.js:331` | innerHTML | UNREVIEWED | `cardSessionSize`; `checked` |
| `app/views/dashboard.js:335` | innerHTML | UNREVIEWED | `dueCourseReviews`; `pluralUk(dueCourseReviews, ['урок чекає', 'уроки чекають', 'уроків чек` |
| `app/views/diagnostics.js:25` | innerHTML | UNREVIEWED | `emptyStateMarkup('Перевірок поки немає', 'Після помилки система може з` |
| `app/views/diagnostics.js:49` | innerHTML | UNREVIEWED | `open.slice(0, 2).map(card)`; `queued.map(card)`; `closed.map(card)` |
| `app/views/error_log.js:48` | innerHTML | UNREVIEWED | `emptyStateMarkup('Тут поки тихо', visible.length ? 'За цими фільтрами ` |
| `app/views/error_log.js:67` | innerHTML | UNREVIEWED | `groupedMarkup`; `entries.slice(0, limit).map(attempt => { const question = questionById`; `remaining` |
| `app/views/knowledge_map.js:84` | innerHTML | literal |  |
| `app/views/knowledge_map.js:104` | innerHTML | UNREVIEWED | `index`; `layer.map(node)`; `MIN_EVIDENCE` |
| `app/views/knowledge_map.js:150` | innerHTML | UNREVIEWED | `defs`; `paths` |
| `app/views/lesson.js:22` | innerHTML | escaped |  |
| `app/views/lesson.js:23` | innerHTML | UNREVIEWED | `index`; `index`; `label` |
| `app/views/lesson.js:28` | innerHTML | UNREVIEWED | `label`; `paragraphs(lesson[key])` |
| `app/views/lesson.js:31` | innerHTML | UNREVIEWED | `index` |
| `app/views/lesson.js:33` | innerHTML | escaped |  |
| `app/views/lesson.js:37` | innerHTML | literal |  |
| `app/views/lesson.js:40` | innerHTML | literal |  |
| `app/views/lesson.js:50` | insertAdjacentHTML | escaped |  |
| `app/views/lesson.js:58` | insertAdjacentHTML | UNREVIEWED | `routeAction`; `sourceLine` |
| `app/views/lesson.js:61` | innerHTML | UNREVIEWED | `LESSON_STEPS[Math.min(lessonView.step + 1, LESSON_STEPS.length - 1)][1` |
| `app/views/progress.js:9` | innerHTML | UNREVIEWED | `emptyStateMarkup('Тут з’явиться карта тем', 'Після перших відповідей п` |
| `app/views/progress.js:26` | innerHTML | UNREVIEWED | `started.map(row)`; `untouched.map(row)` |
| `app/views/progress.js:46` | innerHTML | UNREVIEWED | `days` |
| `app/views/progress.js:58` | innerHTML | UNREVIEWED | `emptyStateMarkup('Відзнаки ще попереду', 'Вони з’являються за навчальн` |
| `app/views/progress.js:66` | innerHTML | UNREVIEWED | `new Date(attempt.timestamp).toLocaleDateString('uk-UA', {day: 'numeric`; `emptyStateMarkup('Історія поки порожня', 'Перша відповідь збереже тут ` |
| `app/views/progress.js:75` | innerHTML | UNREVIEWED | `rows.slice().reverse().map(row => { const mistakes = (row.errorQuestio`; `emptyStateMarkup('Пробників ще немає', 'Завершений варіант зʼявиться т` |
| `app/views/subject_hub.js:30` | innerHTML | markup-unreviewed | `tiles.map(tile => { const action = tile.id.startsWith('year:') ? 'year` |
| `app/views/subjects.js:30` | innerHTML | UNREVIEWED | `shown.map(subjectCard)` |
| `app/views/subjects.js:31` | innerHTML | UNREVIEWED | `subjects.map(subjectCard)` |
| `app/views/subjects.js:34` | innerHTML | escaped |  |
| `app/views/subjects.js:35` | innerHTML | escaped |  |
| `app/views/subjects.js:36` | innerHTML | escaped |  |
| `app/views/subjects.js:40` | innerHTML | escaped |  |
| `app/views/subjects.js:57` | innerHTML | markup-unreviewed | `subject.topics.map((topic, index) => { const mastery = getMastery(topi` |
