# 06. Приватність, джерела й поняття

Поля експорту, локальне зберігання, межі та порядок видалення описані в `docs/PRIVACY.md`. Контроль точного allowlist JSON-експорту є у `tests/model.test.mjs`; CSV поля визначені в `app/model.js` як `ATTEMPT_CSV_COLUMNS`.

## Наукові джерела

1. Corbett, A. T., & Anderson, J. R. (1995). *Knowledge Tracing: Modeling the Acquisition of Procedural Knowledge*. User Modeling and User-Adapted Interaction, 4, 253–278. [DOI: 10.1007/BF01099821](https://doi.org/10.1007/BF01099821). Джерело класичної моделі трасування знань; параметри в цьому прототипі не калібровані за статтею.
2. Pardos, Z. A., & Heffernan, N. T. (2011). *KT-IDEM: Introducing Item Difficulty to the Knowledge Tracing Model*. In *User Modeling, Adaptation, and Personalization (UMAP 2011)*. [Author-hosted paper](https://people.csail.mit.edu/zp/papers/UMAP2011_IDEM.pdf). У статті item difficulty додається через item-conditioned guess/slip у Bayesian network; наш синтетичний експеримент є лише перевіркою спорідненої ідеї, не реплікацією статті.
2. Tatsuoka, K. K. (1983). *Rule Space: An Approach for Dealing with Misconceptions Based on Item Response Theory*. Journal of Educational Measurement, 20(4), 345–354. [DOI: 10.1111/j.1745-3984.1983.tb00212.x](https://doi.org/10.1111/j.1745-3984.1983.tb00212.x). Правило-простір — психометричний підхід до аналізу патернів помилок. Каталог дистракторів у «Векторі» не є реалізацією Rule Space.
3. Doignon, J.-P., & Falmagne, J.-C. (1999). *Knowledge Spaces*. Springer. [DOI: 10.1007/978-3-642-58625-5](https://doi.org/10.1007/978-3-642-58625-5). Формальна основа моделей структур знань; наявний навчальний граф — авторська спрощена DAG-онтологія, не повна Knowledge Space Theory.

## Термінологічні межі

- BKT — послідовна модель прихованого володіння однією навичкою з параметрами slip, guess і learn.
- IRT 2PL потребує оцінених параметрів складності та дискримінації завдань; цей прототип їх не має.
- Rule Space і Q-матриця описують структуровані атрибути/патерни; лише присвоєння тегу дистрактору не дає валідованої когнітивної класифікації.
- Граф у коді допомагає структурувати передумови та генерувати рекомендації; ребра ще потребують предметного підтвердження.
