"""Local synthetic prototype. Each call scores one cumulative daily snapshot."""
import csv, math
from datetime import datetime
from functools import lru_cache
from statistics import median
from collections import defaultdict
from sklearn.ensemble import IsolationForest
from .generate import DATA

FIELDS=['files_accessed','download_mb','sensitive_files','failed_logins']
FLAGS=['new_device','off_hours','permission_violation','usb_connected','approved_activity']

def profile(rows):
    return {**{k:median(r[k] for r in rows) for k in FIELDS+['login_hour']},
            'devices':sorted({r['device_id'] for r in rows}),'department':rows[0]['department']}

def features(row,p):
    # Ignore low activity early in the day. Measure only excess volume.
    return [max(0, math.log2((row[k]+1)/(p[k]+1))) for k in FIELDS]+[abs(row['login_hour']-p['login_hour'])]

@lru_cache(maxsize=1)
def train():
    groups=defaultdict(list)
    with DATA.open() as f:
        for r in csv.DictReader(f):
            for k in FIELDS+['login_hour']:
                r[k]=float(r[k])
            groups[r['user_id']].append(r)
    profiles={u:profile(rows) for u,rows in groups.items()}
    x=[features(r,profiles[u]) for u,rows in groups.items() for r in rows]
    model=IsolationForest(n_estimators=100,random_state=42).fit(x)
    return profiles,model

def get_profile(user_id):
    p=train()[0][user_id]
    return dict(p,devices=p['devices'][:])

def analyze_activity(activity):
    a=dict(activity)
    for k in ['event_id','user_id','department','device_id','activity_type','timestamp']:
        if not isinstance(a.get(k),str) or not a[k].strip():
            raise ValueError(k)
    if datetime.fromisoformat(a['timestamp']).tzinfo is None:
        raise ValueError('timestamp needs timezone')
    for k in FIELDS+['login_hour']:
        allowed=(float,int) if k=='download_mb' else (int,)
        if type(a.get(k)) not in allowed or not 0<=a[k]<=1e12:
            raise ValueError(k)
    if a['login_hour']>23 or a['sensitive_files']>a['files_accessed']:
        raise ValueError('Invalid login hour or sensitive count')
    for k in FLAGS:
        if type(a.get(k)) is not bool:
            raise ValueError(k)
    profiles,model=train()
    p=profiles.get(a['user_id'])
    if not p or p['department']!=a['department']:
        raise ValueError('Unknown user or department mismatch')
    x=features(a,p)
    raw=float(-model.score_samples([x])[0])
    # Heuristic points, not probabilities. Calibration is specific to this demo.
    points=round(25*min(1,max(0,(raw-.50)/.19)))
    reasons=[]
    if points:
        reasons.append(f'Isolation Forest anomaly signal (+{points})')
    new=a['new_device'] or a['device_id'] not in p['devices']
    violation=a['permission_violation']
    approved=a['approved_activity'] and not (new or violation or a['failed_logins']>=3 or a['usb_connected'])
    bulk=False
    for k,threshold,weight in zip(FIELDS[:3],[4,5,5],[15,18,12]):
        if a[k]>=threshold*max(1,p[k]):
            bulk=True
            value=round(weight*.1) if approved else weight
            points+=value
            reasons.append(f"{k}: {a[k]} vs daily median {p[k]:g} (+{value})")
    if bulk and approved:
        reasons.append('Verified approval reduced volume points')
    for condition,label,value in [
        (new,'Unfamiliar device',18),
        (a['off_hours'] or x[-1]>=5,'Unusual hours',12),
        (a['failed_logins']>=3,'Repeated failed logins',25),
        (violation,'Permission violation',30),
        (a['usb_connected'],'External storage connected',5)]:
        if condition:
            points+=value
            reasons.append(f'{label} (+{value})')
    score=min(100,points)
    level=sum(score>=t for t in (30,60,80))
    category='Routine activity'
    if bulk and not approved:
        category='Potential data exfiltration'
    elif new and a['failed_logins']>=3:
        category='Potential account compromise'
    elif violation:
        category='Access policy violation'
    elif bulk and approved:
        category='Approved bulk activity'
    elif level:
        category='Unusual activity'
    return dict(event_id=a['event_id'],user_id=a['user_id'],risk_score=score,
        risk_level=['Low','Moderate','High','Critical'][level],anomaly_detected=score>=30,
        threat_type=category,risk_factors=reasons,
        recommended_action=['Monitor','Review','Restrict Downloads' if bulk else 'Reauthenticate',
                            'Prioritise analyst review'][level])
