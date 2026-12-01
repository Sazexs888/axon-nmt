
## 2026-11-12 — реалізація атома

- Замінено hero-art із планетою на CSS-атом: 3 орбіти, 3 електрони, ядро з 6 частинок, пил і доступні чипи.
- Додано `app/atom.js`: IntersectionObserver, visibility pause, tap excitation; без requestAnimationFrame.
- Додано теми `deep-ocean` і `morning-coffee`; перевірено контраст.
- Перевірки: `check_motion_css.py` OK, `check_contrast.py` OK, `qa_browser.py --scenario screens` OK (11×4), `node --check app/atom.js` OK. Реальний FPS не вимірювався.
- Додано дві теми (`deep-ocean`, `morning-coffee`) і оновлено тест кількості палітр. Повний `check_all.py --skip-simulation` після виправлення тесту: усі етапи OK, Node 127/127.
