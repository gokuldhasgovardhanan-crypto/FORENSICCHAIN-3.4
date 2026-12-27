"""Run a deterministic check of conventional baselines on fictional fixtures.
Do not report these fixture results as statistical model accuracy.
"""
from io import BytesIO
import json
from PIL import Image
from ai_engine.vision import quality, visual, ocr
from scripts.fiction import picture
a=picture()
changed=picture(change=True)
w=picture(kind="watch")
wd=picture(kind="watch",change=True)
b=BytesIO()
Image.new("RGB",(320,320),"white").save(b,format="PNG")
def compact(d):
    return {k:d.get(k) for k in ("state","ssim","changed_fraction")}
result={"scope":"Synthetic, deterministic software fixtures only; no model accuracy",
        "seal_unchanged":compact(visual(a,a,"seal")),"seal_changed":compact(visual(a,changed,"seal")),
        "object_identical":compact(visual(w,w,"object")),"object_different":compact(visual(w,a,"object")),
        "condition_change":compact(visual(w,wd,"object")),
        "low_quality":quality(b.getvalue()),"optional_ocr":ocr(a,"FC-DEMO100",None)}
print(json.dumps(result,indent=2))
