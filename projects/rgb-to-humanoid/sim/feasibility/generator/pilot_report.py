"""Render a standalone local decision record for one completed P123 comparison."""
import json,sys,html
from pathlib import Path
result=Path(sys.argv[1])
r=json.loads(result.read_text())
p=r['protocol'];gain=p['arms'][1]
def cell(a):
 color='#09674e' if a['decision']=='held' else '#9b4a27'
 samples=' / '.join(str(x['bilateral']) for x in a['pair'])
 return f'<td style="color:{color}">{html.escape(a["decision"])}<small>{samples}</small></td>'
def row(a,b):
 assert all(a[k]==b[k] for k in ('hand','direction','twist','mu','offset','fit'))
 return f'<tr><td>{a["hand"]}<small>{a["direction"]} {a["twist"]}°</small></td><td>{a["mu"]}<small>{a["offset"]:+} mm</small></td>{cell(a)}{cell(b)}</tr>'
rows=''.join(row(a,b) for a,b in zip(r['rows'][::2],r['rows'][1::2],strict=True))
out=Path(sys.argv[2])
out.write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>P123 · Grasp pilot</title>
<style>
body{{background:#f6f7f3;color:#1b2b31;font:16px/1.5 system-ui;margin:auto;max-width:820px;padding:4vw}}h1{{letter-spacing:-.05em;font-size:clamp(32px,6vw,56px);margin:10px 0}}h2{{font-size:19px;letter-spacing:-.02em}}section{{padding:20px;background:white;border:1px solid #dee4e0;border-radius:10px;margin:20px 0}}strong{{color:#126258}}small{{display:block;color:#657373}}table{{width:100%;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}}td,th{{padding:8px 2px;border-bottom:1px solid #e5e8e6}}li{{margin:10px 0}}summary{{cursor:pointer;font-weight:600}}@media(max-width:500px){{table{{font-size:12px}}section{{padding:10px}}}}
</style>
<strong>P123 &nbsp; / &nbsp; GRASP ONLY &nbsp; / &nbsp; MUJOCO {p['engine']}</strong>
<h1>{html.escape(r['gate'])}</h1>
<p>Change only finger closure to {gain:.0%} of its original excursion. Keep the selected pose, wrist path, contact settings and actuator limits fixed within each pair. End at 2.1 s before lowering.</p>
<section><h2>Paired development check</h2>
<table><tr><th>Hand</th><th>Baseline</th><th>Candidate</th></tr>
{''.join(f'<tr><td>{h}</td><td>{a}/{len(p["settings"])}</td><td>{b}/{len(p["settings"])}</td></tr>' for h,a,b in r['summary'])}</table>
<p>These settings are known development cases. Each hand has its own selected fit. Do not use this small sample to rank hardware.</p>
<details><summary>Inspect each condition</summary>
<p>Counts show loaded bilateral samples at 1 ms / 0.5 ms. Require 145 of 160 and contact at the final sample. A speed violation, inversion or excessive penetration fails the test.</p>
<table><tr><th>Hand</th><th>μ / Y</th><th>Baseline</th><th>Candidate</th></tr>{rows}</table></details></section>
<h2>How changes advance</h2>
<ol><li><b>Freeze the inputs.</b> Validate material response first. Archive model, code, fit and condition identifiers before simulation.</li>
<li><b>Run the paired pilot.</b> A candidate must gain at least one hold, lose none and avoid additional speed or penetration failures. Obstructions or inverted elements block promotion.</li>
<li><b>Check the full P123 grid.</b> Only promising candidates advance to nine settings per hand. Confirm on unseen conditions before adding products. Keep placement separate.</li>
<li><b>Train only when needed.</b> Compare an IK baseline with a policy that learns small corrections to wrist and finger commands. Keep the same observation budget and independent evaluator. Reject simulator exploits before collecting training data.</li></ol>
<small>Local experiment · {p['hash'][:16]} · No automatic deployment</small></html>""")
