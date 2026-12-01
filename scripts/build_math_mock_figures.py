#!/usr/bin/env python3
"""Add figure-based and multi-step items to the math mock variants (CODEX_TASK_61 A).

For every variant of data/generated/gemini/mock/math.json the script replaces:
  10 — graph of a parabola on a grid (choose its formula);
  13 — right triangle (area via Pythagoras);
  14 — rectangular box (space diagonal);
  15 — vector on a coordinate grid (length);
  19 — parameter (quadratic with two distinct roots of one sign), short answer;
  20 — optimisation with a figure (fence along a river), short answer;
  22 — solid of revolution with a figure (cone), short answer.
The SVG, the prompt, the key and every distractor are computed from ONE set of
parameters, so the picture always matches the question. Output is deterministic.

    python3 scripts/build_math_mock_figures.py          # rewrite the mock file
    python3 scripts/build_math_mock_figures.py --check  # fail if the file is stale
"""
import argparse, json, math, random, sys
from fractions import Fraction
from pathlib import Path

PATH = Path(__file__).resolve().parents[1] / 'data/generated/gemini/mock/math.json'
INK, GRID, ACC = '#26334a', '#d5dbe5', '#1f6feb'


def svg(w, h, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>{body}</svg>')


def text(x, y, s, size=16, anchor='middle'):
    return f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" font-family="sans-serif" text-anchor="{anchor}" fill="{INK}">{s}</text>'


def num(x):
    x = Fraction(x)
    s = str(x.numerator) if x.denominator == 1 else f'{float(x):g}'
    return s.replace('.', ',').replace('-', '−')


def place(correct, wrong, rnd):
    """Insert the key at a random position; return choices, answer index."""
    ans = rnd.randrange(len(wrong) + 1)
    choices = wrong[:ans] + [correct] + wrong[ans:]
    assert len(set(choices)) == len(choices), choices
    return choices, ans


def pick(correct, cand, n=4):
    """First n distinct candidates different from the key; returns (wrong list, notes dict)."""
    wrong, notes = [], {}
    for v, note in cand:
        if v != correct and v not in notes:
            wrong.append(v); notes[v] = note
        if len(wrong) == n:
            return wrong, notes
    raise AssertionError(f'not enough distinct distractors for {correct}: {cand}')


def wrong_notes(choices, ans, notes):
    """notes: dict choice->explanation, returned in choice order without the key."""
    return [f'«{c}» — {notes[c]}' for i, c in enumerate(choices) if i != ans]


def grid_box(lo=-6, hi=6, size=300):
    s = size / (hi - lo)
    X = lambda x: (x - lo) * s
    Y = lambda y: (hi - y) * s
    parts = [f'<path d="' + ''.join(f'M{X(i):.0f} 0V{size}M0 {Y(i):.0f}H{size}' for i in range(lo, hi + 1)) + f'" stroke="{GRID}" stroke-width="1" fill="none"/>',
             f'<path d="M0 {Y(0):.0f}H{size}M{X(0):.0f} 0V{size}" stroke="{INK}" stroke-width="2" fill="none"/>',
             text(size - 8, Y(0) - 6, 'x', 15, 'end'), text(X(0) + 10, 14, 'y', 15, 'start'),
             text(X(0) - 8, Y(0) + 16, 'O', 14), text(X(1), Y(0) + 16, '1', 13), text(X(0) - 8, Y(1) + 5, '1', 13)]
    return X, Y, parts


# ---------------------------------------------------------------- 10: parabola
def item_parabola(k, rnd):
    p, q, a = [(1, -3, 1), (2, 1, -1), (-1, -2, 1), (3, -1, 1), (-2, 2, -1), (1, -4, 1)][k]
    X, Y, parts = grid_box()
    pts = [(x / 10, a * (x / 10 - p) ** 2 + q) for x in range(-60, 61)]
    pts = [(x, y) for x, y in pts if -6 <= y <= 6]
    parts.append('<polyline points="' + ' '.join(f'{X(x):.1f},{Y(y):.1f}' for x, y in pts) + f'" fill="none" stroke="{ACC}" stroke-width="3"/>')
    parts.append(f'<circle cx="{X(p):.0f}" cy="{Y(q):.0f}" r="4" fill="{INK}"/>')
    sg = lambda v: f'− {abs(v)}' if v < 0 else f'+ {v}'
    lead = '' if a == 1 else '−'
    f = lambda pp, qq, aa=a: f'$y = {"" if aa == 1 else "-"}(x {sg(-pp)})^2 {sg(qq)}$'.replace('+ -', '− ')
    correct = f(p, q)
    cand = [(f(-p, q), 'знак зсуву вздовж осі Ox переплутано: вершина була б у точці з абсцисою ' + num(-p) + '.'),
            (f(p, -q), 'вершина була б у точці з ординатою ' + num(-q) + ', а на рисунку вона на висоті ' + num(q) + '.'),
            (f(p, q, -a), 'вітки такої параболи напрямлені ' + ('вниз' if a == 1 else 'вгору') + ', а на рисунку — ' + ('вгору' if a == 1 else 'вниз') + '.'),
            (f(q, p), 'координати вершини переставлено місцями: вершина була б у точці (' + num(q) + '; ' + num(p) + ').')]
    notes = {c: n for c, n in cand}
    choices, ans = place(correct, [c for c, _ in cand], rnd)
    alt = f'Парабола з вершиною в точці ({num(p)}; {num(q)}), вітки напрямлені {"вгору" if a == 1 else "вниз"}; координатна сітка з одиничним відрізком.'
    return {'topic': 'Функції та графіки', 'skill_tags': ['quadratic_function', 'graph_reading'], 'difficulty': 2,
            'prompt': 'На рисунку зображено графік функції — параболу. Укажіть формулу, що задає цю функцію.',
            'choices': choices, 'answer': ans,
            'hint': 'Знайдіть на рисунку вершину параболи й подивіться, куди напрямлені вітки.',
            'explanation': {'idea': 'Парабола $y=a(x-p)^2+q$ має вершину $(p;q)$; при $a>0$ вітки вгору, при $a<0$ — вниз.',
                            'steps': [f'За рисунком вершина — точка $({num(p)};{num(q)})$, отже $p={num(p)}$, $q={num(q)}$.',
                                      f'Вітки напрямлені {"вгору" if a == 1 else "вниз"}, тож $a={lead}1$.',
                                      f'Формула: {correct}.'],
                            'answer': f'Правильна відповідь: {correct}.', 'wrong_options': wrong_notes(choices, ans, notes),
                            'typical_error': 'Писати $(x+p)^2$ для вершини з абсцисою $p$: знак у дужках протилежний до координати.'},
            # The visible caption must not give away the vertex; the full description stays in aria-label.
            'illustration_svg': svg(300, 300, alt, ''.join(parts)), 'illustration_alt': 'Графік функції на координатній сітці (одиничний відрізок — 1 клітинка).'}


# ---------------------------------------------------------------- 13: right triangle
def item_triangle(k, rnd):
    ac, bc, ab = [(6, 8, 10), (5, 12, 13), (9, 12, 15), (8, 15, 17), (12, 16, 20), (7, 24, 25)][k]
    area = Fraction(ac * bc, 2)
    W, H = 320, 230
    A, C = (40, 190), (40 + 220, 190)
    B = (40 + 220, 190 - 150)
    body = (f'<polygon points="{A[0]},{A[1]} {C[0]},{C[1]} {B[0]},{B[1]}" fill="none" stroke="{INK}" stroke-width="2.5"/>'
            f'<path d="M{C[0]-16} {C[1]}V{C[1]-16}H{C[0]}" fill="none" stroke="{INK}" stroke-width="1.5"/>'
            + text(A[0] - 14, A[1] + 6, 'A', 18) + text(C[0] + 14, C[1] + 6, 'C', 18) + text(B[0] + 14, B[1], 'B', 18)
            + text((A[0] + C[0]) / 2, A[1] + 24, str(ac), 17) + text((A[0] + B[0]) / 2 - 14, (A[1] + B[1]) / 2 - 8, str(ab), 17))
    alt = f'Прямокутний трикутник ABC з прямим кутом C; катет AC = {ac}, гіпотенуза AB = {ab}.'
    vals = {num(area): None, num(ac * bc): 'забули поділити добуток катетів на 2.',
            num(Fraction(ac * ab, 2)): 'гіпотенузу AB взято як катет: площу рахують через два катети.',
            num(Fraction(bc * ab, 2)): 'перемножено катет BC і гіпотенузу AB замість двох катетів.',
            num(Fraction(ac * (ab - ac), 2)): f'катет BC знайдено як різницю {ab} − {ac} замість теореми Піфагора.'}
    correct = num(area)
    wrong = [v for v in vals if v != correct][:4]
    choices, ans = place(correct, wrong, rnd)
    return {'topic': 'Планіметрія', 'skill_tags': ['pythagorean_theorem', 'triangle_area'], 'difficulty': 2,
            'prompt': f'У прямокутному трикутнику $ABC$ ($\\angle C = 90^\\circ$) катет $AC = {ac}$, гіпотенуза $AB = {ab}$ (див. рисунок). Знайдіть площу трикутника $ABC$.',
            'choices': choices, 'answer': ans,
            'hint': 'Площу прямокутного трикутника рахують через два катети. Другий катет знайдіть за теоремою Піфагора.',
            'explanation': {'idea': 'Площа прямокутного трикутника — половина добутку катетів; невідомий катет дає теорема Піфагора.',
                            'steps': [f'$BC = \\sqrt{{AB^2 - AC^2}} = \\sqrt{{{ab**2} - {ac**2}}} = \\sqrt{{{bc**2}}} = {bc}$.',
                                      f'$S = \\dfrac{{AC \\cdot BC}}{{2}} = \\dfrac{{{ac} \\cdot {bc}}}{{2}} = {correct}$.'],
                            'answer': f'Правильна відповідь: {correct}.', 'wrong_options': wrong_notes(choices, ans, vals),
                            'typical_error': 'Брати гіпотенузу як один із множників у формулі площі.'},
            'illustration_svg': svg(W, H, alt, body), 'illustration_alt': alt}


# ---------------------------------------------------------------- 14: box diagonal
def item_box(k, rnd):
    a, b, c = [(1, 2, 2), (2, 3, 6), (1, 4, 8), (2, 6, 9), (4, 4, 7), (2, 10, 11)][k]
    d = math.isqrt(a * a + b * b + c * c); assert d * d == a * a + b * b + c * c
    ox, oy, s, dx, dy = 60, 200, 150, 60, -45
    P = lambda u, v, w: (ox + u * s + w * dx, oy - v * 110 + w * dy)
    v = {n: P(*n) for n in [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]}
    seg = lambda p, q, dash=False: f'<line x1="{v[p][0]:.0f}" y1="{v[p][1]:.0f}" x2="{v[q][0]:.0f}" y2="{v[q][1]:.0f}" stroke="{INK}" stroke-width="2"' + (' stroke-dasharray="6 5"' if dash else '') + '/>'
    hidden = {((0, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 1)), ((0, 0, 1), (0, 1, 1))}
    edges = [((0, 0, 0), (1, 0, 0)), ((1, 0, 0), (1, 1, 0)), ((1, 1, 0), (0, 1, 0)), ((0, 1, 0), (0, 0, 0)),
             ((1, 0, 0), (1, 0, 1)), ((1, 1, 0), (1, 1, 1)), ((0, 1, 0), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)), ((1, 1, 1), (0, 1, 1))] + list(hidden)
    body = ''.join(seg(p, q, (p, q) in hidden) for p, q in edges)
    body += f'<line x1="{v[(0,0,0)][0]:.0f}" y1="{v[(0,0,0)][1]:.0f}" x2="{v[(1,1,1)][0]:.0f}" y2="{v[(1,1,1)][1]:.0f}" stroke="{ACC}" stroke-width="2.5" stroke-dasharray="8 5"/>'
    body += text(ox + s / 2, oy + 22, str(a)) + text(ox - 16, oy - 55, str(b)) + text(ox + s + dx / 2 + 14, oy + dy / 2 + 6, str(c), 16, 'start')
    alt = f'Прямокутний паралелепіпед з ребрами {a}, {b} і {c}; пунктиром виділено діагональ паралелепіпеда.'
    face = a * a + b * b
    notes = {
             str(a + b + c): 'додано довжини ребер замість теореми Піфагора для простору.',
             str(a * a + b * b + c * c): f'знайдено квадрат діагоналі, але не добуто корінь: $\\sqrt{{{a*a+b*b+c*c}}} = {d}$.',
             f'$\\sqrt{{{face}}}$': 'це діагональ грані (основи), а не всього паралелепіпеда — третє ребро не враховано.',
             f'$\\sqrt{{{face}}} + {c}$': 'діагональ основи й висоту не можна просто додати: вони утворюють прямокутний трикутник.'}
    correct = str(d)
    wrong, notes = pick(correct, list(notes.items()) + [(str(d + 1), 'під час добування кореня з суми квадратів допущено помилку на одиницю.')])
    choices, ans = place(correct, wrong, rnd)
    return {'topic': 'Стереометрія', 'skill_tags': ['cuboid', 'space_diagonal'], 'difficulty': 2,
            'prompt': f'Виміри прямокутного паралелепіпеда дорівнюють ${a}$, ${b}$ і ${c}$ (див. рисунок). Знайдіть довжину діагоналі паралелепіпеда.',
            'choices': choices, 'answer': ans,
            'hint': 'Квадрат діагоналі прямокутного паралелепіпеда дорівнює сумі квадратів трьох його вимірів.',
            'explanation': {'idea': 'Діагональ прямокутного паралелепіпеда: $d = \\sqrt{a^2 + b^2 + c^2}$.',
                            'steps': [f'$d^2 = {a}^2 + {b}^2 + {c}^2 = {a*a} + {b*b} + {c*c} = {d*d}$.', f'$d = \\sqrt{{{d*d}}} = {d}$.'],
                            'answer': f'Правильна відповідь: {d}.', 'wrong_options': wrong_notes(choices, ans, notes),
                            'typical_error': 'Обчислити діагональ грані замість діагоналі паралелепіпеда.'},
            'illustration_svg': svg(330, 250, alt, body), 'illustration_alt': alt}


