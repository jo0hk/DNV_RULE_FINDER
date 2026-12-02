"""
eval/build_results_page.py — 실험 결과를 웹 페이지(web/results.html)로 만든다

    eval/results/ 의 계산 비교 결과(calc_*.json)와 검색 정확도 결과(baseline.json, finetuned.json)를 읽어
    표와 그래프가 있는 정적 페이지를 만든다. 그래프 SVG는 web/results/ 로 복사한다.
    (사이트는 영어 전용이라 페이지 글도 영어)

실행:  python eval/calc_summary.py && python eval/build_results_page.py
"""
import html
import json
import shutil
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
ROOT = EVAL_DIR.parent
RESULTS = EVAL_DIR / "results"
WEB = ROOT / "web"
sys.path.insert(0, str(EVAL_DIR))
from calc_summary import LEVELS, ORDER, load  # noqa: E402

CONDITION_TEXT = {
    "A": "Rule excerpts as stored in the database. The formulas are images in the PDF, so the text has none.",
    "B": "Same excerpts with the formulas transcribed as text. The LLM does the arithmetic.",
    "B2": "Same as B, but the LLM writes a Python program and the program is run.",
    "B3": "B plus the referenced tables as structured tables (table-text RAG). The LLM does the arithmetic.",
    "B3c": "B3, but the LLM writes a Python program (table-text RAG + code).",
    "C": "The LLM only picks the formula and reads the inputs. A verified Python implementation of the rule calculates.",
}


def esc(text):
    return html.escape(str(text))


def retrieval_rows():
    """검색 정확도: 기존 임베딩 모델 vs 미세조정 모델 (평가 질문 80개)"""
    import evaluate
    rows = []
    for name, label in (("baseline", "bge-small-en-v1.5 (deployed)"), ("finetuned", "bge-small fine-tuned on DNV (not deployed)")):
        path = RESULTS / f"{name}.json"
        if not path.exists():
            continue
        records = json.loads(path.read_text(encoding="utf-8"))
        for method, key in (("Hybrid (service)", "hybrid"), ("Vector only", "vector")):
            rows.append((label, method, evaluate.summarize([r[key] for r in records]), len(records)))
    return rows


def main():
    calc = load()
    (WEB / "results").mkdir(exist_ok=True)
    for svg in ("calc_accuracy.svg", "calc_by_difficulty.svg"):
        shutil.copy(RESULTS / svg, WEB / "results" / svg)

    calc_rows = "".join(
        f"<tr><th scope='row'>{c}</th><td>{esc(CONDITION_TEXT[c])}</td>"
        f"<td class='num'><b>{s['accuracy']:.1f}%</b><small>{s['accuracy_min']:.0f}–{s['accuracy_max']:.0f}</small></td>"
        + "".join(f"<td class='num'>{s[lv]:.0f}%</td>" for lv in LEVELS)
        + f"<td class='num'>{s['fabricated']}/{s['refuse_total']}</td></tr>"
        for c, s in calc.items())
    runs = next(iter(calc.values()))["runs"] if calc else 0
    questions = next(iter(calc.values()))["questions"] if calc else 0

    ret = retrieval_rows()
    ret_rows = "".join(
        f"<tr><td>{esc(label)}</td><td>{esc(method)}</td>" +
        "".join(f"<td class='num'>{row[k]:.3f}</td>" for k in ("R@1", "R@3", "R@6", "R@10", "MRR@10")) + "</tr>"
        for label, method, row, _ in ret)
    n_ret = ret[0][3] if ret else 0

    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rule Finder Results</title>
