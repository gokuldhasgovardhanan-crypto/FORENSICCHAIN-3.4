"""Synthetic timing screen. Never used to authorize or deny a handoff."""
from functools import lru_cache
import random

def examples(seed,n):
    rng=random.Random(seed)
    return [[rng.choices([1,2,3],[75,21,4])[0],max(1,round(rng.lognormvariate(2.3,.55),2))] for _ in range(n)]

@lru_cache(1)
def model():
    from sklearn.ensemble import IsolationForest
    return IsolationForest(n_estimators=100,contamination=.05,random_state=28,n_jobs=1).fit(examples(28,1000))

def screen(requests,minutes):
    if minutes is None or minutes<0 or requests<1:
        return {'state':'INSUFFICIENT_HISTORY'}
    score=float(model().decision_function([[requests,minutes]])[0])
    return dict(state='REVIEW_TIMING' if score<0 else 'NO_TIMING_FLAG',
        requests=requests,minutes=round(minutes,2),margin=round(score,6),model='IsolationForest-synthetic-28')
