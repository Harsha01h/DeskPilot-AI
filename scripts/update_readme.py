"""Insert observed live-evaluation output into README. Never invent results."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
readme=ROOT/'README.md'
report=ROOT/'docs'/'live-evaluation.md'
start='<!-- LIVE_EVAL_START -->'
end='<!-- LIVE_EVAL_END -->'
text=readme.read_text(encoding='utf-8')
observed=report.read_text(encoding='utf-8-sig').strip().replace('┬╖','/').replace('Â·','/').replace(' · ',' / ')

if not observed.startswith('Live run:') or '| Observed answer |' not in observed:
    raise SystemExit('Report is missing live evaluation output. Run the evaluator first.')
left,rest=text.split(start,1)
_,right=rest.split(end,1)
report.write_text(observed+'\n',encoding='utf-8')
readme.write_text(left+start+'\n\n'+observed+'\n\n'+end+right,encoding='utf-8')
print('README updated with the captured live report.')