<style>
:root {{ --bg:#f5f9fd; --surface:#fff; --surface-2:#edf5fc; --ink:#294863; --muted:#71869a; --line:#dce8f2; --accent:#347fbd; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#111e2b; --surface:#192a3a; --surface-2:#20364a; --ink:#d6e7f4; --muted:#9cb2c5; --line:#30495e; --accent:#81bff0; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.65 "Segoe UI", system-ui, -apple-system, Arial, sans-serif; }}
main {{ max-width:1080px; margin:0 auto; padding:32px 16px 60px; }}
a {{ color:var(--accent); }}
h1 {{ font-size:30px; letter-spacing:-.8px; margin:8px 0 6px; }} h2 {{ font-size:20px; margin:0 0 6px; }}
.lead {{ color:var(--muted); max-width:760px; }}
section {{ background:var(--surface); border:1px solid var(--line); border-radius:16px; padding:22px; margin-top:22px; }}
.scroll {{ overflow-x:auto; }}
table {{ border-collapse:collapse; width:100%; font-size:13px; }}
th, td {{ border-bottom:1px solid var(--line); padding:8px; text-align:left; vertical-align:top; }}
thead th {{ background:var(--surface-2); color:var(--muted); font-size:12px; }}
td.num {{ text-align:right; white-space:nowrap; }} td.num small {{ display:block; color:var(--muted); font-size:11px; }}
.charts {{ display:grid; gap:16px; margin-top:18px; }}
.charts img {{ width:100%; height:auto; border:1px solid var(--line); border-radius:10px; background:#fcfcfb; }}
.findings {{ padding-left:20px; }} .findings li {{ margin:6px 0; }}
.muted {{ color:var(--muted); font-size:13px; }}
</style>
</head>
<body>
<main>
<a href="./">← Back to Rule Finder</a>
<h1>How accurate is it?</h1>
<p class="lead">Two experiments behind the Rule Finder: who should do rule calculations, and how well the search finds the right clause.</p>

<section>
<h2>1. Rule calculations: language model or verified code?</h2>
<p class="muted">{questions} calculation questions written in a ship designer's words, each run {runs} times
(easy 6, medium 9, hard 9, and 4 questions that must be refused because a value is missing or out of the rule's range).
A result counts as correct within 1% of the answer. Model: gemini-3.5-flash-lite. Conditions A to B3c get all the rule
excerpts needed for the six formulas, so retrieval errors are left out.</p>
<div class="scroll"><table>
<thead><tr><th>Condition</th><th>What the model gets</th><th>Accuracy (runs)</th>{''.join(f'<th>{lv}</th>' for lv in LEVELS)}<th>Invented values</th></tr></thead>
<tbody>{calc_rows}</tbody></table></div>
<div class="charts"><img src="results/calc_accuracy.svg" alt="Bar chart of overall accuracy by condition">
<img src="results/calc_by_difficulty.svg" alt="Grouped bar chart of accuracy by question difficulty and condition"></div>
<h3>What we learned</h3>
<ul class="findings">
<li>Without the formulas (A), the model mostly refuses; it only gets table look-ups right.</li>
<li>Giving the formula as text does not help when the model does the arithmetic itself (B, B3): many answers are invented numbers.</li>
<li>Letting the model write code helps a lot (B2), and adding structured tables (table-text RAG, B3c) removes table misreads
and unit mix-ups. The remaining errors are in rule logic, such as which case of a coefficient table applies.</li>
<li>Only the verified implementation (C) answered every question correctly and refused every invalid one. The service uses C.</li>
</ul>
</section>

<section>
<h2>2. Search: does it find the right clause?</h2>
<p class="muted">{n_ret} test questions with a known correct clause. R@k: share of questions whose clause is in the top k results
(the service passes the top 6 to the model). MRR: mean of 1 / rank of the correct clause.</p>
<div class="scroll"><table>
<thead><tr><th>Embedding model</th><th>Search</th><th>R@1</th><th>R@3</th><th>R@6</th><th>R@10</th><th>MRR@10</th></tr></thead>
<tbody>{ret_rows}</tbody></table></div>
<p class="muted">Fine-tuning the embedding model on 12,169 generated question–clause pairs did not change the service accuracy
meaningfully (one question is 1.25 points), so it is not deployed.</p>
</section>
</main>
</body>
</html>
"""
    (WEB / "results.html").write_text(page, encoding="utf-8")
    print(f"저장: {WEB / 'results.html'}")


if __name__ == "__main__":
    main()