# ---------------------------------------------------------------- 15: vector on grid
def item_vector(k, rnd):
    (x1, y1), (dx, dy) = [((-4, -2), (3, 4)), ((-3, 3), (4, -3)), ((-5, -4), (8, 6)), ((-2, -5), (6, 8)), ((4, -1), (-3, 4)), ((3, 4), (-6, -8))][k]
    x2, y2 = x1 + dx, y1 + dy
    L = math.isqrt(dx * dx + dy * dy); assert L * L == dx * dx + dy * dy
    lo, hi = -6, 6
    X, Y, parts = grid_box(lo, hi)
    parts.append(f'<line x1="{X(x1):.0f}" y1="{Y(y1):.0f}" x2="{X(x2):.0f}" y2="{Y(y2):.0f}" stroke="{ACC}" stroke-width="3"/>')
    ang = math.atan2(-(Y(y2) - Y(y1)), X(x2) - X(x1))
    ln = math.hypot(X(x2) - X(x1), Y(y2) - Y(y1)); ux, uy = (X(x2) - X(x1)) / ln, (Y(y2) - Y(y1)) / ln; nx, ny = -uy, ux  # label offsets along/aside the vector
    tip = (X(x2), Y(y2))
    wing = lambda t: (tip[0] - 14 * math.cos(ang - t), tip[1] + 14 * math.sin(ang - t))
    (lx, ly), (rx, ry) = wing(0.4), wing(-0.4)
    parts.append(f'<polygon points="{tip[0]:.1f},{tip[1]:.1f} {lx:.1f},{ly:.1f} {rx:.1f},{ry:.1f}" fill="{ACC}"/>')
    parts += [f'<circle cx="{X(x1):.0f}" cy="{Y(y1):.0f}" r="4" fill="{INK}"/>', text(X(x1) - 18 * ux - 6 * nx, Y(y1) - 18 * uy - 6 * ny + 5, 'A', 16), text(X(x2) + 18 * ux - 6 * nx, Y(y2) + 18 * uy - 6 * ny + 5, 'B', 16)]
    alt = f'Вектор AB на координатній сітці: початок A({num(x1)}; {num(y1)}), кінець B({num(x2)}; {num(y2)}).'
    sq = lambda n: str(math.isqrt(n)) if math.isqrt(n) ** 2 == n else f'$\\sqrt{{{n}}}$'
    correct = str(L)
    wrong, notes = pick(correct, [
             (str(abs(dx) + abs(dy)), 'додано модулі координат вектора замість теореми Піфагора.'),
             (str(dx * dx + dy * dy), f'знайдено квадрат довжини, корінь не добуто: $\\sqrt{{{dx*dx+dy*dy}}} = {L}$.'),
             (sq(x2 * x2 + y2 * y2), 'це відстань від початку координат до точки B, а не довжина вектора AB.'),
             (sq((x1 + x2) ** 2 + (y1 + y2) ** 2), 'координати точок додано, а треба віднімати: координати вектора — різниця координат кінця й початку.'),
             (str(abs(dx * dy)), 'перемножено координати вектора замість того, щоб скласти їхні квадрати.'),
             (str(L + abs(dx)), 'до довжини помилково додано ще одну координату вектора.')])
    choices, ans = place(correct, wrong, rnd)
    return {'topic': 'Вектори', 'skill_tags': ['vector_coordinates', 'vector_length'], 'difficulty': 2,
            'prompt': 'На координатній площині зображено вектор $\\overrightarrow{AB}$ (див. рисунок). Знайдіть довжину цього вектора.',
            'choices': choices, 'answer': ans,
            'hint': 'Визначте за сіткою координати точок A і B, знайдіть координати вектора як різницю, а потім його довжину.',
            'explanation': {'idea': 'Для $\\overrightarrow{AB}(x;y)$ довжина $|\\overrightarrow{AB}| = \\sqrt{x^2 + y^2}$, де координати — різниця координат кінця й початку.',
                            'steps': [f'За рисунком $A({num(x1)};{num(y1)})$, $B({num(x2)};{num(y2)})$.',
                                      f'$\\overrightarrow{{AB}} = ({num(x2)} - ({num(x1)});\\ {num(y2)} - ({num(y1)})) = ({num(dx)};{num(dy)})$.',
                                      f'$|\\overrightarrow{{AB}}| = \\sqrt{{{dx*dx} + {dy*dy}}} = {L}$.'],
                            'answer': f'Правильна відповідь: {L}.', 'wrong_options': wrong_notes(choices, ans, notes),
                            'typical_error': 'Додавати координати точок замість віднімання.'},
            'illustration_svg': svg(300, 300, alt, ''.join(parts)), 'illustration_alt': 'Вектор AB на координатній сітці (одиничний відрізок — 1 клітинка).'}


