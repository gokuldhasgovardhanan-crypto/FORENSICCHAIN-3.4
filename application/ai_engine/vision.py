"""Conservative, auditable baselines. Scores are measurements, not authenticity."""
from io import BytesIO
from hashlib import sha256
from pathlib import Path
import csv,re,os,shutil,subprocess
import cv2 as cv
import numpy as np
from backend.vault import read_image

from . import neural
VERSION="fc2-cv-2.3"
BUILD=sha256(Path(__file__).read_bytes()).hexdigest()
cv.setNumThreads(1)
cv.setRNGSeed(42)

def readiness():
    available,pp=neural.status()
    state="SYNTHETIC_ONLY" if available else "MODEL_NOT_READY"
    return {
        "AERE":{"status":state,"method":"MobileNetV3 Small · four experimental categories"},
        "IPA":{"status":"READY","method":"Case-approved guideline lookup; no invented rules"},
        "IQAE":{"status":"READY_BASELINE","method":"OpenCV blur, exposure, glare and resolution"},
        "ASRE":{"status":"READY" if pp else "FALLBACK","method":"PaddleOCR PP-OCRv4 via ONNX" if pp else "Tesseract or manual review"},
        "ASTDE":{"status":state,"method":"PatchCore distances plus aligned SSIM baseline"},
        "AIVE":{"status":state,"method":"Siamese projection and ORB/SIFT geometry"},
        "PCCD":{"status":"READY_BASELINE","method":"Geometric alignment and SSIM; no deep model configured"},
        "ICAD":{"status":"READY_RULES","method":"Transfer frequency rule plus advisory synthetic Isolation Forest on the inspection worker"},
        "IERAE":{"status":"READY_RULES","method":"Highest-severity-wins; explicit reason codes"},
        "XAAE":{"status":"READY","method":"Input hashes, code checksum, measurements and human decisions"},
        "digital_intelligence":{"status":"MODEL_NOT_READY","method":"Whisper and other extraction models not configured"}
    }

def gray(b,width=1000):
    im=read_image(b)
    im.thumbnail((width,width))
    return cv.cvtColor(np.array(im),cv.COLOR_RGB2GRAY)

def quality(b):
    im=read_image(b)
    w,h=im.size
    im.thumbnail((1000,1000))
    g=cv.cvtColor(np.array(im),cv.COLOR_RGB2GRAY)
    lap=float(cv.Laplacian(g,cv.CV_32F).var())
    under=float((g<28).mean()); over=float((g>247).mean())
    lo,hi=np.percentile(g,[5,95]); contrast=float(hi-lo)
    issues=[]
    if min(w,h)<260: issues.append("LOW_RESOLUTION")
    if lap<32: issues.append("POSSIBLE_BLUR")
    if under>.44: issues.append("UNDEREXPOSED")
    if over>.55: issues.append("OVEREXPOSED_OR_GLARE")
    if contrast<35: issues.append("LOW_CONTRAST_OR_OBSTRUCTION")
    return {"state":"RECAPTURE" if issues else "PASS","issues":issues,"width":w,"height":h,
            "laplacian_variance":round(lap,2),"dark_fraction":round(under,3),"bright_fraction":round(over,3),
            "contrast_p95_p5":round(contrast,1),"limitations":["Does not prove the required region is unobstructed"]}

