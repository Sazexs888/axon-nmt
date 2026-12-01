#!/usr/bin/env python3
"""Build a small, exact-transcription subset of official ZNO math tasks.

Only image-readable items with official answer-key confirmation are included.
All explanatory text is original; source PDFs/keys remain outside the app.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'official' / 'math'
LETTERS = 'АБВГД'
SOURCES = {
  2019: ('zno-2019-math-main', 'ЗНО-2019, математика, основна сесія, зошит 1',
         'https://testportal.gov.ua/wp-content/uploads/2019/05/Matematyka-ZNO_2019-Zoshyt_1.pdf',
         'https://testportal.gov.ua/wp-content/uploads/2019/05/Matematyka-ZNO_2019-Klyuchi.pdf', '2019/05'),
  2020: ('zno-2020-math-main', 'ЗНО-2020, математика, основна сесія, зошит 1',
         'https://testportal.gov.ua/wp-content/uploads/2020/06/Matematyka-ZNO_2020-Zoshyt_1.pdf',
         'https://testportal.gov.ua/wp-content/uploads/2020/06/Matematyka-ZNO_2020-Klyuchi.pdf', '2020/06'),
  2021: ('zno-2021-math-main', 'ЗНО-2021, математика, основна сесія',
         'https://testportal.gov.ua/wp-content/uploads/2021/05/Matematyka-ZNO_2021-osn_sesiya.pdf',
         'https://testportal.gov.ua/wp-content/uploads/2021/05/Matematyka-ZNO_2021-Klyuchi.pdf', '2021/05'),
}
# year, number, prompt, choices, key, topic, skill, steps, check, mistake
ITEMS = [
(2019,4,'Якщо ціна паркету $p$ пов’язана з ціною деревини $d$ співвідношенням $p=5d+8$, то $d=$', ['$\\frac15p-8$','$5p-40$','$\\frac15(p-8)$','$5p+40$','$\\frac15(p+8)$'],'В','math.linear_equations','math.skill.linear_inverse',['Віднімаємо 8: $p-8=5d$.','Ділимо обидві частини на 5: $d=(p-8)/5$.'],'Підстановка дає $5((p-8)/5)+8=p$.','Забути відняти 8 до ділення.'),
(2019,6,'Укажіть формулу для обчислення об’єму $V$ конуса, площа основи якого дорівнює $S$, а висота — $h$.',['$V=Sh$','$V=\\frac{Sh}{2}$','$V=4Sh$','$V=\\frac{4Sh}{3}$','$V=\\frac{Sh}{3}$'],'Д','math.solids','math.skill.solid_units',['Об’єм конуса дорівнює третині об’єму призми з тією самою площею основи й висотою.','Тому $V=Sh/3$.'],'Розмірність $S\\cdot h$ є кубічною; множник $1/3$ відповідає формулі конуса.','Використати формулу циліндра $Sh$ без множника $1/3$.'),
(2019,7,'На рисунку графік функції на проміжку $[1;8]$ перетинає вісь $x$ скільки разів?',['жодного','один','два','три','чотири'],'Б','math.functions','math.skill.function_evaluation',['Нуль функції — це точка перетину графіка з віссю $x$.','На поданому графіку крива перетинає вісь $x$ один раз.'],'Після єдиного перетину графік залишається вище осі на решті проміжку.','Порахувати локальні екстремуми замість перетинів із віссю.'),
(2019,8,'Яке з наведених чисел є розв’язком нерівності $|x|>3$?',['3','1','0','-3','-8'],'Д','math.numbers','math.skill.number_representation',['Умова $|x|>3$ означає $x>3$ або $x<-3$.','Серед варіантів лише $-8$ задовольняє одну з цих нерівностей.'],'$|-8|=8>3$.','Вважати, що модуль від’ємного числа від’ємний.'),
(2019,9,'Яку властивість має функція $y=\\sqrt{x}$?',['набуває лише невід’ємних значень','спадає на всій області визначення','є парною','є періодичною','має дві точки екстремуму'],'А','math.functions','math.skill.function_evaluation',['Для всіх $x$ з області визначення $x\\ge0$.','Квадратний корінь невід’ємний, отже $\\sqrt{x}\\ge0$.'],'Значення функції, наприклад $\\sqrt{4}=2$, не бувають від’ємними.','Плутати область визначення функції з множиною її значень.'),
(2019,10,'Спростіть вираз $(1-\\sin^2\\alpha)\\tan^2\\alpha$.',['$\\sin 2\\alpha$','$\\cos 2\\alpha$','$\\frac{\\cos^4\\alpha}{\\sin^2\\alpha}$','$\\sin^2\\alpha$','$\\cot^2\\alpha$'],'Г','math.functions','math.skill.function_evaluation',['За тотожністю $1-\\sin^2\\alpha=\\cos^2\\alpha$.','Підставляємо $\\tan^2\\alpha=\\sin^2\\alpha/\\cos^2\\alpha$.','Добуток дорівнює $\\sin^2\\alpha$.'],'Скорочення $\\cos^2\\alpha$ дає потрібний вираз.','Застосувати формулу подвійного кута замість тотожностей.'),
(2019,11,'На діаграмі наведено кількість працівників фірми у вікових групах 20–29, 30–39, 40–49, 50–59 і 60–70 років. Скільки всього працівників?',['40','96','120','144','110'],'В','math.probability','math.skill.mean',['Зчитуємо стовпчики: 36, 40, 24, 16 і 4 працівники.','Додаємо: $36+40+24+16+4=120$.'],'Сума частот дорівнює загальній кількості працівників.','Зчитати висоту одного стовпчика як загальний підсумок.'),
(2019,12,'Скоротіть дріб $\\frac{a^2-b^2}{a^2-ab}$.',['$\\frac{a+b}{a}$','$\\frac{a-b}{a}$','$\\frac ba$','$b$','$\\frac{a+b}{b}$'],'А','math.numbers','math.skill.fraction_operations',['Розкладаємо: $a^2-b^2=(a-b)(a+b)$, $a^2-ab=a(a-b)$.','Скорочуємо спільний множник $a-b$ за допустимих значень змінних.','Отримуємо $(a+b)/a$.'],'Множення результату на початковий знаменник повертає чисельник.','Скоротити лише один доданок у сумі.'),
(2020,4,'Яке з наведених чисел є коренем рівняння $\\frac{5x+8}{3}=1$?',['1','0','3','-2','-1'],'Д','math.linear_equations','math.skill.linear_transposition',['Множимо обидві частини на 3: $5x+8=3$.','Тоді $5x=-5$, отже $x=-1$.'],'Підстановка $x=-1$ дає $(-5+8)/3=1$.','Помилково залишити 8 після перенесення без зміни знака.'),
(2020,5,'Сума довжин усіх ребер куба дорівнює 72 см. Визначте довжину одного ребра.',['6 см','8 см','9 см','12 см','18 см'],'А','math.solids','math.skill.cube_volume',['У куба 12 рівних ребер.','Довжина одного ребра: $72/12=6$ см.'],'$12\\cdot6=72$ см.','Поділити суму на кількість граней (6), а не ребер (12).'),
(2020,6,'На графіку показано функцію на проміжку $[-2;4]$. Укажіть її нуль.',['$x=-2$','$x=0$','$x=1$','$x=2$','$x=4$'],'В','math.functions','math.skill.function_evaluation',['Нуль функції — абсциса точки перетину графіка з віссю $x$.','На рисунку перетин відбувається при $x=1$.'],'У цій точці ордината графіка дорівнює нулю.','Вибрати точку кінця проміжку замість перетину.'),
(2020,7,'Розв’яжіть рівняння $x^2-4x+3=0$.',['$-4;3$','$1;3$','$-3;-1$','$-2;3$','$-1;4$'],'Б','math.quadratic_equations','math.skill.vieta_product',['Розкладаємо: $x^2-4x+3=(x-1)(x-3)$.','Звідси $x=1$ або $x=3$.'],'Підстановка кожного кореня обертає ліву частину на нуль.','Змінити знак коренів при читанні множників.'),
(2020,8,'На вершину гори ведуть 5 доріг. Скільки маршрутів «підйом однією дорогою, спуск іншою» можна обрати?',['5','9','10','20','25'],'Г','math.probability','math.skill.independent_events',['Для підйому є 5 варіантів.','Для кожного підйому є 4 інші дороги для спуску.','За правилом добутку: $5\\cdot4=20$.'],'Порядок має значення: підйом і спуск — різні етапи.','Обчислити кількість пар без урахування напрямку.'),
(2020,9,'Які твердження правильні? I. Діагоналі будь-якого ромба ділять його кути навпіл. II. Діагоналі будь-якого чотирикутника діляться точкою перетину навпіл. III. Діагоналі будь-якого квадрата перпендикулярні.',['лише I','I, II та III','лише III','лише I та II','лише I та III'],'Д','math.geometry','math.skill.geometry_model',['I — істинне для ромба; II — загалом хибне для довільного чотирикутника; III — істинне для квадрата.','Отже, правильні I та III.'],'Властивість II виконується для паралелограма, але не для будь-якого чотирикутника.','Перенести властивість паралелограма на всі чотирикутники.'),
(2021,3,'Пластикові кульки радіуса 6 см зберігають у висувній шухлядці. Якою може бути її висота?',['3 см','6 см','10 см','13 см'],'Г','math.solids','math.skill.solid_units',['Діаметр кульки дорівнює $2\\cdot6=12$ см.','Шухлядка має вмістити кульки, тому її висота не може бути меншою за діаметр.','Із варіантів підходить 13 см.'],'$13\\ge12$ см; інші варіанти менші за діаметр кульки.','Порівнювати висоту з радіусом замість діаметра.'),
(2021,4,'Укажіть корінь рівняння $1-5x=0$.',['5','$-\\frac15$','$\\frac15$','4'],'В','math.linear_equations','math.skill.linear_transposition',['Переносимо: $5x=1$.','Ділимо на 5: $x=1/5$.'],'$1-5\\cdot(1/5)=0$.','Втратити знак або обернути дріб.'),
(2021,5,'Сума трьох кутів паралелограма дорівнює $280^\\circ$. Визначте градусну міру більшого кута.',['$100^\\circ$','$80^\\circ$','$140^\\circ$','$40^\\circ$','$120^\\circ$'],'А','math.geometry','math.skill.triangle_angles',['Сума чотирьох кутів паралелограма дорівнює $360^\\circ$.','Четвертий кут дорівнює $360^\\circ-280^\\circ=80^\\circ$.','Суміжний із ним кут дорівнює $100^\\circ$, це більший кут.'],'Кути $80^\\circ$ і $100^\\circ$ доповнюють один одного до $180^\\circ$.','Вважати, що всі кути паралелограма рівні.'),
(2021,6,'Спростіть вираз $\\frac{3m-2n}{8}-\\frac{3m}{8}$.',['$-\\frac n4$','$-\\frac n8$','$-\\frac n6$','$-\\frac m4$','$\\frac{3m-n}{4}$'],'А','math.numbers','math.skill.fraction_operations',['Зводимо до спільного знаменника: $(3m-2n-3m)/8$.','Скорочуємо: $-2n/8=-n/4$.'],'Розкриття дужок і скорочення дають $-n/4$.','Не розподілити знак віднімання на весь чисельник.'),
(2021,9,'Які твердження правильні? I. Навколо будь-якого ромба можна описати коло. II. Діагоналі будь-якого ромба взаємно перпендикулярні. III. У будь-якому ромбі всі сторони рівні.',['лише I та II','лише I та III','лише II','лише II та III','I, II та III'],'Г','math.geometry','math.skill.geometry_model',['I — хибне для ромба, який не є квадратом.','II і III — властивості будь-якого ромба.'],'У ромбі діагоналі перпендикулярні, а всі сторони рівні.','Вважати, що будь-який ромб є вписаним чотирикутником.'),
(2021,10,'Укажіть проміжок, якому належить корінь рівняння $\\sqrt{x+12}=3$.',['$[-12;-6)$','$[-6;0)$','$[0;6)$','$[6;12)$','$[12;+\\infty)$'],'Б','math.linear_equations','math.skill.linear_inverse',['Підносимо обидві частини до квадрата: $x+12=9$.','Отже, $x=-3$, і він належить проміжку $[-6;0)$.'],'Підстановка дає $\\sqrt9=3$.','Забути перевірити знак кореня або проміжок.'),
(2021,11,'Яка функція є первісною для $f(x)=x^{-4}$?',['$-\\frac{1}{5x^5}$','$-\\frac3{x^5}$','$-\\frac4{x^5}$','$-\\frac5{x^5}$','$-\\frac{1}{3x^3}$'],'Д','math.functions','math.skill.function_evaluation',['Інтегруємо степінь: $\\int x^{-4}dx=x^{-3}/(-3)+C$.','Отже, одна первісна — $-1/(3x^3)$.'],'Похідна $-1/(3x^3)$ дорівнює $x^{-4}$.','Застосувати правило степеня без збільшення показника на 1.'),
]

def distractor_notes(year: int, number: int, choices: list[str], answer: int, mistake: str, steps: list[str], check: str) -> dict[str, str]:
    # Different checking prompts for distractors; teacher review remains required.
    phrases = [
        lambda c: f"Перш ніж обрати {c}, звір одиниці та зміст величини з умовою; схожий запис ще не гарантує правильного результату.",
        lambda c: f"Для варіанта {c} виконай зворотну перевірку: підстав його в початкову залежність і подивися, чи відновлюються задані дані.",
        lambda c: f"Запис {c} може виникнути через таку пастку: {mistake} Перевір перетворення рядок за рядком.",
        lambda c: f"Не зупиняйся на проміжному числі {c}; визнач, яку саме величину питають, і перевір її за означенням.",
        lambda c: f"Відповідь {c} перевір незалежно: оціни знак, область допустимих значень або підстановку відповідно до типу задачі.",
    ]
    return {str(i): phrases[i](choice) for i, choice in enumerate(choices) if i != answer}

def page_for(year: int, number: int) -> int:
    if year == 2019:
        return 3 if number <= 6 else (4 if number <= 9 else 5)
    if year == 2020:
        return 3 if number <= 6 else 4
    return 4 if number <= 5 else 5 if number <= 8 else 6

GRAPHICS = {
    (2019, 7): ("Графік на проміжку [1; 8] перетинає вісь x один раз", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 250" role="img" aria-label="Графік на проміжку від 1 до 8 один раз перетинає вісь x"><rect width="420" height="250" fill="white"/><g stroke="#ddd"><path d="M60 30V210M100 30V210M140 30V210M180 30V210M220 30V210M260 30V210M300 30V210M340 30V210M380 30V210M60 50H390M60 90H390M60 130H390M60 170H390M60 210H390"/></g><path d="M60 25V220M50 130H395" stroke="#222" stroke-width="2"/><path d="M100 208 C115 180 120 155 130 132 C145 100 160 70 177 88 C195 106 210 110 224 78 C239 40 250 44 265 100 C280 155 300 120 320 110 C345 98 365 73 380 60" fill="none" stroke="#222" stroke-width="3"/><g font-size="14" fill="#222"><text x="94" y="151">1</text><text x="372" y="151">8</text><text x="397" y="135">x</text><text x="48" y="20">y</text></g></svg>'),
    (2019, 11): ("Стовпчикова діаграма частот за віковими групами: 36, 40, 24, 16 і 4", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 440 260" role="img" aria-label="Діаграма: вікові групи 20–29, 30–39, 40–49, 50–59, 60–70 років; частоти 36, 40, 24, 16, 4"><rect width="440" height="260" fill="white"/><g stroke="#ddd"><path d="M55 30H420M55 65H420M55 100H420M55 135H420M55 170H420M55 205H420"/></g><path d="M55 25V210H420" stroke="#222" stroke-width="2"/><g fill="#777" stroke="#333"><rect x="78" y="84" width="42" height="126"/><rect x="145" y="70" width="42" height="140"/><rect x="212" y="126" width="42" height="84"/><rect x="279" y="154" width="42" height="56"/><rect x="346" y="196" width="42" height="14"/></g><g font-size="13" fill="#222"><text x="82" y="78">36</text><text x="149" y="64">40</text><text x="216" y="120">24</text><text x="283" y="148">16</text><text x="354" y="190">4</text><text x="68" y="230">20–29</text><text x="135" y="230">30–39</text><text x="202" y="230">40–49</text><text x="269" y="230">50–59</text><text x="336" y="230">60–70</text></g></svg>'),
    (2020, 6): ("Графік перетинає вісь x при x = 1", '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 250" role="img" aria-label="Графік функції на відрізку від мінус двох до чотирьох має нуль x дорівнює 1"><rect width="420" height="250" fill="white"/><g stroke="#ddd"><path d="M60 30V215M100 30V215M140 30V215M180 30V215M220 30V215M260 30V215M300 30V215M340 30V215M380 30V215M60 50H390M60 90H390M60 130H390M60 170H390M60 210H390"/></g><path d="M60 25V220M50 130H395" stroke="#222" stroke-width="2"/><path d="M100 50 C125 62 144 85 160 112 C174 137 185 168 205 190 C225 210 251 205 273 188 C300 166 320 150 340 165" fill="none" stroke="#222" stroke-width="3"/><g font-size="14" fill="#222"><text x="90" y="151">−2</text><text x="173" y="151">1</text><text x="335" y="151">4</text><text x="397" y="135">x</text><text x="48" y="20">y</text></g></svg>')
}

def build(year: int):
    sid,title,pdf,key,_ = SOURCES[year]
    src={"id":sid,"title":title,"org":"Український центр оцінювання якості освіти","exam":"ЗНО","year":year,"session":"основна сесія","variant":"зошит 1" if year<2021 else "основна сесія","url":pdf,"answer_key_url":key,"rights":"© УЦОЯО. Цитовано з атрибуцією для некомерційного навчального прототипу; дозвіл на подальше розповсюдження має окремо перевірити керівник. Пояснення авторські.","status":"draft","reviewed_at":None}
    qs=[]
    for y,n,prompt,choices,letter,topic,skill,steps,check,mistake in ITEMS:
        if y!=year: continue
        ans=LETTERS.index(letter)
        qs.append({"id":f"official-zno{year}-math-{n:02d}","original_number":n,"format_year":year,"points":1,"verified":"key_only" if (year, n) in {(2019,7),(2020,6)} else "computed","transcription":{"pdf_page":page_for(year,n),"checked_by":"codex","method":"page_image"},"topic":topic,"skills":[skill],"skills_source":"codex_estimate","difficulty":{"level":"базовий","source":"codex_estimate"},"type":"single_choice",**({"illustration_alt":GRAPHICS[(year,n)][0],"illustration_svg":GRAPHICS[(year,n)][1]} if (year,n) in GRAPHICS else {}),"prompt":prompt,"choices":choices,"answer":ans,"hint":"Спершу визнач правило, а тоді перевір його на кожному потрібному кроці.","explanation":steps[-1],"detailed_explanation":{"given":prompt,"idea":"Застосувати властивість або правило, вказане в умові.","steps":steps,"answer":f"{letter}) {choices[ans]}","check":check,"common_mistake":mistake,"distractor_notes":distractor_notes(year,n,choices,ans,mistake,steps,check)},"error":"Помилка під час застосування математичного правила.","error_type":"math.number_reasoning","purposes":["practice"],"source":sid,"status":"draft","reviewed_at":None})
    return {"format":"vektor-official-math","version":1,"source":src,"omitted":[{"range":"інші завдання основної сесії","reason":"не імпортовані в цьому проході: перед включенням потрібні точна транскрипція рисунків/таблиць, перевірка ключа та предметна рецензія"}],"questions":qs}

for year in SOURCES:
    filename=f"zno-{year}-math-main.json"
    (OUT/filename).write_text(json.dumps(build(year),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
index={"format":"vektor-official-math-index","version":1,"banks":[{"file":"nmt-2026-demo.json","source":"ucocyao-nmt-2026-math-demo","year":2026}]+[{"file":f"zno-{y}-math-main.json","source":SOURCES[y][0],"year":y} for y in SOURCES]}
(OUT/'index.json').write_text(json.dumps(index,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print({year:len(build(year)['questions']) for year in SOURCES})