# ---------------------------------------------------------------- 19: parameter (short)
def item_parameter(k, rnd):
    b, sign, mode = [(2, 'від\'ємні', 'sum'), (3, 'додатні', 'count'), (3, 'від\'ємні', 'sum'), (4, 'додатні', 'count'), (4, 'від\'ємні', 'sum'), (5, 'додатні', 'count')][k]
    lin = f'+ {2*b}x' if sign.startswith('від') else f'- {2*b}x'
    values = list(range(1, b * b))
    ans = sum(values) if mode == 'sum' else len(values)
    what = 'суму всіх цілих значень' if mode == 'sum' else 'кількість цілих значень'
    return {'type': 'short_answer', 'topic': 'Рівняння з параметром', 'skill_tags': ['parameter', 'vieta', 'discriminant'], 'difficulty': 3,
            'prompt': f'Знайдіть {what} параметра $a$, при яких рівняння $x^2 {lin} + a = 0$ має два різні {sign} корені.',
            'answer_value': str(ans), 'accepted': [str(ans)],
            'hint': 'Два різні корені — дискримінант додатний. Знаки коренів визначають їхній добуток і сума (теорема Вієта).',
            'explanation': {'idea': 'Умови: $D > 0$; за Вієтою добуток коренів $a > 0$ (корені одного знака), а знак суми визначає, додатні вони чи від\'ємні.',
                            'steps': [f'$\\dfrac{{D}}{{4}} = {b*b} - a > 0$, тобто $a < {b*b}$.',
                                      f'Добуток коренів $x_1 x_2 = a > 0$ — корені одного знака.',
                                      f'Сума коренів $x_1 + x_2 = {"-" if sign.startswith("від") else ""}{2*b}$ — тому обидва корені {sign}.',
                                      f'Отже, $0 < a < {b*b}$; цілі значення: $1, 2, \\ldots, {b*b-1}$.',
                                      (f'Їхня сума: $\\dfrac{{{b*b-1} \\cdot {b*b}}}{{2}} = {ans}$.' if mode == 'sum' else f'Їх кількість: ${ans}$.')],
                            'answer': f'Правильна відповідь: {ans}.',
                            'typical_error': f'Забути умову $a > 0$ і рахувати також $a \\le 0$ (тоді корені різних знаків або один із них дорівнює нулю).'}}


