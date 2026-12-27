from io import BytesIO
from pathlib import Path
import random,shutil,subprocess,os,wave,math,struct
from PIL import Image,ImageDraw,ImageFont

def picture(serial="FC-DEMO100",kind="seal",change=False):
    rng=random.Random(103 if kind in ("seal","watch") else 263)
    pic=Image.new("RGB",(560,420),(167,181,188))
    d=ImageDraw.Draw(pic)
    for i in range(340):
        x=rng.randrange(0,554);y=rng.randrange(0,410)
        c=rng.choice([(80,98,124),(210,218,222),(40,80,120),(118,138,149)])
        d.ellipse((x,y,x+rng.randrange(2,7),y+rng.randrange(2,9)),fill=c)
    if kind=="seal":
        d.rounded_rectangle((40,115,520,305),radius=14,fill=(231,217,144),outline=(3,10,23),width=5)
        for k in range(13):
            x=58+k*33;d.line((x,131,x+30,161),fill=(27,82,110),width=4)
            d.line((x,253,x+30,282),fill=(27,82,110),width=4)
        try: font=ImageFont.truetype("DejaVuSans-Bold.ttf",52)
        except OSError: font=ImageFont.load_default()
        d.text((76,180),serial,font=font,fill=(8,13,24))
        if change: d.polygon([(400,113),(526,119),(525,309),(398,275),(430,219)],fill=(55,83,105))
    else:
        d.rounded_rectangle((193,30,362,391),radius=27,fill=(61,70,79),outline=(11,21,34),width=8)
        d.ellipse((137,82,420,356),fill=(208,181,109),outline=(13,26,39),width=8)
        for i in range(95):
            x=rng.randint(183,377);y=rng.randint(116,321)
            d.line((x,y,x+rng.randint(1,15),y+rng.randint(1,11)),fill=(23,41,59),width=2)
        d.line((278,135,278,220,354,250),fill=(0,9,14),width=8)
        if change: d.rectangle((191,108,344,227),fill=(92,104,97))
    f=BytesIO();pic.save(f,format="PNG");return f.getvalue()

def audio():
    b=BytesIO()
    with wave.open(b,"wb") as w:
        w.setparams((1,2,16000,0,"NONE","not compressed"))
        w.writeframes(b''.join(struct.pack("<h",int(1400*math.sin(x*2*math.pi*440/16000))) for x in range(16000)))
    return b.getvalue()

def video():
    ff=shutil.which("ffmpeg")
    if not ff: return None
    p=subprocess.run([ff,"-nostdin","-hide_banner","-loglevel","error","-f","lavfi","-i","testsrc=size=320x180:rate=10",
          "-t","1","-threads","1","-c:v","mpeg4","-movflags","frag_keyframe+empty_moov","-f","mp4","pipe:1"],
          capture_output=True,timeout=10)
    return p.stdout if p.returncode==0 else None
