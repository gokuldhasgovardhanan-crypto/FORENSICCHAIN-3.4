from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import simpleSplit
from pathlib import Path
import json
root=Path(__file__).resolve().parents[1]
data=json.loads((root/'frontend/src/guide.json').read_text())
c=Canvas(str(root/'frontend/public/FORENSICCHAIN-Guide.pdf'),pagesize=(595,842))
c.setTitle('FORENSICCHAIN 3.4 | Application guide')
ink='#102930';green='#00685B';muted='#435c63'
def box(x,y,w,h,col):
    c.setFillColor(col);c.rect(x,842-y-h,w,h,fill=1,stroke=0)
def text(x,y,s,n=11,col=ink,font='Helvetica',w=500,step=15):
    c.setFillColor(col);c.setFont(font,n)
    for line in simpleSplit(s,font,n,w):
        c.drawString(x,842-y,line);y+=step
    return y
def page(n,title):
    box(0,0,595,102,ink);box(0,100,595,3,'#32D2B0')
    text(38,32,'FORENSICCHAIN    /    3.4                                    APPLICATION GUIDE',10,'#80EED3','Courier-Bold')
    text(38,76,title,25,'#ffffff','Helvetica-Bold')
    box(38,796,519,1,'#ccdeda')
    text(38,817,'RESEARCH BUILD   /   FICTIONAL EVIDENCE ONLY',9,muted,'Courier-Bold')
    text(505,817,f'{n:02} / 07',10,green,'Courier-Bold')
page(1,'Find your starting point')
text(38,138,'Open Application guide in the sidebar to search by task. Use the book icon in the top bar to check a step while keeping your current form open. Press Esc to return.',12,w=515,step=17)
for i,(role,task,_) in enumerate(data['roles'].values()):
    y=185+i*60
    if i%2==0:box(38,y,519,60,'#EFF6F5')
    text(48,y+24,role,11,green,'Helvetica-Bold')
    text(188,y+21,task,10.6,w=353,step=14)
text(38,640,'Quick index',17,ink,'Helvetica-Bold')
titles=['Sign in and create a case','Access and digital evidence','Physical inspection and review','Handoffs and storage','Ledger checks and delays','AI results and reports']
for i,title in enumerate(titles):
    x=38+265*(i%2);y=676+(i//2)*36
    text(x,y,f'0{i+2}',11,green,'Courier-Bold');text(x+25,y,title,10.6)
    c.linkAbsolute(title,'page'+str(i+2),(x,842-y-6,x+251,842-y+16),thickness=0)
c.showPage()
for i,title in enumerate(titles):
    page(i+2,title);c.bookmarkPage('page'+str(i+2));c.addOutlineEntry(title,'page'+str(i+2))
    for j in range(2):
        k=i*2+j;dest,group,name,*steps=data['topics'][k]; y=130+j*331
        text(38,y,f'{k+1:02}    /    '+group.upper(),10,green,'Courier-Bold')
        text(38,y+26,name,17,ink,'Helvetica-Bold');pos=y+53
        for number,s in enumerate(steps[:3],1):
            text(38,pos,str(number).zfill(2),11,green,'Courier-Bold')
            pos=text(66,pos,s,11.4,w=487,step=15)+9
        box(38,pos-3,519,57,'#E6F5F0');box(38,pos-3,3,57,green)
        end=text(51,pos+14,steps[3],10.6,green,'Helvetica-Bold',487,14)
        assert end<=pos+66 and pos+54<y+320,(k,pos,end)
    c.showPage()
c.save()
