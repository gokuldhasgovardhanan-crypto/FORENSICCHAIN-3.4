"""A separate CVAT experiment. No PHI, uploads or runtime model replacement."""
import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
import torch
from sklearn.metrics import confusion_matrix,roc_auc_score,f1_score
from ai_engine import neural as model
from ai_engine.calibration import calibrate
from backend.vault import read_image
from .dataset import load

def evaluate(y,s,t):
    p=s>t
    tn,fp,fn,tp=confusion_matrix(y,p,labels=[0,1]).ravel().tolist()
    return dict(threshold=t,n=len(y),intact=tn+fp,altered=tp+fn,alarms=fp,misses=fn,
                fpr=fp/(tn+fp),fnr=fn/(fn+tp),f1=float(f1_score(y,p)),auc=float(roc_auc_score(y,s)),
                confusion=[[tn,fp],[fn,tp]])

def run(root,out,device='cpu',kind='staged'):
    rows=load(root)
    out.mkdir(parents=True,exist_ok=False)
    torch.manual_seed(42)
    torch.set_num_threads(2)
    def batches(rs):
        for i in range(0,len(rs),16):
            imgs=[np.asarray(read_image(r['path'].read_bytes())) for r in rs[i:i+16]]
            yield model.encode(imgs,device)[1]
    def subset(split):
        return [r for r in rows if r['split']==split]
    intact=[r for r in subset('train') if not r['target']]
    pool=torch.cat(list(batches(intact))).flatten(0,1)
    # Greedy farthest-first sampling. Only intact training views enter the bank.
    dist=torch.full((len(pool),),float('inf'),device=device)
    selected=[0]
    for _ in range(min(512,len(pool))-1):
        dist=torch.minimum(dist,torch.linalg.vector_norm(pool-pool[selected[-1]],dim=1))
        selected.append(int(dist.argmax()))
    bank=pool[selected]
    old,_,served=model.models()
    baseline=old['bank'].to(device)
    def score(rs,with_reference=False):
        outputs=[];previous=[]
        for feats in batches(rs):
            outputs.append(model.patch_scores(feats,bank).flatten(1).amax(1).cpu())
            if with_reference:previous.append(model.patch_scores(feats,baseline).flatten(1).amax(1).cpu())
        return np.array([r['target'] for r in rs]),torch.cat(outputs).numpy(),torch.cat(previous).numpy() if previous else None
    y,s,_=score(subset('validation'))
    t=calibrate(s,y)
    val=evaluate(y,s,t)
    # Freeze artefact before opening the test split for feature extraction.
    torch.save({'bank':bank.cpu(),'threshold':t},out/'seal.pt')
    start=time.perf_counter()
    y,s,prior=score(subset('test'),True)
    elapsed=time.perf_counter()-start
    summary={'kind':kind,'model':'MobileNetV3 Small / PatchCore','base_sha256':model.BASE_HASH,
        'device':device,'torch':str(torch.__version__),'seed':42,'memory_patches':len(selected),'intact_training_views':len(intact),
        'dataset_sha256':hashlib.sha256(json.dumps(sorted((r['item_id'],r['split'],r['sha256'],r['target']) for r in rows)).encode()).hexdigest(),
        'artifact_sha256':model.sha(out/'seal.pt'),'study_sha256':model.sha(__file__),'views':len(rows),
        'items':{a:len(set(r['item_id'] for r in subset(a))) for a in ['train','validation','test']},
        'timing_ms_per_view_both_models':elapsed*1000/len(y),'validation':val,
        'original':evaluate(y,prior,served['previous_threshold']),'recalibrated':evaluate(y,prior,served['patch_threshold']),
        'candidate':evaluate(y,s,t)}
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    import csv
    with (out/'review.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['sha256','changed','baseline_distance','candidate_distance','review'])
        for r,v,b in zip(subset('test'),s,prior):
            w.writerow([r['sha256'],r['target'],float(b),float(v),'miss' if v<=t and r['target'] else 'false alert' if v>t and not r['target'] else 'correct'])
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('dataset',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--device',choices=['cpu','cuda'],default='cpu')
    p.add_argument('--synthetic',action='store_true')
    a=p.parse_args()
    print(json.dumps(run(a.dataset,a.output,a.device,'synthetic' if a.synthetic else 'staged'),indent=2))