# ---------------------------------------------------------------- 20: optimisation (short, figure)
def item_fence(k, rnd):
    L = [40, 48, 60, 80, 100, 120][k]
    best = Fraction(L * L, 8); x = Fraction(L, 4)
    W, H = 340, 230
    river = 'M10 40 C 60 20, 110 60, 170 40 S 280 20, 330 40'
    body = (f'<path d="{river}" fill="none" stroke="{ACC}" stroke-width="3"/>' + text(300, 26, 'річка', 15)
            + f'<path d="M80 52V190H260V52" fill="none" stroke="{INK}" stroke-width="3"/>'
            + f'<rect x="80" y="52" width="180" height="138" fill="#eef3fb" stroke="none"/>'
            + f'<path d="M80 52V190H260V52" fill="none" stroke="{INK}" stroke-width="3"/>'
            + text(66, 128, 'x', 18, 'end') + text(274, 128, 'x', 18, 'start') + text(170, 212, 'y', 18))
    alt = f'Прямокутна ділянка біля річки: дві сторони x перпендикулярні до берега, сторона y паралельна берегу; огорожа з трьох боків, разом {L} м.'
    return {'type': 'short_answer', 'topic': 'Найбільше значення функції', 'skill_tags': ['derivative', 'optimization'], 'difficulty': 3,
            'prompt': f'Прямокутну ділянку, одна сторона якої проходить уздовж річки, огороджують з трьох інших боків парканом завдовжки ${L}$ м (див. рисунок). Яку найбільшу площу (у м²) може мати така ділянка?',
            'answer_value': num(best), 'accepted': [num(best)],
            'hint': 'Виразіть сторону y через x з умови $2x + y = ' + str(L) + '$, запишіть площу як функцію від x і знайдіть її найбільше значення.',
            'explanation': {'idea': 'Площа $S(x) = x(L - 2x)$ — квадратична функція; її найбільше значення знаходимо через похідну (або вершину параболи).',
                            'steps': [f'$2x + y = {L}$, тому $y = {L} - 2x$, де $0 < x < {num(Fraction(L,2))}$.',
                                      f'$S(x) = x({L} - 2x) = {L}x - 2x^2$.',
                                      f'$S\'(x) = {L} - 4x = 0$, звідки $x = {num(x)}$; при переході через цю точку похідна змінює знак з «+» на «−», тож це максимум.',
                                      f'$y = {L} - 2 \\cdot {num(x)} = {num(L - 2*x)}$, $S = {num(x)} \\cdot {num(L - 2*x)} = {num(best)}$.'],
                            'answer': f'Правильна відповідь: {num(best)}.',
                            'typical_error': f'Вважати ділянку квадратом зі стороною ${num(Fraction(L,3))}$ (три рівні сторони): площа ${num(Fraction(L,3)**2)}$ менша за максимальну.'},
            'illustration_svg': svg(W, H, alt, body), 'illustration_alt': alt}


