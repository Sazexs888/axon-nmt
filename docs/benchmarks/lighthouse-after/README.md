# Lighthouse «після» — задача 65

Жодна оптимізація швидкості не залишилась у коді: обидві перевірені гіпотези не дали ефекту ≥ 10 % і відкочені (вимога завдання). Тому окремого стану «після» немає. Звіти обох спроб лежать у `docs/benchmarks/experiments/`:

- `B-pause-atom-under-modal/`: прозорі підписи «атома» без `backdrop-filter` + пауза анімацій під відкритим модальним вікном. TBT 2089 мс проти 1772 (у межах шуму), Performance 36 проти 49 → відкочено.
- `C-diagnostic-no-filters/`: **діагностика, не оптимізація**. Тимчасово вимкнено всі `filter` і `backdrop-filter`: TBT 1497 проти 1772 (у межах розкиду 1345–2136), Performance 38 → фільтри не є причиною; відкочено.

Таблиці друкує `py scripts/lighthouse_summary.py docs/benchmarks/lighthouse-before docs/benchmarks/experiments/<папка>`. Пояснення — `docs/WORK_JOURNAL_65.md`, етап 3.
