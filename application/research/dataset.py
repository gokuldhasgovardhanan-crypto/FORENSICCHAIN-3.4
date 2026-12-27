"""CVAT for images 1.1. Input is a research directory outside the evidence vault."""
import csv, hashlib, re, argparse
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import cv2 as cv
from scripts.fiction import picture
from backend.vault import read_image

FIELDS=['item_id','filename','view','split','sha256']
def generate(root, count=150):
    root=Path(root)
    (root/'images').mkdir(parents=True,exist_ok=False)
    xml=ET.Element('annotations')
    ET.SubElement(xml,'version').text='1.1'
    labels=ET.SubElement(ET.SubElement(ET.SubElement(xml,'meta'),'task'),'labels')
    for lab,color in [('intact','#239865'),('changed','#cc4311')]:
        node=ET.SubElement(labels,'label')
        for k,v in [('name',lab),('color',color),('type','tag'),('attributes',None)]:
            ET.SubElement(node,k).text=v
    with (root/'manifest.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS)
        writer.writeheader()
        for i in range(count):
            # Split by identity, before generating any views. Interleave serial ranges.
            split='train' if i%5<3 else 'validation' if i%5==3 else 'test'
            item=f'MOCK-{i:04d}'
            a=cv.imdecode(np.frombuffer(picture(f'FC-{30000+i}'),np.uint8),1)
            for j,view in enumerate(('reference','repeat','lighting','cut','cover','peel')):
                rng=np.random.default_rng(400000+10*i+j)
                im=a.copy()
                x=int(rng.integers(95,421))
                if view=='cut':
                    cv.line(im,(x,120),(x+38,302),(35,44,54),int(rng.integers(9,21)))
                elif view=='cover':
                    cv.rectangle(im,(x-35,136),(x+68,289),(121,94,61),-1)
                elif view=='peel':
                    cv.fillConvexPoly(im,np.int32([[x,116],[x+76,116],[x+38,216],[x-31,251]]),(186,188,186))
                t=cv.getRotationMatrix2D((280,210),float(rng.uniform(-2.5,2.5)),float(rng.uniform(.97,1.03)))
                t[:,2]+=rng.uniform(-5,5,2)
                im=cv.warpAffine(im,t,(560,420),borderMode=cv.BORDER_REFLECT)
                shift=rng.choice([-29,29]) if view=='lighting' else rng.uniform(-12,12)
                im=np.clip(im.astype('float32')+shift+rng.normal(0,3,im.shape).astype('float32'),0,255).astype('uint8')
                data=cv.imencode('.jpg',im,[cv.IMWRITE_JPEG_QUALITY,90])[1].tobytes()
                name=f'{item}-{j}.jpg'
                (root/'images'/name).write_bytes(data)
                writer.writerow(dict(item_id=item,filename=name,view=view,split=split,sha256=hashlib.sha256(data).hexdigest()))
                image=ET.SubElement(xml,'image',id=str(i*6+j),name=name,width='560',height='420')
                ET.SubElement(image,'tag',label='changed' if j>=3 else 'intact',source='auto')
    ET.indent(xml)
    ET.ElementTree(xml).write(root/'annotations.xml',encoding='utf-8',xml_declaration=True)

def load(root):
    root=Path(root)
    xml=(root/'annotations.xml').read_bytes()
    if len(xml)>32000000 or b'<!' in xml or b'\0' in xml:raise ValueError('Use plain UTF-8 CVAT image XML without declarations or entities')
    labels={}
    for el in ET.fromstring(xml).findall('image'):
        key=el.attrib['name']
        tags=el.findall('tag')
        if key in labels or len(tags)!=1 or tags[0].get('label') not in ['intact','changed']:
            raise ValueError('Provide one intact or changed tag per image')
        labels[key]=int(tags[0].get('label')=='changed')
    items={}; rows=[]; seen=set()
    with (root/'manifest.csv').open(encoding='utf-8-sig',newline='') as f:
        for r in csv.DictReader(f):
            item,name,view,split,digest=[r[k] for k in FIELDS]
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',item) or not re.fullmatch(r'[-.A-Za-z0-9_]+\.(jpg|jpeg|png|webp)',name,re.I):
                raise ValueError('Use simple pseudonymous IDs and file names')
            if split not in ('train','validation','test') or items.setdefault(item,split)!=split:
                raise ValueError('Invalid split or same item in multiple splits')
            path=root/'images'/name
            if path.is_symlink() or path.stat().st_size>16777216:raise ValueError('Invalid image file')
            raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=digest or digest in seen or name not in labels:
                raise ValueError('Missing label, reused image or changed file')
            read_image(raw)
            seen.add(digest)
            rows.append(dict(r,target=labels.pop(name),path=path))
    if labels:raise ValueError('Unexpected CVAT images')
    for split in ('train','validation','test'):
        subset=[r for r in rows if r['split']==split]
        if not any(r['target']==0 for r in subset) or (split!='train' and not any(r['target']==1 for r in subset)):
            raise ValueError('Require intact training images and both labels for validation and test')
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('--generate',action='store_true')
    p.add_argument('--count',type=int,default=150)
    a=p.parse_args()
    if a.generate:generate(a.directory,a.count)
    rows=load(a.directory)
    print(len(rows),'views across',len(set(r['item_id'] for r in rows)),'items. No repeated file digests or overlapping item IDs.')
