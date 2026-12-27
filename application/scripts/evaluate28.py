"""Run from project root with python -m scripts.evaluate28."""
from ai_engine.custody import examples,model
from pathlib import Path
import json,random
from sklearn.metrics import accuracy_score,precision_recall_fscore_support,confusion_matrix

def main():
    data=json.loads(Path('weights/evaluation.json').read_text())
    rows=[]
    def record(label,y,p,avg='binary'):
        precision,recall,f1,_=precision_recall_fscore_support(y,p,average=avg,zero_division=0)
        rows.append(f'| {label} | {len(y)} | {accuracy_score(y,p):.3f} | {precision:.3f} | {recall:.3f} | {f1:.3f} |')
        return confusion_matrix(y,p).tolist()
    for key,title in [('classification','MobileNetV3, macro'),('siamese','Siamese, positive class'),('patchcore','PatchCore, change')]:
        pairs=[(i,j) for i,row in enumerate(data[key]['confusion']) for j,n in enumerate(row) for _ in range(n)]
        record(title,*zip(*pairs),'macro' if key=='classification' else 'binary')
    rng=random.Random(29)
    xs=examples(29,400)+[[rng.randint(4,9),rng.randint(4,25)] for _ in range(50)]+[[1,rng.randint(90,360)] for _ in range(50)]
    labels=[0]*400+[1]*100
    base=record('Four-request rule',labels,[int(n>=4) for n,t in xs])
    forest=record('Isolation Forest',labels,(model().predict(xs)==-1).astype(int))
    hybrid=record('Either screen',labels,[int(n>=4 or pred<0) for (n,t),pred in zip(xs,model().predict(xs))])
    report="""# FORENSICCHAIN 2.8 · Experimental validation

| Task | Samples | Accuracy | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|
"""+'\n'.join(rows)+f"""

## What the results mean

The first three rows recompute metrics from the saved synthetic confusion matrices in weights/evaluation.json. All four classification classes received equal weight. Binary rows treat matrix index 1 as positive. OCR exactly matched {data['ocr']['exact']} of {data['ocr']['n']} generated labels. PatchCore flagged 10 of 20 unchanged samples. An alert needs independent review.

The Supabase aggregate on 15 December 2026 contained 900 synthetic transfers with a nonnegative decision interval. Every interval rounded to 10 minutes. These records supply no labelled examples of unusual timing.

The timing benchmark uses a separate deterministic simulation. An Isolation Forest was fit on 1,000 generated ordinary histories (seed 28). Seed 29 generated 400 ordinary histories plus 50 bursts of 4–9 requests and 50 delayed decisions of 90–360 minutes. Each feature pair represents requests in 24 hours and minutes to decision. The simple baseline uses the same count window. The combined row is an offline comparison. In the application the existing rule runs at inspection time, while the advisory model uses the latest decided transfer's window. Timing scores do not change custody.

Confusion matrices follow [[true negative, false positive], [false negative, true positive]].

- Count rule {base}
- Isolation Forest {forest}
- Either screen {hybrid}

These deliberately separated test cases measure implementation behavior. They cannot establish field accuracy, intent, or authenticity. Obtain independently labelled samples from distinct cases, split by case and collection site, and evaluate false alerts before operational use.

## Ledger and application checks

The original single-host 2.4 Fabric experiment recorded 72 sequential registrations, 528.87 ms median, 552.02 ms P95 and 1.876 registrations per second. See docs/PERFORMANCE.md for the excluded failed run and peer patch. These are historical measurements. Concurrent throughput, distributed fault tolerance and the paired cloud deployment remain unmeasured.

The 2.8 local suite passed 18 tests including role mismatch, access controls, encrypted fixture reads, archive simulation, duplicate receipt recovery and queued acceptance without a worker. The web-only test does not submit to a public gateway. No independent production security review has been performed.
"""
    Path('Validation-2.8.md').write_text(report)
    print(*rows,sep='\n')
if __name__=='__main__':main()
