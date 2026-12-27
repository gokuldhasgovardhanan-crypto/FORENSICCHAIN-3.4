"""Supervisor-only experiment runner. Results cannot overwrite serving models."""
import json,os,time
from uuid import uuid4
from pathlib import Path
from filelock import FileLock,Timeout
from fastapi import HTTPException
from ai_engine import neural
from .db import db,audit,now

def directory():
    location=Path(os.getenv('FC23_RUNS',str(Path.home()/'.fc23-runs')))
    location.mkdir(parents=True,exist_ok=True,mode=0o700)
    return location

def write(path,value):
    part=path.with_suffix('.tmp')
    part.write_text(json.dumps(value,allow_nan=False))
    part.replace(path)

def summary():
    result=[]
    for f in sorted(directory().glob('*/run.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:8]:
        run=json.loads(f.read_text())
        if run['state'] in ('running','queued') and time.time()-f.stat().st_mtime>1800:
            run['state']='interrupted'
        result.append(run)
    ready,ocr=neural.status()
    info=json.loads((neural.BASE/'evaluation.json').read_text()) if ready else None
    return {'served':info,'ocr':ocr,'runs':result}

def launch(tasks,actor):
    root=directory()
    guard=FileLock(str(root/'exclusive.lock'),thread_local=False)
    try:guard.acquire(timeout=0)
    except Timeout:raise HTTPException(409,'A training run is in progress')
    try:
        token=uuid4().hex
        dest=root/token
        dest.mkdir(mode=0o700)
        run={'id':token,'started':now().isoformat(),'state':'queued','phase':'Waiting for CPU'}
        with db() as c:audit(c,None,actor,"TRAINING_REQUESTED",{"run":token,"dataset":"synthetic-v1"})
        write(dest/'run.json',run)
        tasks.add_task(execute,dest,run,actor,guard)
        return {'id':token}
    except Exception:
        guard.release()
        raise

def execute(dest,run,actor,guard):
    def progress(phase):
        run.update(phase=phase,state='running')
        write(dest/'run.json',run)
    try:
        from ai_engine.training import train
        metrics=train(dest,progress)
        run.update(state='completed',phase='Evaluation complete',metrics=metrics)
    except Exception as e:
        run.update(state='failed',phase=type(e).__name__)
    finally:
        try:
            run['finished']=now().isoformat()
            write(dest/'run.json',run)
            with db() as c:audit(c,None,actor,"TRAINING_FINISHED",{"run":run["id"],"state":run["state"],"artifact":run.get('metrics',{}).get('artifact')})
        finally:guard.release()
