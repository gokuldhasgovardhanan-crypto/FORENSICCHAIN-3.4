"""Build UI data only from the included research measurements."""
from pathlib import Path
import json,re,shutil
base=Path(__file__).resolve().parents[1]
data=base/'research/results'
s=json.loads((data/'expanded/summary.json').read_text())
assert s['kind']=='synthetic'
rows=re.findall(r'<tr>\s*<td>register-(\d+)</td>(.*?)</tr>',(data/'caliper.html').read_text(),re.S)
bench=[]
for k,r in rows[:2]:
    passed,failed,sent,maximum,minimum,mean,rate=map(float,re.findall(r'<td>([0-9.]+)</td>',r))
    bench.append(dict(target=int(k),passed=int(passed),failed=int(failed),mean=mean,rate=rate))
assert len(bench)==2
s['bench']=bench
(base/'frontend/src/study.json').write_text(json.dumps(s,indent=2))