def ocr(b,registered,manual):
    expected=registered.upper()
    if manual:
        return {"outcome":"MATCH" if manual==expected else "MISMATCH","source":"OPERATOR_TRANSCRIPTION",
                "serial":manual,"registered":expected,"confidence":None}
    try:
        return neural.serial(b,expected)
    except Exception:
        pass
    if not shutil.which("tesseract"):
        return {"outcome":"MANUAL_REVIEW_REQUIRED","source":"UNAVAILABLE","registered":expected,"confidence":None}
    try:
        im=read_image(b)
        im.thumbnail((1280,1280)); fp=BytesIO(); im.save(fp,format="PNG")
        p=subprocess.run(["tesseract","stdin","stdout","-l","eng","--psm","11","tsv"],input=fp.getvalue(),
                         stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8,check=True)
        candidates=[]
        for r in csv.DictReader(p.stdout.decode("utf-8","replace").splitlines(),delimiter="\t"):
            raw=(r.get("text") or "").strip().upper()
            # Use a serial-like candidate only when it contains a digit and shape/length match.
            if len(raw)!=len(expected) or not re.fullmatch(r"[A-Z0-9-]+",raw) or not any(x.isdigit() for x in raw):
                continue
            conf=float(r["conf"])
            if conf>=65:
                bb=[int(r[k]) for k in ("left","top","width","height")]
                candidates.append((raw,conf,bb))
        uniq={v[0] for v in candidates}
        if len(uniq)==1:
            raw,conf,bb=max(candidates,key=lambda v:v[1])
            return {"outcome":"MATCH" if raw==expected else "POTENTIAL_MISMATCH","source":"TESSERACT",
                    "serial":raw,"registered":expected,"confidence":round(conf,1),"ocr_bounds_thumbnail":bb,
                    "ocr_thumbnail_size":list(im.size)}
    except (ValueError,KeyError,OSError,subprocess.SubprocessError):
        return {"outcome":"MANUAL_REVIEW_REQUIRED","source":"TESSERACT_UNAVAILABLE","registered":expected,"confidence":None}
    return {"outcome":"UNREADABLE","source":"TESSERACT","registered":expected,"confidence":None}

def feature_alignment(a,b):
    out={"method":"ORB + RANSAC","good_matches":0,"inliers":0,"inlier_ratio":None,"coverage":None,"points":[]}
    for key,det,norm in (("ORB",cv.ORB_create(nfeatures=1200),cv.NORM_HAMMING),("SIFT",cv.SIFT_create(nfeatures=850),cv.NORM_L2)):
        akey,ades=det.detectAndCompute(a,None); bkey,bdes=det.detectAndCompute(b,None)
        if ades is None or bdes is None or len(ades)<3 or len(bdes)<3:
            continue
        m=cv.BFMatcher(norm).knnMatch(bdes,ades,k=2)
        good=[p[0] for p in m if len(p)==2 and p[0].distance<.73*p[1].distance]
        if len(good)<4:
            if len(good)>out["good_matches"]:
                out.update({"method":key+" + RANSAC","good_matches":len(good)})
            continue
        src=np.float32([bkey[v.queryIdx].pt for v in good]); dst=np.float32([akey[v.trainIdx].pt for v in good])
        M,use=cv.estimateAffinePartial2D(src,dst,method=cv.RANSAC,ransacReprojThreshold=4,maxIters=1500,confidence=.99)
        if M is None: continue
        i=use.ravel().astype(bool); n=int(i.sum())
        if n<out["inliers"]: continue
        coverage=float(cv.contourArea(cv.convexHull(dst[i]))/a.size) if n>=3 else 0
        result={"method":key+" + RANSAC","good_matches":len(good),"inliers":n,
                "inlier_ratio":round(n/len(good),3),"coverage":round(coverage,4),
                "points":[[round(float(x),1) for x in (*d,*s)] for d,s in zip(dst[i][:36],src[i][:36])]}
        scale=float(np.hypot(M[0,0],M[0,1]))
        if n>=12 and n/len(good)>=.48 and coverage>=.03 and .6<=scale<=1.65:
            return result,M
        out=result
    return out,None

def ssim(a,b):
    x,y=a.astype(np.float32),b.astype(np.float32)
    g=lambda z:cv.GaussianBlur(z,(11,11),1.5)
    ax,by=g(x),g(y)
    va,vb=g(x*x)-ax*ax,g(y*y)-by*by
    cov=g(x*y)-ax*by
    return ((2*ax*by+6.5025)*(2*cov+58.5225))/((ax*ax+by*by+6.5025)*(va+vb+58.5225))

