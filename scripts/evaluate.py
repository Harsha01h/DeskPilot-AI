"""Live evaluation. Requires API key + running PostgreSQL; prints actual Markdown."""
from datetime import datetime,timezone
from deskpilot.graph import build_helpdesk
from scripts.cases import CASES, assess

def cell(text):
    return str(text).replace(' · ', ' / ').replace('|','\\|').replace('\n',' ').replace('\r',' ')

def main():
    agent=build_helpdesk()
    results=[]
    for case in CASES:
        result=agent.ask(case[1])
        results.append((case,result,assess(case,result)))
    passed=sum(ok for _,_,ok in results)
    print(f'Live run: {datetime.now(timezone.utc).isoformat(timespec="seconds")} / {passed}/{len(results)} checks passed. Synthetic data.\n')
    print('| # | Question | Observed answer | Observed sources | Route | Result |')
    print('|---|---|---|---|---|---|')
    for i,(case,result,ok) in enumerate(results,1):
        values=[i,case[1],result['answer'],', '.join(result['sources']) or 'None',result['route'],'PASS' if ok else 'FAIL']
        print('| '+' | '.join(cell(x) for x in values)+' |')
    return 0 if passed==len(results) else 1

if __name__=='__main__':
    raise SystemExit(main())
