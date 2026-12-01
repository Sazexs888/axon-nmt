#!/usr/bin/env python3
"""Build reproducible research tables, figures, and a JSON number registry."""
from __future__ import annotations

import json
import time
import struct
import zlib
import atexit
import sys
import re
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.qa_browser import WebDriver
from scripts.simulate import true_states, probability_correct
from scripts.research_stats import spearman, bootstrap_spearman_ci, pvalue_level

OUT = ROOT / "docs/research"
FIG = OUT / "figures"
SIM = OUT / "protocol-v3-own-rank"


def text(x, y, value, size=22, weight=400, fill="#182235", anchor="start"):
    value = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'<text x="{x}" y="{y}" font-family="DejaVu Sans,Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}" stroke="none">{value}</text>'


def page(title, body, width=1400, height=900, subtitle="Синтетичні дані або авторська схема; не результат пілоту"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            f'<rect width="100%" height="100%" fill="#ffffff"/>{text(48,58,title,30,700)}'
            f'{text(48,94,subtitle,16,400,"#48566a")}<g stroke="#38465a" stroke-width="2" fill="none">{body}</g></svg>')


def box(x, y, w, h, label, sub="", color="#e9eef8"):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{color}" stroke="#38465a" stroke-width="2"/>'
            f'{text(x+w/2,y+35,label,19,700,"#182235","middle")}'
            + (text(x+w/2,y+62,sub,14,400,"#38465a","middle") if sub else ""))


def arrow(x1, y1, x2, y2, label=""):
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" marker-end="url(#arrow)"/>'
            + (text((x1+x2)/2,(y1+y2)/2-8,label,14,400,"#38465a","middle") if label else ""))


def svg_document(content):
    return content.replace('<svg ', '<svg ').replace('</svg>', '<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto"><path d="M0,0 L0,6 L9,3 z" fill="#38465a"/></marker></defs></svg>')


def save_png_with_dpi(svg_path: Path, png_path: Path, driver: WebDriver) -> None:
    svg = svg_path.read_text(encoding="utf-8")
    match = re.search(r'<svg[^>]*width="(\d+)"[^>]*height="(\d+)"', svg)
    if match:
        driver.set_window(int(match.group(1)) + 20, int(match.group(2)) + 86)
    driver.get(svg_path.resolve().as_uri())
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if driver.js("return document.readyState") == "complete": break
        time.sleep(.05)
    driver.screenshot(png_path)
    data = png_path.read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError(f"Firefox did not produce a PNG for {svg_path}")
    # Store the requested print resolution in the PNG pHYs chunk (300 dpi).
    ppm = round(300 / 0.0254)
    chunk = struct.pack(">I", 9) + b"pHYs" + struct.pack(">IIB", ppm, ppm, 1)
    chunk += struct.pack(">I", zlib.crc32(chunk[4:]) & 0xffffffff)
    offset = 8
    length = struct.unpack(">I", data[offset:offset+4])[0]
    insert_at = offset + 12 + length
    png_path.write_bytes(data[:insert_at] + chunk + data[insert_at:])


def estimate_item_probabilities(bank: dict, sim: dict, sample_size: int = 5000) -> dict[str, float]:
    """Expected true P(correct) in the configured synthetic population, by Q row."""
    config = sim["config"]
    skills = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))["math_skills"]
    rng = random.Random(config["prior_mastery_seed"] + 29)
    params = config["true_parameters"]
    result = {}
    for question in bank["questions"]:
        total = 0.0
        for _ in range(sample_size):
            root_count = rng.randint(config["root_gaps_min"], config["root_gaps_max"])
            truth, _ = true_states(skills, rng, config["q_leak"], root_count,
                                   config["prior_mastery"], config["prior_mastery_child"])
            total += probability_correct(question["skills"], truth, params)
        result[question["id"]] = total / sample_size
    return result