def visual(reference,observed,kind):
    a,b=gray(reference),gray(observed)
    feat,T=feature_alignment(a,b)
    vals={"reference_size":[a.shape[1],a.shape[0]],"observed_size":[b.shape[1],b.shape[0]],"features":feat}
    if T is None:
        if a.shape!=b.shape or kind=="object":
            result="POTENTIAL_MISMATCH" if feat["good_matches"]>=4 and feat["inliers"]<=4 else "INCONCLUSIVE"
            return {**vals,"state":result,"ssim":None,"provenance":"insufficient geometric correspondence"}
        T=np.eye(2,3,dtype=np.float32)
        how="same-size pixel comparison only; repeat camera framing"
    else:
        how="affine alignment from local keypoints"
    b2=cv.warpAffine(b,T,(a.shape[1],a.shape[0]))
    mask=cv.warpAffine(np.ones_like(b),T,(a.shape[1],a.shape[0]),flags=cv.INTER_NEAREST)
    valid=cv.erode(mask,np.ones((13,13),np.uint8))>0
    if valid.mean()<.55:
        return {**vals,"state":"INCONCLUSIVE","ssim":None,"provenance":"less than 55% overlap"}
    sm=ssim(a,b2)
    s=float(np.clip(sm[valid].mean(),-1.,1.))
    diff=(np.abs(a.astype(np.float32)-b2.astype(np.float32))>=24)&(sm<.68)&valid
    diff=cv.morphologyEx(diff.astype(np.uint8),cv.MORPH_OPEN,np.ones((3,3),np.uint8))
    n,_,stats,_=cv.connectedComponentsWithStats(diff)
    boxes=[[int(x) for x in row[:4]] for row in sorted(stats[1:n],key=lambda r:-r[4])[:12] if row[4]>=35]
    changed=float(diff.sum()/valid.sum())
    state=("POTENTIAL_VISIBLE_CHANGE" if changed>.024 or s<.71 else
           "VISUALLY_CONSISTENT" if s>=.83 else "INCONCLUSIVE")
    if kind=="object" and s<.70 and changed>.14: state="POTENTIAL_MISMATCH"
    residual=np.where(valid,np.clip(1-sm,0,1),0)
    vals["difference_grid"]=neural.grid(cv.resize(residual.astype(np.float32),(48,48),interpolation=cv.INTER_AREA),1)
    vals["observable_fraction"]=round(float(valid.mean()),4)
    vals["region_count"]=int((stats[1:n,4]>=35).sum())
    return {**vals,"state":state,"ssim":round(s,4),"changed_fraction":round(changed,4),"regions_in_reference":boxes,
            "provenance":how,"limits":"Research thresholds; compare visible appearance only, not authenticity"}

