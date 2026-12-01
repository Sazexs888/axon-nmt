
## 2026-11-12 — продолжение после проверки №7

- Исправлено: после добавления исторических заданий обновлены index, review packet и service-worker manifest; `check_all.py --skip-simulation` зелёный.
- Курс: проверены заголовки и формулы 7 математических уроков; добавлена карта `docs/COURSE_SYLLABUS.md`.
- Добавлено: первые 3 урока украинского (`phonetics.01–03`), истории (`ancient.01–03`) и английского (`reading.01–03`) с мини-тестами, карточками и авторскими SVG; все `draft`, самопроверка автоматическая, учитель не проверял.
- Добавлено: `docs/OWNER_PHONE_CHECK.md`, `docs/OWNER_NOTES.md`.
- Проверка: `python3 scripts/check_all.py --skip-simulation` — все этапы OK; полный browser-прогон после новых уроков не выполнялся.
- Осталось: ручная проверка владельца №8, затем продолжение масштабирования и предметная вычитка уроков.
- Browser: `qa_browser.py --scenario course` та `--scenario accessibility` — OK; повний `check_all.py --browser` був зупинений після зависання довгого accessibility-проходу, тому не заявляю повний browser green.
- Додано математичні уроки `numbers_expressions.06–08`; після додавання двох мінітестів у кожному `check_course.py` і `check_all.py --skip-simulation` знову OK.
