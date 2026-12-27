"""Frozen MobileNetV3 transfer learning, identity-disjoint pairs and a PatchCore memory bank."""
from pathlib import Path
from io import BytesIO
import numpy as np,json,hashlib
import cv2 as cv
from . import neural as nn
from scripts.fiction import picture

def sample(cls,identity,view):
    rng=np.random.default_rng(identity+cls*2048)
    img=np.full((224,224,3),180,np.uint8)
    color=tuple(int(i) for i in rng.integers(20,115,3))
    if cls==0:
        cv.rectangle(img,(57,16),(167,209),color,-1)
        cv.rectangle(img,(65,29),(159,180),(205,206,192),-1)
        cv.circle(img,(112,194),8,(200,200,200),-1)
    if cls==1:
        cv.rectangle(img,(85,11),(139,211),color,-1)
        cv.circle(img,(112,110),62,color,-1)
        cv.circle(img,(112,110),53,(217,207,169),-1)
        cv.line(img,(112,110),(112,68),color,4)
        cv.line(img,(112,110),(139,110),color,4)
    if cls==2:
        cv.circle(img,(112,57),40,color,13)
        cv.rectangle(img,(100,92),(124,202),color,-1)
        for y in (145,166,190):cv.rectangle(img,(123,y),(146,y+10),color,-1)
    if cls==3:
        cv.rectangle(img,(18,58),(207,173),color,-1)
        cv.rectangle(img,(28,68),(197,163),(203,195,181),2)
        cv.rectangle(img,(153,94),(215,130),(155,120,90),-1)
    for _ in range(32):
        x,y=rng.integers(52,168,2)
        cv.circle(img,(int(x),int(y)),int(rng.integers(2,8)),tuple(map(int,rng.integers(20,230,3))),-1)
    aug=np.random.default_rng(3210+cls*300+identity*4+view)
    affine=cv.getRotationMatrix2D((112,112),float(aug.uniform(-7,7)),float(aug.uniform(.94,1.04)))
    img=cv.warpAffine(img,affine,(224,224),borderMode=cv.BORDER_REPLICATE)
    return np.clip(img.astype(float)+aug.uniform(-12,12)+aug.normal(0,2,img.shape),0,255).astype(np.uint8)

def seals(i,changed):
    raw=picture(f'FC-{10000+i}',change=changed)
    a=cv.imdecode(np.frombuffer(raw,np.uint8),1)
    rng=np.random.default_rng(678+i)
    return np.clip(a[:,:,::-1].astype(float)+rng.uniform(-12,12)+rng.normal(0,3,a.shape),0,255).astype(np.uint8)

