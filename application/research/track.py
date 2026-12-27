"""Only non-identifying metrics are logged. Remote publication is explicit and private."""
from pathlib import Path
import json, os, argparse, tempfile, hashlib, re, shutil

def log(out,store):
    os.environ['MLFLOW_ENABLE_ARTIFACTS_PROGRESS_BAR']='false'
    os.environ['MLFLOW_ENABLE_TELEMETRY']='false'
    os.environ['MLFLOW_ALLOW_FILE_STORE']='true'
    import mlflow
    info=json.loads((out/'summary.json').read_text())
    mlflow.set_tracking_uri(store.resolve().as_uri())
    mlflow.set_experiment('FORENSICCHAIN-seals')
    receipt={}
    for name in ['original','recalibrated','candidate']:
        with mlflow.start_run(run_name=name) as run:
            mlflow.log_params({k:info[k] for k in ('dataset_sha256','kind','views','seed','device','torch','base_sha256','study_sha256')})
            mlflow.log_params({f'items_{k}':v for k,v in info['items'].items()})
            mlflow.log_param('threshold',info[name]['threshold'])
            mlflow.log_metrics({k:v for k,v in info[name].items() if k not in ('confusion','threshold')})
            receipt[name]=run.info.run_id
        if mlflow.get_run(receipt[name]).info.status!='FINISHED':raise RuntimeError('Tracking failure')
    (out/'tracking.json').write_text(json.dumps({'version':mlflow.__version__,'completed':receipt},indent=2))
    print('Read back 3 completed local MLflow runs.')

def stage(out,target):
    data=json.loads((out/'summary.json').read_text())
    if data['kind']!='synthetic':raise ValueError('Only synthetic study artefacts can be exported')
    binary=(out/'seal.pt').read_bytes()
    if hashlib.sha256(binary).hexdigest()!=data['artifact_sha256']:raise ValueError('Corrupt model')
    target.mkdir(parents=True,exist_ok=False)
    (target/'seal.pt').write_bytes(binary)
    (target/'summary.json').write_text(json.dumps(data,indent=2))
    (target/'README.md').write_text(f"""---
library_name: pytorch
tags:
- anomaly-detection
- synthetic
---
# FORENSICCHAIN 3.4 • Experimental seal memory bank

For supervised research on simulated package labels only. Use with the exact MobileNetV3 Small backbone and preprocessing in FORENSICCHAIN 3.4. Load the bank using weights_only=True. Compare the maximum nearest patch distance with the validation threshold {data['candidate']['threshold']:.5f}.

The synthetic study contains {data['views']} views grouped by package. Only intact training views build the memory bank. The test has {data['candidate']['n']} views, {data['candidate']['alarms']} false alerts and {data['candidate']['misses']} misses. Random variation within one rendering process cannot establish field accuracy. No real evidence was used. Never use this score alone to conclude that an item has been altered or to authorise a transfer.

SHA-256 {data['artifact_sha256']}
""")

def publish(out,repo):
    from huggingface_hub import HfApi
    if not re.fullmatch(r'[A-Za-z0-9_-]+/[A-Za-z0-9._-]+',repo):raise ValueError('Use owner/repository')
    api=HfApi(endpoint='https://huggingface.co',token=os.environ['HF_TOKEN'])
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/'export'
        stage(out,target)
        if api.model_info(repo).private is not True:raise ValueError('Select an existing private model repository')
        rev=json.loads((target/'summary.json').read_text())['artifact_sha256']
        commit=api.upload_folder(folder_path=target,repo_id=repo,repo_type='model',path_in_repo='models/'+rev,commit_message='Synthetic seal model '+rev[:12],allow_patterns=['seal.pt','summary.json','README.md'])
        if api.model_info(repo,revision=commit.oid).sha!=commit.oid:raise RuntimeError('Check upload')
        print('Private model revision',commit.oid)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('results',type=Path)
    p.add_argument('--local',type=Path)
    p.add_argument('--export',type=Path)
    p.add_argument('--private-repo')
    args=p.parse_args()
    if args.local:log(args.results,args.local)
    if args.export:stage(args.results,args.export)
    if args.private_repo:publish(args.results,args.private_repo)