def save_figure(name: str, content: str, driver: WebDriver) -> None:
    svg_path = FIG / f"{name}.svg"
    png_path = FIG / f"{name}.png"
    svg_path.write_text(content, encoding="utf-8")
    save_png_with_dpi(svg_path, png_path, driver)


def graph_svg(skills):
    skills_by_id = {row["id"]: row for row in skills}
    depths = {}
    remaining = {row["id"]: set(row.get("requires", [])) for row in skills}
    while remaining:
        ready = [sid for sid, parents in remaining.items() if not (parents & remaining.keys())]
        if not ready:
            raise ValueError("Skill graph contains a cycle")
        for sid in ready:
            depths[sid] = max([depths.get(parent, -1) + 1 for parent in skills_by_id[sid].get("requires", [])] or [0])
            remaining.pop(sid)
    columns = {}
    for row in skills:
        columns.setdefault(depths[row["id"]], []).append(row)
    max_depth = max(columns, default=0)
    positions = {}
    for depth, rows in columns.items():
        for index, row in enumerate(rows):
            positions[row["id"]] = (70 + depth * (1240/max(1,max_depth)), 145 + index * (690/max(1,len(rows))))
    edges = []
    for row in skills:
        x2,y2=positions[row["id"]]
        for parent in row.get("requires", []):
            x1,y1=positions[parent]
            edges.append(f'<line x1="{x1+115}" y1="{y1+11}" x2="{x2-8}" y2="{y2+11}" marker-end="url(#arrow)"/>')
    nodes=[]
    for row in skills:
        x,y=positions[row["id"]]
        title=row.get("title_uk",row["id"])
        if len(title)>24: title=title[:22]+"…"
        nodes.append(f'<rect x="{x}" y="{y-15}" width="118" height="38" rx="8" fill="#edf2f8" stroke="#38465a"/><text x="{x+59}" y="{y+9}" text-anchor="middle" font-family="DejaVu Sans,Arial" font-size="12" fill="#182235">{title}</text>')
    body=''.join(edges+nodes)
    return svg_document(page("Граф математичних навичок і передумов",body,1400,900,f"{len(skills)} навичок; зв’язки — авторські гіпотези у draft, потрібна перевірка вчителем"))