def train(path,progress=lambda s:None):
    import torch
    import torch.nn.functional as F
    from sklearn.metrics import roc_auc_score,confusion_matrix,f1_score
    torch.manual_seed(42)
    torch.set_num_threads(2)
    path=Path(path);path.mkdir(exist_ok=True,parents=True)
    progress('Extracting MobileNetV3 features')
    def extract(images,index):
        return torch.cat([nn.encode(images[i:i+16])[index] for i in range(0,len(images),16)])
    def group(start,end):
        x=extract([sample(c,i,v) for c in range(4) for i in range(start,end) for v in range(2)],0)
        y=torch.arange(4).repeat_interleave(2*(end-start))
        return x,y
    train_x,labels=group(0,20)
    val,_=group(20,26)
    test,y=group(26,36)
    progress('Training classifier and Siamese projection')
    classifier=torch.nn.Linear(576,4)
    head=nn.projector()
    opt=torch.optim.AdamW(list(classifier.parameters())+list(head.parameters()),lr=.002)
    curve=[]
    for epoch in range(60):
        z=F.normalize(head(train_x),dim=1).reshape(4,20,2,-1)
        left,right=z[:,:,0],z[:,:,1]
        positive=(left-right).square().sum(-1)
        negative=(left-right.roll(epoch%19+1,1)).norm(dim=-1)
        loss=F.cross_entropy(classifier(train_x),labels)+positive.mean()+F.relu(1.1-negative).square().mean()
        opt.zero_grad();loss.backward();opt.step()
        if epoch%5==4:curve.append(round(float(loss.detach()),5))
    def pairs(x):
        z=F.normalize(head(x).detach(),dim=1).reshape(4,-1,2,48)
        a,b=z[:,:,0],z[:,:,1]
        return torch.cat([(a*b).sum(-1).flatten(),(a*b.roll(1,1)).sum(-1).flatten()]).numpy()
    def truth(scores):return np.arange(len(scores))<len(scores)//2
    def threshold(v):
        thresholds=np.unique(v)
        return float(max(thresholds,key=lambda t:np.mean((v>=t)==truth(v))))
    pair_threshold=threshold(pairs(val))
    pair=pairs(test)
    progress('Building a greedy PatchCore coreset')
    pool=extract([seals(i,False) for i in range(24)],1).flatten(0,1)
    selected=[0];dist=torch.full((len(pool),),float('inf'))
    for _ in range(255):
        dist=torch.minimum(dist,(pool-pool[selected[-1]]).square().sum(1))
        selected.append(int(dist.argmax()))
    bank=pool[selected]
    def scores(images):return nn.patch_scores(extract(images,1),bank).flatten(1).amax(1).numpy()
    from .calibration import calibrate
    validation=scores([seals(i,changed) for changed in (True,False) for i in range(24,40)])
    limit=calibrate(validation,truth(validation).astype(int))
    previous=float(np.quantile(validation[16:],.95))
    progress('Scoring untouched synthetic test partitions')
    patch=scores([seals(i,changed) for changed in (True,False) for i in range(40,60)])
    def binary(v,pred):
        return dict(n=len(v),auc=float(roc_auc_score(truth(v),v)),f1=float(f1_score(truth(v),pred,zero_division=0)),
                    confusion=confusion_matrix(truth(v),pred,labels=[False,True]).tolist())
    pred=classifier(test).argmax(1)
    progress('Evaluating PP-OCRv4 serial readings')
    ocr={"n":12,"exact":0,"unresolved":0,"incorrect":0}
    for number in range(60,72):
        label=f"FC-{10000+number}"
        reading=nn.serial(picture(label),label)
        ocr["exact" if reading.get("serial")==label else "incorrect" if reading.get("serial") else "unresolved"]+=1
    artifact=path/'heads.pt'
    torch.save(dict(projection=head.state_dict(),classifier=classifier.weight.detach(),bias=classifier.bias.detach(),bank=bank),artifact)
    report=dict(ocr=ocr,ocr_hashes=nn.OCR_HASHES,base=nn.BASE_HASH,artifact=nn.sha(artifact),training_code=nn.sha(__file__),seed=42,loss=curve,
        dataset='Synthetic drawings v1 • no case files',epochs=60,labels=nn.CLASSES,
        object_identities={'train':80,'validation':24,'test':40},seal_training_normal=24,seal_validation_normal=16,
        classification=dict(n=len(test),accuracy=float((pred==y).float().mean()),macro_f1=float(f1_score(y,pred,average='macro')),confusion=confusion_matrix(y,pred).tolist()),
        pair_threshold=pair_threshold,siamese=binary(pair,pair>=pair_threshold),
        seal_validation_changed=16,calibration_sha256=nn.sha(Path(__file__).with_name('calibration.py')),
        calibration='Validation only, minimise false alert rate + twice the miss rate',
        previous_threshold=previous,previous_patchcore=binary(patch,patch>previous),
        patch_threshold=limit,patchcore=binary(patch,patch>limit))
    (path/'evaluation.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    return report
if __name__=='__main__':
    import sys
    print(json.dumps(train(sys.argv[1],print)))