# ---------------------------------------------------------------- 22: cone of revolution (short, figure)
def item_cone(k, rnd):
    a, b = [(3, 4), (6, 2), (3, 5), (6, 4), (4, 6), (5, 3)][k]
    v = Fraction(a * a * b, 3)
    W, H = 320, 260
    axis_x, top, base = 160, 30, 210
    r = 110
    body = (f'<line x1="{axis_x}" y1="{top-10}" x2="{axis_x}" y2="{base+25}" stroke="{INK}" stroke-width="1.5" stroke-dasharray="6 5"/>'
            f'<ellipse cx="{axis_x}" cy="{base}" rx="{r}" ry="22" fill="none" stroke="{GRID}" stroke-width="2"/>'
            f'<line x1="{axis_x-r}" y1="{base}" x2="{axis_x}" y2="{top}" stroke="{GRID}" stroke-width="2"/>'
            f'<polygon points="{axis_x},{top} {axis_x},{base} {axis_x+r},{base}" fill="#eef3fb" stroke="{INK}" stroke-width="2.5"/>'
            f'<path d="M{axis_x} {base-14}H{axis_x+14}V{base}" fill="none" stroke="{INK}" stroke-width="1.5"/>'
            + text(axis_x + r / 2, base + 22, str(a), 17) + text(axis_x - 14, (top + base) / 2, str(b), 17, 'end'))
    alt = f'Прямокутний трикутник з катетами {a} і {b} обертається навколо катета {b}; утворюється конус.'
    return {'type': 'short_answer', 'topic': 'Тіла обертання', 'skill_tags': ['cone', 'solid_of_revolution', 'volume'], 'difficulty': 3,
            'prompt': f'Прямокутний трикутник з катетами ${a}$ см і ${b}$ см обертають навколо катета завдовжки ${b}$ см (див. рисунок). Знайдіть об\'єм $V$ утвореного тіла (у см³). У відповідь запишіть значення $\\dfrac{{V}}{{\\pi}}$.',
            'answer_value': num(v), 'accepted': [num(v)],
            'hint': 'Під час обертання навколо катета утворюється конус. Який катет стає висотою, а який — радіусом основи?',
            'explanation': {'idea': 'Тіло обертання — конус: катет-вісь є висотою, інший катет — радіусом основи; $V = \\dfrac{1}{3}\\pi r^2 h$.',
                            'steps': [f'Висота конуса $h = {b}$ см (катет, навколо якого обертають), радіус $r = {a}$ см.',
                                      f'$V = \\dfrac{{1}}{{3}}\\pi \\cdot {a}^2 \\cdot {b} = {num(v)}\\pi$ см³.',
                                      f'$\\dfrac{{V}}{{\\pi}} = {num(v)}$.'],
                            'answer': f'Правильна відповідь: {num(v)}.',
                            'typical_error': f'Переплутати радіус і висоту: тоді вийде $\\dfrac{{1}}{{3}} \\cdot {b}^2 \\cdot {a} = {num(Fraction(b*b*a,3))}$.'},
            'illustration_svg': svg(W, H, alt, body), 'illustration_alt': alt}


