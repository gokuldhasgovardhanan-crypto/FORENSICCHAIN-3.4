"""Calibration is fit to validation scores only. The score comparison is strictly greater."""
import numpy as np

def calibrate(scores,labels):
    s=np.asarray(scores,dtype=float)
    y=np.asarray(labels)
    if s.ndim!=1 or s.shape!=y.shape or set(y.tolist())!={0,1} or not np.isfinite(s).all():
        raise ValueError('Need finite labelled scores in both classes')
    # Use midpoints to avoid tying a boundary to a particular validation photo.
    distinct=np.unique(s)
    choices=np.r_[np.nextafter(s.min(),-np.inf),(distinct[1:]+distinct[:-1])/2,s.max()]
    def loss(t):
        fp=np.mean(s[y==0]>t)
        fn=np.mean(s[y==1]<=t)
        return (fp+2*fn,fn,fp,float(t))
    return float(min(choices,key=loss))