def main() -> int:
    data = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
    sim = json.loads((SIM / "results.json").read_text(encoding="utf-8"))
    FIG.mkdir(parents=True, exist_ok=True)
    driver=WebDriver(timeout=20)
    driver.start(width=1600)
    driver.set_window(1600,1550)
    atexit.register(driver.stop)
    source_figures = SIM / "figures"
    names=[]
    for name in ("answers_to_root_detection", "precision_by_graph_error", "mastery_by_practice_count", "classification_accuracy"):
        source=source_figures / f"{name}.svg"
        if not source.exists(): raise FileNotFoundError(source)
        (FIG / f"{name}.svg").write_bytes(source.read_bytes())
        save_png_with_dpi(FIG / f"{name}.svg", FIG / f"{name}.png", driver)
        names.append(name)

    body=''.join([box(55,180,250,90,"Контент і граф","теми · навички · завдання"),box(390,180,250,90,"Стан знань","BKT по навичках"),box(725,180,250,90,"Рекомендації","тема · наступний крок"),box(1060,180,250,90,"Учень","відповідь · зворотний зв’язок"),box(390,410,250,90,"Локальний журнал","псевдонім · спроби"),box(725,410,250,90,"Оцінювання","лише синтетика / пілот"),arrow(305,225,390,225),arrow(640,225,725,225),arrow(975,225,1060,225),arrow(1180,270,520,410,"спроба"),arrow(640,455,725,455),arrow(850,410,850,270,"агреговані метрики")])
    save_figure("architecture",svg_document(page("Архітектура навчальної системи",body)),driver); names.append("architecture")

    skills=data["math_skills"]; skills_by_id={row["id"]:row for row in skills}
    save_figure("math_skill_graph",graph_svg(skills),driver); names.append("math_skill_graph")
    bkt_body=''.join([box(50,230,220,105,"Стан до відповіді","P(Kₜ)"),box(340,180,260,150,"Прогноз відповіді","P(C)=P(K)(1−S)+(1−P(K))G"),box(680,230,200,105,"Спостереження","C / ¬C"),box(970,180,330,150,"Байєсівське оновлення","P(Kₜ | C)"),box(970,440,330,105,"Перехід навчання","P(Kₜ₊₁)=P(Kₜ|C)+(1−P)T"),arrow(270,280,340,255),arrow(600,255,680,280),arrow(880,280,970,255),arrow(1135,330,1135,440),arrow(970,490,170,490,"оновлений стан для наступного завдання"),arrow(170,490,170,335)])
    save_figure("bkt_update_scheme",svg_document(page("Схема байєсівського трасування знань",bkt_body)),driver); names.append("bkt_update_scheme")

    params=data["models"]["bkt"]; p=float(params["p_init"]); trajectory=[p]
    for correct in [True,False,True,True,False,True,True,True,False,True]:
        if correct:
            p=p*(1-params["slip"])/(p*(1-params["slip"])+(1-p)*params["guess"])
        else:
            p=p*params["slip"]/(p*params["slip"]+(1-p)*(1-params["guess"]))
        p=p+(1-p)*params["learn"]; trajectory.append(p)
    points=[]
    for i,value in enumerate(trajectory):
        x=95+i*118; y=700-value*520
        points.append((x,y))
    path=' '.join(("M" if i==0 else "L")+f"{x:.1f},{y:.1f}" for i,(x,y) in enumerate(points))
    body=f'<path d="{path}" stroke="#3949ab" stroke-width="4" fill="none"/>'+''.join(f'<circle cx="{x}" cy="{y}" r="7" fill="#ffffff" stroke="#3949ab" stroke-width="3"/>{text(x,y-16,f"{value:.2f}",13,400,"#182235","middle")}' for (x,y),value in zip(points,trajectory))+text(90,760,"Послідовність відповідей: + − + + − + + + − +",17)+text(90,800,"Ілюстративний розрахунок за параметрами моделі; не дані людини.",16)
    save_figure("synthetic_bkt_trajectory",svg_document(page("Приклад синтетичної траєкторії оцінки навички",body)),driver); names.append("synthetic_bkt_trajectory")

    learning=[row for row in sim["learning_results"] if row["condition"]=="baseline"]
    rows=sorted(learning,key=lambda row:row["variant"])
    bars=[]
    bars.append(text(300,125,"Середній root Precision@3 за всіма 30 кроками — вище краще",17,600))
    for i,row in enumerate(rows):
        y=180+i*48; val=row.get("root_precision_at_3_mean",0); width=val*680
        bars.append(f'<rect x="310" y="{y-18}" width="{width:.1f}" height="27" fill="#5168b5" stroke="#243247"/>')
        bars.append(text(290,y,row["variant"],15,500,"#182235","end"))
        bars.append(text(325+width,y,f"{val:.3f}",14,400,"#182235"))
    bars.append(text(300,600,"Фактично освоєна частка початкових кореневих прогалин після 30 вправ",17,600))
    for i,row in enumerate(rows):
        y=655+i*48; val=row["mastery_by_tasks"]["30"]["mean"]; width=val*680
        bars.append(f'<rect x="310" y="{y-18}" width="{width:.1f}" height="27" fill="#2f855a" stroke="#243247"/>')
        bars.append(text(290,y,row["variant"],15,500,"#182235","end"))
        bars.append(text(325+width,y,f"{val:.3f}",14,400,"#182235"))
    bars.append(text(300,1065,"Brier для прогнозу відповіді (лише імовірнісні моделі; нижче краще)",17,600))
    for i,row in enumerate(rows):
        if row.get("brier") is None: continue
        y=1120+i*48; val=row["brier"]; width=val*680
        bars.append(f'<rect x="310" y="{y-18}" width="{width:.1f}" height="27" fill="#c7a24b" stroke="#243247"/>')
        bars.append(text(290,y,row["variant"],15,500,"#182235","end"))
        bars.append(text(325+width,y,f"{val:.3f}",14,400,"#182235"))
    body=''.join(bars)
    save_figure("learning_variant_root_hit",svg_document(page("Цикл навчання: ранжування, реальне освоєння та прогноз",body,1400,1400)),driver); names.append("learning_variant_root_hit")

    bank=json.loads((ROOT/"data/official/math/nmt-2025-lrc-math-1.json").read_text(encoding="utf-8"))
    psych=[q for q in bank["questions"] if q.get("psychometrics",{}).get("p_correct_percent") is not None]
    predicted=estimate_item_probabilities(bank,sim)
    official=[float(q["psychometrics"]["p_correct_percent"])/100 for q in psych]
    modeled=[predicted[q["id"]] for q in psych]
    rho=spearman(official,modeled)
    rho_ci=bootstrap_spearman_ci(official,modeled)
    chart=[]
    x0,y0,size=150,720,520
    for pct in (0,20,40,60,80,100):
        x=x0+size*pct/100; y=y0-size*pct/100
        chart.append(f'<line x1="{x}" y1="{y0-size}" x2="{x}" y2="{y0}" stroke="#e2e8f0" stroke-width="1"/>')
        chart.append(f'<line x1="{x0}" y1="{y}" x2="{x0+size}" y2="{y}" stroke="#e2e8f0" stroke-width="1"/>')
        chart.append(text(x,y0+25,str(pct),13,400,"#48566a","middle"))
        chart.append(text(x0-16,y+5,str(pct),13,400,"#48566a","end"))
    chart.append(f'<line x1="{x0}" y1="{y0}" x2="{x0+size}" y2="{y0-size}" stroke="#64748b" stroke-width="2" stroke-dasharray="9 7"/>')
    for q,xval,yval in zip(psych,official,modeled):
        x=x0+size*xval; y=y0-size*yval
        chart.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#ffffff" stroke="#1f2937" stroke-width="3"/><text x="{x+8:.1f}" y="{y-7:.1f}" font-family="DejaVu Sans,Arial" font-size="13" fill="#182235" stroke="none">{q["original_number"]}</text>')
    chart.append(f'<rect x="790" y="190" width="500" height="160" rx="12" fill="#f1f5f9" stroke="#64748b"/><text x="815" y="235" font-family="DejaVu Sans,Arial" font-size="22" font-weight="700" fill="#182235" stroke="none">Spearman ρ = {rho:.3f}</text><text x="815" y="275" font-family="DejaVu Sans,Arial" font-size="18" fill="#182235" stroke="none">bootstrap 95% CI [{rho_ci[0]:.3f}; {rho_ci[1]:.3f}]</text><text x="815" y="315" font-family="DejaVu Sans,Arial" font-size="16" fill="#48566a" stroke="none">n = {len(psych)} · мала вибірка</text>')
    chart.append(text(x0+size/2,y0+72,"Офіційна частка правильних відповідей, P-value (%)",16,500,"#182235","middle"))
    chart.append(text(42,y0-size/2,"Модельна P(correct) (%)",16,500,"#182235","middle"))
    pdf_pages=sorted({q["transcription"]["pdf_page"] for q in psych})
    subtitle=f"НМТ-2025 ЛРЦОЯО, добірка 1: n={len(psych)}; офіційний PDF, стор. {pdf_pages[0]}–{pdf_pages[-1]}; синтетичний прогноз, не IRT."
    chart.append(text(700,865,"P-value — частка правильних відповідей у джерельній вибірці; прогноз — синтетична модель станів і навичок.",14,400,"#38465a","middle"))
    save_figure("official_pvalue_vs_model_prediction",svg_document(page("Офіційна частка правильних відповідей і прогноз моделі",''.join(chart),1400,900,subtitle)),driver); names.append("official_pvalue_vs_model_prediction")
    for extension in ("svg", "png"):
        obsolete = FIG / f"official_pvalue_vs_draft_difficulty.{extension}"
        if obsolete.exists(): obsolete.unlink()

    diagnostic=[row for row in sim["diagnostic_results"] if row["condition"]=="baseline"]
    learning=[row for row in sim["learning_results"] if row["condition"]=="baseline"]
    (OUT/"numbers.json").write_text(json.dumps({"synthetic":True,"protocol":"protocol-v3; graph-IG ranks with p_own","simulation_content_version":sim["content_version"],"skills":sim["skills"],"diagnostic_questions":sim["diagnostic_questions"],"config":sim["config"],"diagnostic_baseline":diagnostic,"learning_baseline":learning,"nmt2025_pvalue_vs_model":{"n":len(psych),"spearman_rho":rho,"bootstrap_ci95":{"low":rho_ci[0],"high":rho_ci[1]},"model_prediction_method":"mean true P(correct) across the synthetic population, using each item's skill Q-row and configured slip/guess parameters","interpretation":"descriptive agreement only; not IRT calibration","population_seed":sim["config"]["prior_mastery_seed"]+29,"population_size":5000,"items":[{"id":q["id"],"number":q["original_number"],"p_correct_percent":q["psychometrics"]["p_correct_percent"],"model_p_correct":predicted[q["id"]],"difficulty":q["difficulty"],"pdf_page":q["transcription"]["pdf_page"],"source":bank["source"]["url"]} for q in psych]}},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    table_rows=["# Таблиці результатів імітації","","Дані синтетичні; це не результати пілоту та не підсумки роботи.","","## Базова діагностика","","Root Precision@3/Recall@3 після фіксованих 15 питань — основні метрики пошуку. Питання до першого потрапляння — лише допоміжне: випадковий вибір природно накопичує шанс влучити з кожним кроком і не ранжує якість повного списку.","","| Стратегія | Root Precision@3 (95% CI) | Root Recall@3 (95% CI) | Питань до першого потрапляння, допоміжно (95% CI) | Класифікація після 8 (95% CI) | після 15 (95% CI) |","|---|---:|---:|---:|---:|---:|"]
    for row in diagnostic:
        acc8=row['classification_accuracy_after_8']; ci8=row['classification_accuracy_after_8_ci95']
        acc15=row['classification_accuracy_after_15']; ci15=row['classification_accuracy_after_15_ci95']
        table_rows.append(f"| {row['strategy']} | {row['precision_at_3']:.3f} [{row['precision_at_3_ci95']['low']:.3f}; {row['precision_at_3_ci95']['high']:.3f}] | {row['recall_at_3']:.3f} [{row['recall_at_3_ci95']['low']:.3f}; {row['recall_at_3_ci95']['high']:.3f}] | {row['questions_to_first_root_hit']:.2f} [{row['questions_to_first_root_hit_ci95']['low']:.2f}; {row['questions_to_first_root_hit_ci95']['high']:.2f}] | {acc8:.3f} [{ci8['low']:.3f}; {ci8['high']:.3f}] | {acc15:.3f} [{ci15['low']:.3f}; {ci15['high']:.3f}] |")
    table_rows += ["","## Базовий цикл навчання","","Середня частка **початкових кореневих прогалин**, що стали освоєними за прихованим станом; Precision@3 усереднено за кожним кроком 1–30. CI — bootstrap за seed-кластерами. «Перше потрапляння» винесене в допоміжний рисунок, бо повторні випадкові вибори рано чи пізно зачіпають кореневу навичку.","","| Варіант | Root-прогалини освоєні після 15 (95% CI) | після 30 (95% CI) | Середній root Precision@3, кроки 1–30 (95% CI) | Brier | Brier base-rate | ROC-AUC | Вправ до першого root-освоєння (95% CI) |","|---|---:|---:|---:|---:|---:|---:|---:|"]
    for row in learning:
        def value_ci(key, digits=3):
            value=row.get(key); ci=row.get(f"{key}_ci95")
            return "н/д" if value is None else (f"{value:.{digits}f} [{ci['low']:.{digits}f}; {ci['high']:.{digits}f}]" if ci else f"{value:.{digits}f}")
        m15=row['mastery_by_tasks']['15']; m30=row['mastery_by_tasks']['30']
        fmt=lambda metric: f"{metric['mean']:.3f} [{metric['ci95']['low']:.3f}; {metric['ci95']['high']:.3f}]"
        table_rows.append(f"| {row['variant']} | {fmt(m15)} | {fmt(m30)} | {value_ci('root_precision_at_3_mean')} | {value_ci('brier')} | {value_ci('constant_base_rate_brier')} | {value_ci('auc_roc')} | {value_ci('tasks_to_first_root_mastery',2)} |")
    table_rows += ["", "## Зміна метрик і чому", "", "У попередній таблиці головним числом було середнє число вправ до першого потрапляння root-навички в top-3 (random 2,76; recent 3,29; bkt_graph 6,42). Цей критерій винагороджує випадковий метод за те, що його top-3 змінюється і колись випадково зачіпає root; він не вимірює точність рекомендацій і тому не використовується для висновку про перевагу.", "", "Основні метрики тепер оцінюють кожен крок і навчальний результат: середній root Precision@3 за 30 кроків; частку початкових кореневих прогалин, які реально освоєні після 15 і 30 вправ; час до першого фактичного засвоєння. Перший root-hit збережений тільки як допоміжний показник. Якщо `bkt_graph` не має кращих значень за новими метриками, це повідомляється як результат симуляції, без зміни визначень чи параметрів після перегляду.", "", "**Інтерпретація `fixed`:** його середній Precision@3 найвищий (0,395), оскільки заданий топологічний порядок заздалегідь ставить кореневі навички на початок списку. Це перевага порядку, закладена в сам baseline, а не адаптивне виявлення індивідуальних прогалин; тому її не слід тлумачити як перевагу персоналізованих рекомендацій.", "", "У порівнянні офіційного P-value з модельним прогнозом 95% bootstrap CI кореляції Спірмена містить нуль. Отже, за цією малою вибіркою немає достатніх підстав стверджувати монотонний зв'язок між ними."]
    table_rows += ["","## Стійкість діагностики до помилкових ребер графа","","| Помилкові ребра | Стратегія | Root Precision@3 після 15 (95% CI) | Root Recall@3 після 15 (95% CI) |","|---:|---|---:|---:|"]
    for condition in ("graph_errors_10%", "graph_errors_20%", "graph_errors_30%"):
        for strategy in ("information_gain", "information_gain_graph"):
            row=next(item for item in sim["diagnostic_results"] if item["condition"]==condition and item["strategy"]==strategy)
            p=row["precision_at_3_after_15"]; pci=row["precision_at_3_after_15_ci95"]
            r=row["recall_at_3_after_15"]; rci=row["recall_at_3_after_15_ci95"]
            table_rows.append(f"| {condition.removeprefix('graph_errors_')} | {strategy} | {p:.3f} [{pci['low']:.3f}; {pci['high']:.3f}] | {r:.3f} [{rci['low']:.3f}; {rci['high']:.3f}] |")
    table_rows += ["","## Чутливість BKT до зсуву початкового prior","","| Умова | Варіант | Brier (95% CI) | Base-rate Brier (95% CI) | ROC-AUC (95% CI) |","|---|---|---:|---:|---:|"]
    for condition in ("p_init_-0.20", "baseline", "p_init_+0.20"):
        for variant in ("bkt", "bkt_graph"):
            row=next(item for item in sim["learning_results"] if item["condition"]==condition and item["variant"]==variant)
            def ci_cell(key):
                value=row[key]; ci=row[f"{key}_ci95"]
                return f"{value:.3f} [{ci['low']:.3f}; {ci['high']:.3f}]" if value is not None else "н/д"
            table_rows.append(f"| {condition} | {variant} | {ci_cell('brier')} | {ci_cell('constant_base_rate_brier')} | {ci_cell('auc_roc')} |")
    table_rows += ["","## НМТ-2025: P-value і прогноз моделі для добірки 1","","| № | PDF сторінка | P-value, % | Прогнозована P(correct) | Рівень за офіційним P-value |","|---:|---:|---:|---:|---|"]
    for q in psych:
        table_rows.append(f"| {q['original_number']} | {q['transcription']['pdf_page']} | {q['psychometrics']['as_published']['P-value']} | {predicted[q['id']]*100:.1f} | {q['difficulty']['level']} |")
    table_rows += ["","P-value — опублікована частка правильних відповідей у вибірці ЛРЦОЯО, а не IRT-параметр. Модельний прогноз — середня P(correct) за 5000 синтетичних профілів із Q-рядком завдання та заданими параметрами slip/guess. Spearman ρ = "+f"{rho:.3f}"+f" (bootstrap 95% CI [{rho_ci[0]:.3f}; {rho_ci[1]:.3f}]), n=22; інтервал містить нуль, тому немає достатніх підстав стверджувати монотонний зв'язок. Вибірка мала, результат описовий і не є калібруванням. Джерело: [ЛРЦОЯО, офіційний PDF НМТ-2025, добірка 1]("+bank["source"]["url"]+").","","Обмеження: CI симуляції — bootstrap за seed; параметри популяції задані синтетично. Таблиці не є результатами пілоту та не встановлюють причинного ефекту.","","Детальні дані: [`protocol-v3-own-rank/results.json`](protocol-v3-own-rank/results.json). Повторний розрахунок: `python3 scripts/simulate.py --config docs/sim/config.json --out docs/research/protocol-v3-own-rank`. "]
    item_result_path = OUT / "item-difficulty" / "results.json"
    if item_result_path.is_file():
        item_result=json.loads(item_result_path.read_text(encoding="utf-8"))
        summaries=item_result["summary"]; deltas=item_result["paired_differences"]
        table_rows += ["", "## Додатковий синтетичний експеримент: параметри складності item", "",
                       "Окрема синтетична перевірка; 20 seed × 200 тестових учнів, 2000 окремих калібрувальних учнів на завдання, bootstrap 1000 за seed. Модель оцінюється на тестових відповідях, відмінних від калібрувальних.", "",
                       "| Варіант | Brier, нижче краще (95% CI) | ROC-AUC, вище краще (95% CI) | Root-прогалини освоєні після 30 (95% CI) |", "|---|---:|---:|---:|"]
        for variant,label in (("bkt_skill_graph","BKT + граф навичок"),("bkt_skill_graph_item","BKT + граф + item-параметри")):
            m=summaries[variant]
            table_rows.append(f"| {label} | {m['brier']['mean']:.3f} [{m['brier']['ci95'][0]:.3f}; {m['brier']['ci95'][1]:.3f}] | {m['auc_roc']['mean']:.3f} [{m['auc_roc']['ci95'][0]:.3f}; {m['auc_roc']['ci95'][1]:.3f}] | {m['root_gap_mastery_after_30']['mean']:.3f} [{m['root_gap_mastery_after_30']['ci95'][0]:.3f}; {m['root_gap_mastery_after_30']['ci95'][1]:.3f}] |")
        table_rows += ["", "Парна різниця `item − базовий` (95% CI за однаковими seed):", "",
                       f"- Brier: {deltas['brier']['item_minus_base']:.3f} [{deltas['brier']['paired_seed_bootstrap_ci95'][0]:.3f}; {deltas['brier']['paired_seed_bootstrap_ci95'][1]:.3f}].",
                       f"- ROC-AUC: {deltas['auc_roc']['item_minus_base']:.3f} [{deltas['auc_roc']['paired_seed_bootstrap_ci95'][0]:.3f}; {deltas['auc_roc']['paired_seed_bootstrap_ci95'][1]:.3f}].",
                       f"- Частка освоєних root-прогалин: {deltas['root_gap_mastery_after_30']['item_minus_base']:.3f} [{deltas['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][0]:.3f}; {deltas['root_gap_mastery_after_30']['paired_seed_bootstrap_ci95'][1]:.3f}].", "",
                       "У цьому контрольованому генераторі item-варіант має кращий прогнозний Brier/AUC, але нижчу частку засвоєних кореневих пробілів. Це ілюструє, що кращий прогноз відповіді не гарантує кращої навчальної рекомендації. Усі цифри синтетичні.",
                       "Офіційні 22 P-value не використані як тестові мітки для параметрів, отриманих з тих самих P-value. Для них сформовано лише окремий JSON із параметричними пропозиціями, не оціненими тут. Це не IRT-калібрування й не реплікація KT-IDEM. Деталі та точна команда: [`item-difficulty/report.md`](item-difficulty/report.md); відтворення: `python3 scripts/simulate_item_difficulty.py --config docs/sim/item_difficulty_config.json --out docs/research/item-difficulty/results.json`."]
    (OUT/"tables.md").write_text("\n".join(table_rows)+"\n",encoding="utf-8")
    (OUT/"REPRODUCE.md").write_text("""# Відтворення дослідницьких артефактів\n\nУсі симульовані результати — синтетичні, не містять даних учнів. Для повторення повного прогону (20 seeds × 200 синтетичних учнів на seed, bootstrap=1000) виконай:\n\n```bash\npython3 scripts/simulate.py --config docs/sim/config.json --out docs/research/protocol-v3-own-rank\npython3 scripts/build_research_materials.py\n```\n\nПовний симулятор створює таблиці й SVG; `build_research_materials.py` будує реєстр чисел, PNG (300 dpi) та рисунок офіційного P-value проти модельної P(correct). Модельний прогноз використовує 5000 відтворюваних синтетичних профілів, Q-рядок кожного завдання та параметри slip/guess. Spearman з bootstrap CI описує лише узгодженість у малій вибірці n=22; це не IRT і не калібрування.\n\nPNG рендеряться Firefox у висоту, що відповідає SVG-холсту, без зайвої нижньої області. Усі джерела, seed і параметри записані у `numbers.json`; дані не є результатами пілоту.\n""",encoding="utf-8")
    captions={"answers_to_root_detection":"Допоміжно: кількість запитань до першого виявлення кореневого дефіциту",
              "precision_by_graph_error":"Точність top-3 за частки помилкових ребер графа",
              "mastery_by_practice_count":"Частка освоєних навичок за кількістю вправ",
              "classification_accuracy":"Точність класифікації після 8 і 15 відповідей",
              "architecture":"Архітектура навчальної системи",
              "math_skill_graph":"Граф математичних навичок і передумов",
              "bkt_update_scheme":"Схема байєсівського оновлення та переходу навчання",
              "synthetic_bkt_trajectory":"Приклад синтетичної траєкторії BKT",
              "learning_variant_root_hit":"Середній root Precision@3, реальне освоєння та Brier у циклі навчання",
              "official_pvalue_vs_model_prediction":"Опублікована частка правильних відповідей проти прогнозу моделі"}
    (OUT/"figures.md").write_text("# Ілюстрації\n\nСинтетичні та схематичні зображення; не є даними реального пілоту. Для кожного рисунка є SVG і PNG (300 dpi).\n\n"+"\n".join(f"## {captions.get(name,name)}\n\n![{captions.get(name,name)}](figures/{name}.png)\n\n[SVG](figures/{name}.svg)" for name in names)+"\n",encoding="utf-8")
    print(f"FIGURES={len(names)} SVG+PNG; NMT2025={len(psych)}; output={OUT}")
    driver.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
