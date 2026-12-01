#!/usr/bin/env python3
"""Write «Додаток Б» of the MAN paper from docs/research/root-frontier (task 69): no number is typed by hand.

    py scripts/build_root_frontier_appendix.py          # replaces the block between the markers in docs/man/DODATKY.md
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RF = ROOT / "docs" / "research" / "root-frontier"
DODATKY = ROOT / "docs" / "man" / "DODATKY.md"
START, END = "<!-- root-frontier:start -->", "<!-- root-frontier:end -->"
NAMES = {"fixed": "`fixed`", "bkt": "`bkt`", "bkt_skill_graph": "`bkt_skill_graph`", "root_frontier": "`root_frontier`"}
CONDITIONS = {
    "baseline": "базовий (60 % порад)",
    "follow_0.3": "учень виконує 30 % порад",
    "follow_0.9": "учень виконує 90 % порад",
    "graph_errors_30%": "30 % помилок у графі",
    "parameters_+0.10": "параметри моделі +0,10",
    "p_init_+0.20": "p_init +0,20",
    "without_misconceptions": "без міток типових помилок",
}


def num(value: float, digits: int = 3) -> str:
    text = f"{value:.{digits}f}".replace(".", ",")
    return text.replace("-", "−")


def short(value: float) -> str:
    """0 → «0», 0.25 → «0,25» (parameters, not measurements)."""
    return f"{value:g}".replace(".", ",")


def signed(value: float, digits: int = 3) -> str:
    return ("+" if value >= 0 else "") + num(value, digits)


def ci(pair, digits: int = 3) -> str:
    return f"[{num(pair[0], digits)}; {num(pair[1], digits)}]"


def build() -> str:
    results = json.loads((RF / "results.json").read_text(encoding="utf-8"))
    frozen = json.loads((RF / "frozen.json").read_text(encoding="utf-8"))
    dev_lines = [line for line in (RF / "dev_tuning.txt").read_text(encoding="utf-8").splitlines() if "|" in line][1:]
    out = [START, "# Додаток Б. Заздалегідь зареєстрована перевірка стратегії «корінь-фронтир»", ""]
    out.append("Протокол (`docs/research/root-frontier/PREREGISTRATION.md`) записано до тестового прогону. "
               "Параметри обирали лише на seed 101–110 за правилом: найбільше засвоєння після 30 завдань за умови, що Root Precision@3 не нижча, ніж у `bkt_skill_graph`. "
               f"Обрано *w* = {short(frozen['weight'])}, *e* = {short(frozen['exponent'])}. "
               "Тест виконано на seed 201–220 (по 200 синтетичних учнів); різниці — парні за seed, 95 % бутстреп-CI. "
               "Перший тестовий прогін відкинуто, бо під час нього файл банку завдань перезаписувала паралельна робота над генератором, "
               "і версію даних встановити неможливо; підбір і тест повторено на знімку опублікованого коміту (доповнення в протоколі), "
               "числа першого прогону відрізнялися лише в третьому знаку.")
    out += ["", "*Таблиця Б.1*", "", "**Підбір параметрів на seed 101–110 (середнє за 2000 учнів)**", "",
            "| Стратегія | Root Precision@3 | Засвоєння після 15 | Засвоєння після 30 | Завдань до першого засвоєння |",
            "|---|---:|---:|---:|---:|"]
    for line in dev_lines:
        cells = [c.strip() for c in line.split("|")]
        label = cells[0]
        match = re.match(r"rf w=([\d.]+)\s+e=([\d.]+)", label)
        label = f"`root_frontier`, *w* = {short(float(match.group(1)))}, *e* = {short(float(match.group(2)))}" if match else NAMES.get(label, label)
        values = [float(c) for c in cells[1:5]]
        out.append(f"| {label} | " + " | ".join(num(v, 1 if i == 3 else 3) for i, v in enumerate(values)) + " |")
    out += ["", "![Рис. Б.1. Частка засвоєних кореневих прогалин на нових seed 201–220 (базовий сценарій, 4000 синтетичних учнів)](figures/fig_3_2.svg)"]
    out += ["", "*Таблиця Б.2*", "",
            "**Засвоєння кореневих прогалин після 30 завдань на seed 201–220 (4000 учнів) за різних умов; різниця `root_frontier` − `bkt_skill_graph` [95 % CI]**", "",
            "| Умова | `fixed` | `bkt` | `bkt_skill_graph` | `root_frontier` | Різниця [95 % CI] |",
            "|---|---:|---:|---:|---:|---:|"]
    for key, title in CONDITIONS.items():
        cond = results["conditions"][key]
        s = cond["summary"]
        diff = cond["paired_differences_root_frontier_minus"]["bkt_skill_graph"]["mastery_30"]
        out.append(f"| {title} | " + " | ".join(num(s[v]["mastery_30"]["mean"]) for v in ("fixed", "bkt", "bkt_skill_graph", "root_frontier"))
                   + f" | {signed(diff['mean'])} {ci(diff['ci95'])} |")
    hashes = results.get("inputs_sha256", {})
    out += ["", "Чотири гіпотези базового сценарію (див. табл. 3.2) підтверджено: 95 % CI кожної парної різниці не перетинає нуль. "
            "Результат отримано на синтетичних учнях, згенерованих за тим самим визначенням кореневої прогалини, на яке спирається формула (3.1), тож це найсприятливіший для стратегії випадок."]
    control_path = RF / "control.json"
    if control_path.is_file():
        control = json.loads(control_path.read_text(encoding="utf-8"))["conditions"]
        base, bad = control["baseline"], control["graph_errors_30%"]
        d = base["paired_differences_root_frontier_minus"]["bkt_roots_only"]["mastery_30"]
        out += ["", "Контроль, доданий після рецензування й заздалегідь не зареєстрований (`scripts/research_root_control.py`, ті самі seed 201–220): "
                "стратегія «найслабша за BKT серед кореневих навичок графа» засвоїла після 30 завдань "
                f"{num(base['summary']['bkt_roots_only']['mastery_30']['mean'])} кореневих прогалин проти {num(base['summary']['root_frontier']['mastery_30']['mean'])} у «корінь-фронтир» "
                f"(різниця «корінь-фронтир» − контроль {signed(d["mean"], 4)} {ci(d["ci95"], 4)}); за 30 % змінених ребер — "
                f"{num(bad['summary']['bkt_roots_only']['mastery_30']['mean'])} проти {num(bad['summary']['root_frontier']['mastery_30']['mean'])}. "
                "Отже, в імітації перевага формули (3.1) пояснюється спрямуванням на кореневі навички, де генератор розміщує прогалини."]
    nonroot_path = RF / "nonroot.json"
    if nonroot_path.is_file():
        nr = json.loads(nonroot_path.read_text(encoding="utf-8"))
        names = {"fixed": "`fixed`", "bkt": "`bkt`", "bkt_skill_graph": "`bkt_skill_graph`",
                 "bkt_roots_only": "`bkt_roots_only` (контроль)", "root_frontier": "`root_frontier`"}
        d = nr["paired_differences_root_frontier_minus"]
        out += ["", "Сценарій «прогалини будь-де» (протокол `NONROOT_PREREG.md`, записаний до запуску): 1–3 прогалини обираються серед усіх 47 навичок, "
                f"нові seed {nr['seeds'][0]}–{nr['seeds'][1]} (по {nr['learners_per_seed']} учнів), ті самі заморожені *w* і *e*. "
                f"Гіпотеза N1 («корінь-фронтир» > контролю) підтвердилася: {signed(d['bkt_roots_only']['mastery_30']['mean'], 4)} {ci(d['bkt_roots_only']['mastery_30']['ci95'], 4)}; "
                f"N2 (> `bkt_skill_graph`) — ні: {signed(d['bkt_skill_graph']['mastery_30']['mean'], 4)} {ci(d['bkt_skill_graph']['mastery_30']['ci95'], 4)}. "
                "Порівняння `bkt_skill_graph` − `bkt` заздалегідь не реєструвалося: "
                f"{signed(nr['post_hoc_not_preregistered']['bkt_skill_graph_minus_bkt']['mastery_30']['mean'], 4)} "
                f"{ci(nr['post_hoc_not_preregistered']['bkt_skill_graph_minus_bkt']['mastery_30']['ci95'], 4)}.",
                "", "*Таблиця Б.3*", "",
                f"**Сценарій «прогалини будь-де»: середнє за {len(nr['seeds']) and (nr['seeds'][1] - nr['seeds'][0] + 1) * nr['learners_per_seed']} синтетичних учнів**", "",
                "| Стратегія | Precision@3 за прогалинами | Засвоєння прогалин після 15 | Засвоєння прогалин після 30 | Завдань до першого засвоєння |",
                "|---|---:|---:|---:|---:|"]
        for key, label in names.items():
            s = nr["summary"][key]
            out.append(f"| {label} | {num(s['root_precision_at_3_mean']['mean'])} | {num(s['mastery_15']['mean'])} | "
                       f"{num(s['mastery_30']['mean'])} | {num(s['tasks_to_first_root_mastery']['mean'], 1)} |")
    if hashes:
        out.append("")
        out.append("Версія вхідних даних (SHA-256, перші 12 символів): `seed_content.json` " + hashes["data/seed_content.json"][:12]
                   + ", `math_items.json` " + hashes["data/generated/math_items.json"][:12] + ".")
    out.append(END)
    return "\n".join(out)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    block = build()
    text = DODATKY.read_text(encoding="utf-8")
    if START in text:
        text = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, text, flags=re.S)
    else:
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    DODATKY.write_text(text, encoding="utf-8", newline="")
    print(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