def inspection(*,seal,seal_ref,object_image,object_ref,registered,manual,category,transfer_count):
    out={"modules":readiness(),"engine_version":VERSION,"artifact_sha256":BUILD,
         "seal_quality":quality(seal) if seal else None,"object_quality":quality(object_image) if object_image else None,
         "seal_serial":{"outcome":"NOT_EXAMINED"},"seal_comparison":{"state":"NOT_EXAMINED"},
         "object_comparison":{"state":"NOT_EXAMINED"},"condition":{"state":"NOT_EXAMINED"},
         "custody_rule_findings":[],"reasons":[]}
    def flag(sev,code,message):
        out["reasons"].append({"severity":sev,"code":code,"explanation":message})
    if seal:
        if out["seal_quality"]["issues"]:
            flag("review","SEAL_PHOTO_RECAPTURE","The seal image did not pass quality checks.")
            out["seal_comparison"]={"state":"INSUFFICIENT_IMAGE_QUALITY"}
        elif seal_ref and registered:
            out["seal_serial"]=ocr(seal,registered,manual)
            if manual:
                try:
                    independent=neural.serial(seal,registered.upper())
                    out["seal_serial"]["independent_ocr"]=independent
                    if independent.get("serial") and independent["serial"]!=manual:
                        flag("review","READINGS_DIFFER","Machine and manual readings differ. Inspect the original label.")
                except Exception:
                    out["seal_serial"]["independent_ocr"]={"outcome":"UNAVAILABLE"}
            o=out["seal_serial"]["outcome"]
            if o=="MISMATCH": flag("critical","MANUALLY_OBSERVED_SERIAL_MISMATCH","The operator-entered seal serial differs from the registered serial. Supervisor verification required.")
            elif o=="POTENTIAL_MISMATCH": flag("high","POSSIBLE_OCR_MISMATCH","OCR returned a different serial; check the photo and verify manually.")
            elif o!="MATCH": flag("review","SERIAL_NEEDS_REVIEW","Neither OCR nor a qualified manual reading resolved the seal serial.")
            out["seal_comparison"]=visual(seal_ref,seal,"seal")
            if out["seal_comparison"]["state"]=="POTENTIAL_VISIBLE_CHANGE":
                flag("high","POSSIBLE_SEAL_CHANGE","Visible regions differ from the stored reference; examine the actual seal.")
            elif out["seal_comparison"]["state"]=="INCONCLUSIVE":
                flag("review","SEAL_ALIGNMENT_UNCERTAIN","The comparison did not establish a sufficiently similar view.")
    if object_image:
        if category not in {"electronics","jewellery","keys","wallet"}:
            out["object_comparison"]={"state":"NOT_APPLICABLE"}
        elif out["object_quality"]["issues"]:
            out["object_comparison"]={"state":"INSUFFICIENT_IMAGE_QUALITY"}
            flag("review","OBJECT_PHOTO_RECAPTURE","The object image did not pass quality checks.")
        elif object_ref:
            v=visual(object_ref,object_image,"object")
            out["condition"]=v
            out["object_comparison"]={**v,"state":"POTENTIAL_MISMATCH" if v["state"]=="POTENTIAL_MISMATCH" else
                "VISUALLY_CONSISTENT" if v["state"]=="VISUALLY_CONSISTENT" else "INCONCLUSIVE"}
            if v["state"]=="POTENTIAL_MISMATCH":
                flag("high","OBJECT_FEATURE_MISMATCH","The object features do not align reliably with the enrolled view.")
            elif v["state"]=="POTENTIAL_VISIBLE_CHANGE":
                flag("high","POSSIBLE_CONDITION_CHANGE","Aligned views show potentially changed surfaces; verify in person.")
            elif v["state"]=="INCONCLUSIVE":
                flag("review","OBJECT_ALIGNMENT_UNCERTAIN","Capture the enrolled view, if authorized, without opening a container for this check.")
        else:
            out["object_comparison"]={"state":"INCONCLUSIVE"}
            flag("review","REFERENCE_VIEW_MISSING","No baseline matches the selected view.")
    # The research heads are segregated from risk and custody rules.
    good_seal=seal if seal and not out["seal_quality"]["issues"] else None
    good_object=object_image if object_image and not out["object_quality"]["issues"] else None
    if good_seal or good_object:
        try:
            out["research"]=neural.analyze(good_seal,good_object,object_ref)
        except Exception as exc:
            out["research"]={"scope":"UNAVAILABLE","error":type(exc).__name__}
    if transfer_count>=4:
        reason="At least four transfer requests in 24 hours; review the history. This is a rule flag, not a statistical finding."
        out["custody_rule_findings"].append({"code":"TRANSFER_FREQUENCY","count":transfer_count,"explanation":reason})
        flag("review","TRANSFER_FREQUENCY",reason)
    precedence={None:0,"review":1,"high":2,"critical":3}
    sev=max((r["severity"] for r in out["reasons"]),key=precedence.get,default=None)
    out["severity"]=sev
    out["risk"]={None:"NO_DISCREPANCY_FLAGGED","review":"REVIEW_REQUIRED","high":"HIGH_PRIORITY_EXCEPTION","critical":"CRITICAL_EXCEPTION"}[sev]
    return out