BUILDERS = {10: item_parabola, 13: item_triangle, 14: item_box, 15: item_vector, 19: item_parameter, 20: item_fence, 22: item_cone}


def build(data):
    for k, variant in enumerate(data['variants']):
        rnd = random.Random(f'vektor-math-mock-figures-{k}')
        by_n = {q['n']: q for q in variant['items']}
        for n, fn in BUILDERS.items():
            old = by_n[n]
            new = fn(k, rnd)
            q = {'n': n, 'id': old['id'], 'type': new.pop('type', 'single_choice'), 'stimulus': ''}
            q.update(new)
            q.update({'status': 'draft', 'reviewed_at': None, 'source': 'claude-generator',
                      'generator': 'scripts/build_math_mock_figures.py'})
            for key in ('purposes', 'subject'):
                if key in old:
                    q[key] = old[key]
            variant['items'][variant['items'].index(old)] = q
        figs = sum(1 for q in variant['items'] if q.get('illustration_svg'))
        variant['structure_note'] = (variant.get('structure_note', '').split(' Рисунки:')[0]
                                     + f' Рисунки: {figs} завдань; 19, 20, 22 — багатокрокові (параметр, оптимізація, тіло обертання).')
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    raw = PATH.read_text(encoding='utf-8')
    out = json.dumps(build(json.loads(raw)), ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if out != raw:
            print(f'{PATH}: застарів — запустіть scripts/build_math_mock_figures.py'); sys.exit(1)
        print(f'{PATH}: актуальний'); return
    PATH.write_text(out, encoding='utf-8')
    print('math mock figures rebuilt')


if __name__ == '__main__':
    main()
