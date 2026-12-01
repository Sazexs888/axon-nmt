# Покриття математичних навичок офіційними завданнями НМТ/ЗНО

> Автоматично зібрана інвентаризація, а не твердження про повне покриття програми. Кількість означає число завдань у поточному індексі, де авторська розмітка вказує навичку. Метадані draft не є експертно підтвердженою Q-матрицею.

Джерело структури програми: [сторінка УЦОЯО «Математика — НМТ-2026»](https://testportal.gov.ua/matematyka-2026/), де зміст НМТ пов’язаний із програмою ЗНО з математики. Цей файл вимірює внесений набір відкритих банків, а не перелік усіх пунктів програми; перед заявою про програмне покриття теми треба звірити з конкретною чинною редакцією програми.

## Склад банку

| Файл | Завдань |
|---|---:|
| `zno-2019-math-main.json` | 27 |
| `zno-2020-math-main.json` | 6 |
| `zno-2021-math-main.json` | 7 |
| `nmt-2023-demo.json` | 22 |
| `nmt-2024-demo.json` | 22 |
| `nmt-2025-lrc-math-1.json` | 22 |
| `nmt-2025-lrc-math-2.json` | 22 |
| `nmt-2026-demo.json` | 22 |
| **Разом** | **150** |

## Навичка × офіційні завдання

| Навичка | Тема | К-сть | Ідентифікатори | Статус покриття |
|---|---|---:|---|---|
| Об’єм прямокутного паралелепіпеда (`math.skill.box_volume`) | `math.solids` | 0 | — | немає офіційних завдань |
| Сполучення без повторень (`math.skill.combinations`) | `math.combinatorics` | 0 | — | немає офіційних завдань |
| Правила суми й добутку (`math.skill.combinatorics_sum_product`) | `math.combinatorics` | 0 | — | немає офіційних завдань |
| Обчислення кубічного кореня (`math.skill.cube_root`) | `math.powers_roots` | 1 | official-nmt26-math-09 | є в банку |
| Об’єм куба (`math.skill.cube_volume`) | `math.solids` | 3 | official-zno2020-math-05, official-nmt26-math-05, official-nmt26-math-21 | є в банку |
| Обчислення похідної в точці (`math.skill.derivative_at_point`) | `math.derivative` | 2 | official-nmt24-math-15, official-nmt25-math-1-19 | є в банку |
| Правило похідної степеневої функції (`math.skill.derivative_power_rule`) | `math.derivative` | 1 | official-nmt24-math-15 | є в банку |
| Похідні синуса й косинуса (`math.skill.derivative_trigonometric`) | `math.derivative` | 1 | official-nmt25-math-2-12 | є в банку |
| Множення степенів з однаковою основою (`math.skill.exponent_product`) | `math.powers_roots` | 0 | — | немає офіційних завдань |
| Застосування правил степенів (`math.skill.exponent_rules`) | `math.powers_roots` | 0 | — | немає офіційних завдань |
| Розв’язування найпростіших показникових рівнянь (`math.skill.exponential_equations`) | `math.exponential_logarithmic` | 1 | official-nmt25-math-2-11 | є в банку |
| Дії зі звичайними дробами (`math.skill.fraction_operations`) | `math.numbers` | 9 | official-zno2019-math-12, official-zno2021-math-06, official-nmt23-math-10, official-nmt24-math-08, official-nmt24-math-17, official-nmt25-math-1-04, official-nmt26-math-03, official-nmt26-math-07, official-nmt26-math-17 | є в банку |
| Обчислення значення функції (`math.skill.function_evaluation`) | `math.functions` | 32 | official-zno2019-math-07, official-zno2019-math-09, official-zno2019-math-10, official-zno2019-math-14, official-zno2019-math-15-add, official-zno2019-math-18-add, official-zno2019-math-21-add, official-zno2020-math-06, official-zno2021-math-11, official-nmt23-math-07, official-nmt23-math-08, official-nmt23-math-16, official-nmt23-math-19, official-nmt24-math-07, official-nmt24-math-13, official-nmt24-math-16, official-nmt25-math-1-01, official-nmt25-math-1-06, official-nmt25-math-1-09, official-nmt25-math-1-14, official-nmt25-math-1-16, official-nmt25-math-1-17, official-nmt25-math-1-22, official-nmt25-math-2-06, official-nmt25-math-2-17, official-nmt25-math-2-19, official-nmt26-math-04, official-nmt26-math-06, official-nmt26-math-12, official-nmt26-math-16, official-nmt26-math-19, official-nmt26-math-22 | є в банку |
| Вибір геометричної моделі та формули (`math.skill.geometry_model`) | `math.geometry` | 24 | official-zno2019-math-02, official-zno2019-math-13-add, official-zno2019-math-23-add, official-zno2019-math-24-add, official-zno2019-math-26-add, official-zno2019-math-30-add, official-zno2020-math-09, official-zno2021-math-09, official-nmt23-math-18, official-nmt24-math-05, official-nmt24-math-09, official-nmt24-math-18, official-nmt24-math-21, official-nmt25-math-1-02, official-nmt25-math-1-08, official-nmt25-math-1-15, official-nmt25-math-1-18, official-nmt25-math-2-02, official-nmt25-math-2-10, official-nmt25-math-2-22, official-nmt26-math-02, official-nmt26-math-10, official-nmt26-math-15, official-nmt26-math-18 | є в банку |
| Імовірність спільної появи незалежних подій (`math.skill.independent_events`) | `math.probability` | 2 | official-zno2020-math-08, official-nmt24-math-20 | є в банку |
| Запис розв’язку нерівності інтервалом (`math.skill.inequality_interval_notation`) | `math.inequalities` | 0 | — | немає офіційних завдань |
| Розкриття дужок у лінійному рівнянні (`math.skill.linear_distributive`) | `math.linear_equations` | 2 | official-nmt25-math-2-04, official-nmt26-math-14 | є в банку |
| Ділення на коефіцієнт (`math.skill.linear_division`) | `math.linear_equations` | 0 | — | немає офіційних завдань |
| Розв’язування лінійних нерівностей (`math.skill.linear_inequality`) | `math.inequalities` | 6 | official-zno2019-math-08, official-nmt23-math-11, official-nmt24-math-06, official-nmt25-math-1-03, official-nmt25-math-2-14, official-nmt26-math-13 | є в банку |
| Вибір оберненої дії (`math.skill.linear_inverse`) | `math.linear_equations` | 3 | official-zno2019-math-04, official-zno2021-math-10, official-nmt24-math-11 | є в банку |
| Рівносильне перенесення доданків (`math.skill.linear_transposition`) | `math.linear_equations` | 9 | official-zno2019-math-16-add, official-zno2019-math-28-add, official-zno2020-math-04, official-zno2021-math-04, official-nmt23-math-06, official-nmt24-math-04, official-nmt25-math-1-11, official-nmt25-math-2-09, official-nmt26-math-14 | є в банку |
| Означення логарифма (`math.skill.logarithm_definition`) | `math.exponential_logarithmic` | 0 | — | немає офіційних завдань |
| Властивості логарифмів (`math.skill.logarithm_properties`) | `math.exponential_logarithmic` | 0 | — | немає офіційних завдань |
| Середнє арифметичне (`math.skill.mean`) | `math.probability` | 6 | official-zno2019-math-11, official-nmt23-math-01, official-nmt23-math-20, official-nmt24-math-02, official-nmt26-math-01, official-nmt26-math-20 | є в банку |
| Перехід між числом, дробом і часткою (`math.skill.number_representation`) | `math.numbers` | 12 | official-zno2019-math-01, official-zno2019-math-22-add, official-nmt23-math-02, official-nmt23-math-05, official-nmt23-math-17, official-nmt24-math-01, official-nmt24-math-10, official-nmt25-math-2-03, official-nmt25-math-2-13, official-nmt26-math-03, official-nmt26-math-07, official-nmt26-math-17 | є в банку |
| Обчислення відсотка від числа (`math.skill.percent`) | `math.numbers` | 3 | official-zno2019-math-25-add, official-nmt25-math-1-07, official-nmt25-math-2-07 | є в банку |
| Перестановки та розміщення (`math.skill.permutations_arrangements`) | `math.combinatorics` | 0 | — | немає офіційних завдань |
| Головний квадратний корінь (`math.skill.principal_square_root`) | `math.powers_roots` | 1 | official-nmt26-math-09 | є в банку |
| Елементарна ймовірність і простір результатів (`math.skill.probability_basics`) | `math.probability` | 5 | official-zno2019-math-29-add, official-nmt25-math-1-20, official-nmt25-math-2-01, official-nmt25-math-2-20, official-nmt26-math-20 | є в банку |
| Розпізнавання різниці та позиції члена прогресії (`math.skill.progression_identification`) | `math.progressions` | 2 | official-zno2019-math-27-add, official-nmt25-math-1-12 | є в банку |
| Сума перших членів прогресії (`math.skill.progression_sum`) | `math.progressions` | 1 | official-nmt24-math-19 | є в банку |
| n-й член арифметичної прогресії (`math.skill.progression_term`) | `math.progressions` | 1 | official-nmt23-math-13 | є в банку |
| Розкладання квадратного тричлена для пошуку коренів (`math.skill.quadratic_factorization`) | `math.quadratic_equations` | 4 | official-zno2019-math-03, official-nmt23-math-22, official-nmt24-math-22, official-nmt25-math-1-13 | є в банку |
| Знаки квадратного тричлена на проміжках (`math.skill.quadratic_inequality`) | `math.inequalities` | 0 | — | немає офіційних завдань |
| Периметр і виміри прямокутника (`math.skill.rectangle_measure`) | `math.geometry` | 2 | official-nmt25-math-2-15, official-nmt25-math-2-18 | є в банку |
| Коефіцієнт нахилу за координатами (`math.skill.slope`) | `math.functions` | 1 | official-nmt25-math-2-16 | є в банку |
| Розрізнення довжини, площі й об’єму (`math.skill.solid_units`) | `math.solids` | 15 | official-zno2019-math-06, official-zno2019-math-17-add, official-zno2021-math-03, official-nmt23-math-03, official-nmt23-math-14, official-nmt23-math-21, official-nmt24-math-03, official-nmt24-math-12, official-nmt25-math-1-05, official-nmt25-math-1-21, official-nmt25-math-2-05, official-nmt25-math-2-08, official-nmt25-math-2-21, official-nmt26-math-05, official-nmt26-math-21 | є в банку |
| Сума кутів трикутника (`math.skill.triangle_angles`) | `math.geometry` | 10 | official-zno2021-math-05, official-nmt23-math-04, official-nmt23-math-09, official-nmt23-math-12, official-nmt24-math-09, official-nmt25-math-1-10, official-nmt26-math-02, official-nmt26-math-10, official-nmt26-math-15, official-nmt26-math-18 | є в банку |
| Корені тригонометричних рівнянь на проміжку (`math.skill.trig_periodic_roots`) | `math.trigonometry` | 2 | official-nmt23-math-15, official-nmt26-math-11 | є в банку |
| Тригонометричні відношення в прямокутному трикутнику (`math.skill.trig_ratio`) | `math.trigonometry` | 1 | official-nmt24-math-14 | є в банку |
| Значення тригонометричних функцій стандартних кутів (`math.skill.trig_special_angles`) | `math.trigonometry` | 3 | official-nmt23-math-15, official-nmt24-math-14, official-nmt26-math-11 | є в банку |
| Координати вектора за двома точками (`math.skill.vector_coordinates`) | `math.vectors` | 1 | official-nmt26-math-08 | є в банку |
| Скалярний добуток (`math.skill.vector_dot_product`) | `math.vectors` | 0 | — | немає офіційних завдань |
| Довжина вектора (`math.skill.vector_length`) | `math.vectors` | 0 | — | немає офіційних завдань |
| Добуток коренів за коефіцієнтами (`math.skill.vieta_product`) | `math.quadratic_equations` | 1 | official-zno2020-math-07 | є в банку |
| Знаки у формулах Вієта (`math.skill.vieta_sign`) | `math.quadratic_equations` | 0 | — | немає офіційних завдань |
| Сума коренів за коефіцієнтами (`math.skill.vieta_sum`) | `math.quadratic_equations` | 0 | — | немає офіційних завдань |

## Межі інтерпретації

- Розмітку `skills` створював укладач транскрипції (`skills_source: codex_estimate` у відповідних записах), а не УЦОЯО; предметна перевірка вчителя потрібна.
- Наявність завдання не доводить достатньої кількості, рівномірності складності чи повного покриття компетентності.
- Нульове покриття означає, що навичку не позначено у поточному офіційному банку; це не доводить відсутність її в інших навчальних матеріалах.
- Перегенерувати: `python3 scripts/build_math_coverage.py`; перевірити актуальність: `python3 scripts/build_math_coverage.py --check`.
