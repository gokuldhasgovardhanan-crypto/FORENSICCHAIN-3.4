"""Local-only research models. No runtime model downloads or remote image calls."""
from pathlib import Path
from functools import lru_cache
import hashlib,json,re,os
import cv2 as cv
import numpy as np
from backend.vault import read_image

BASE=Path(__file__).resolve().parents[1]/'weights'
BASE_HASH='047dcff4addef86ea5bc2eff13c9614dc11f47ab1160d0a71a25e7db994f4e1f'
OCR_HASHES=['d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9','48fc40f24f6d2a207a2b1091d3437eb3cc3eb6b676dc3ef9c37384005483683b']
CLASSES=['electronics','jewellery','keys','wallet']
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

@lru_cache(1)
def backbone(device="cpu"):
    import torch
    from torchvision.models import mobilenet_v3_small
    torch.set_num_threads(2)
    path=BASE/'mobilenet.pth'
    if sha(path)!=BASE_HASH:raise ValueError('MobileNetV3 checksum mismatch')
    net=mobilenet_v3_small(weights=None)
    net.load_state_dict(torch.load(path,map_location="cpu",weights_only=True))
    return net.features.eval().requires_grad_(False).to(device)

def encode(images,device="cpu"):
    import torch
    import torch.nn.functional as F
    x=torch.from_numpy(np.stack([cv.resize(i,(160,160),interpolation=cv.INTER_AREA) for i in images])).float()/255
    x=((x-torch.tensor([.485,.456,.406]))/torch.tensor([.229,.224,.225])).permute(0,3,1,2)
    x=x.to(device)
    parts=[]
    with torch.no_grad():
        for i,layer in enumerate(backbone(device)):
            x=layer(x)
            if i in (3,8):
                local=F.avg_pool2d(x,3,1,1)
                parts.append(F.interpolate(local,size=(10,10),mode='bilinear',align_corners=False))
        patches=F.normalize(torch.cat(parts,1),dim=1).flatten(2).transpose(1,2)
        return x.mean((2,3)),patches,x

def projector():
    import torch.nn as nn
    return nn.Sequential(nn.Linear(576,128),nn.ReLU(),nn.Linear(128,48))

def patch_scores(patches,bank):
    import torch
    scores=torch.cdist(patches.reshape(-1,patches.shape[-1]),bank).amin(1)
    return scores.reshape(-1,10,10)

@lru_cache(1)
def models():
    import torch
    path=BASE/'heads.pt'
    report=json.loads((BASE/'evaluation.json').read_text())
    if sha(path)!=report['artifact'] or report['base']!=BASE_HASH:raise ValueError('Research bundle mismatch')
    weights=torch.load(path,map_location='cpu',weights_only=True)
    head=projector()
    head.load_state_dict(weights['projection'])
    backbone()
    return weights,head.eval().requires_grad_(False),report

@lru_cache(1)
def paddle():
    import rapidocr_onnxruntime as rt
    folder=Path(rt.__file__).parent/'models'
    if [sha(folder/f'ch_PP-OCRv4_{kind}_infer.onnx') for kind in ('det','rec')]!=OCR_HASHES:
        raise ValueError('PP-OCR model checksum mismatch')
    return rt.RapidOCR(intra_op_num_threads=2,inter_op_num_threads=1)

def serial(raw,expected):
    im=read_image(raw);im.thumbnail((1280,1280))
    hits,_=paddle()(cv.cvtColor(np.asarray(im),cv.COLOR_RGB2BGR),use_cls=False)
    rows=[]
    for points,text,score in hits or []:
        code=text.strip().upper()
        if re.fullmatch(r'[A-Z0-9-]{3,48}',code) and any(x.isdigit() for x in code) and float(score)>=.80:
            rows.append((float(score),code,points))
    result=dict(source='PaddleOCR PP-OCRv4 / RapidOCR ONNX',registered=expected,
                model_sha256=OCR_HASHES,minimum_score=.80,ocr_thumbnail_size=list(im.size))
    if len({x[1] for x in rows})!=1:
        return dict(result,outcome='UNREADABLE' if not rows else 'AMBIGUOUS',confidence=None)
    score,text,points=max(rows,key=lambda x:x[0])
    return dict(result,outcome='MATCH' if text==expected else 'POTENTIAL_MISMATCH',
                serial=text,confidence=round(score*100,2),polygon=np.asarray(points).tolist())

def grid(data,scale):
    return np.round(np.clip(np.asarray(data)/max(float(scale),1e-8),0,1)*255).astype('uint8').tolist()

@lru_cache(1)
def expanded():
    import torch
    path=BASE/'expanded.pt'
    expected='ba5b879ceab9922b4eee6aa07e5122d84c3d9ee6578cf985d7c16361a8d426e2'
    if sha(path)!=expected:raise ValueError('Seal study weights do not match this build')
    return torch.load(path,map_location='cpu',weights_only=True),expected

def analyze(seal=None,obj=None,reference=None):
    import torch
    import torch.nn.functional as F
    weights,head,report=models()
    out=dict(scope='SYNTHETIC_RESEARCH_ONLY',base=BASE_HASH,artifact=report['artifact'],
             code_sha256=sha(__file__),maps={})
    if obj:
        views=[obj,reference] if reference else [obj]
        vec,_,maps=encode([np.asarray(read_image(b)) for b in views])
        logits=vec[0]@weights['classifier'].T+weights['bias']
        probs=logits.softmax(0)
        idx=int(probs.argmax())
        out['category']={'suggestion':CLASSES[idx],'softmax':round(float(probs[idx]),4),'calibrated':False}
        cam=(maps[0]*weights['classifier'][idx,:,None,None]).sum(0).relu()
        if cam.max()>0:out['maps']['classification']=grid(cam,cam.max())
        if reference:
            embeds=F.normalize(head(vec),dim=1)
            similarity=float(embeds[0]@embeds[1])
            out['siamese']={'cosine':round(similarity,5),'threshold':report['pair_threshold'],
                'below_threshold':similarity<report['pair_threshold'],'fingerprint_sha256':[hashlib.sha256(z.numpy().tobytes()).hexdigest() for z in embeds]}
    if seal:
        _,patches,_=encode([np.asarray(read_image(seal))])
        scores=patch_scores(patches,weights['bank'])[0]
        limit=report['patch_threshold']
        out['patchcore']={'maximum_distance':round(float(scores.max()),5),'threshold':limit,
             'outlier':float(scores.max())>limit,'memory_size':len(weights['bank'])}
        out['maps']['patchcore']=grid(scores,limit*1.5)
        try:
            other,checksum=expanded()
            distances=patch_scores(patches,other['bank'])[0]
            threshold=other['threshold']
            out['expanded']=dict(maximum_distance=round(float(distances.max()),5),threshold=threshold,
                                 outlier=float(distances.max())>threshold,model_sha256=checksum)
            out['maps']['expanded']=grid(distances,threshold*1.5)
        except (OSError,ValueError,RuntimeError,KeyError):
            out['expanded_error']='Study comparison unavailable'
    return out

def status():
    try:
        _,_,report=models()
        available=True
    except Exception:available=False
    try:paddle();ocr=True
    except Exception:ocr=False
    return available,ocr
