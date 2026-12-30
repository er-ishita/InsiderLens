import csv
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from uuid import uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'AIML models'))
from ml.engine import train, FIELDS
from ml.generate import DATA
from v2.engine import analyze_activity, load


class Activity(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, str_min_length=1, str_max_length=120)
    event_id: str = Field(default_factory=lambda: uuid4().hex)
    user_id: str
    department: str
    device_id: str
    activity_type: str
    resource: str = 'Workspace'
    timestamp: AwareDatetime
    login_hour: int = Field(strict=True, ge=0, le=23)
    files_accessed: int = Field(strict=True, ge=0, le=10**12)
    sensitive_files: int = Field(strict=True, ge=0, le=10**12)
    download_mb: float = Field(strict=True, ge=0, le=10**12)
    failed_logins: int = Field(strict=True, ge=0, le=10**12)
    new_device: StrictBool
    off_hours: StrictBool
    permission_violation: StrictBool
    usb_connected: StrictBool
    approved_activity: StrictBool


def profiles():
    load()
    history = defaultdict(list)
    teams = defaultdict(list)
    with DATA.open() as source:
        for row in csv.DictReader(source):
            sample = {key: float(row[key]) for key in FIELDS + ['login_hour']}
            history[row['user_id']].append(dict(sample, date=row['date']))
            teams[row['department']].append(sample)
    typical = {team: {key: median(row[key] for row in rows) for key in FIELDS + ['login_hour']}
               for team, rows in teams.items()}
    for uid, profile in train()[0].items():
        yield uid, dict(profile, history=history[uid], team=typical[profile['department']])


def scenario(uid, kind, timestamp=None):
    profile = train()[0][uid]
    unusual = kind in ('midnight', 'compromise', 'exfiltration')
    bulk = kind in ('backup', 'exfiltration')
    login = kind in ('midnight', 'compromise')
    scale = random.uniform(.7, 1.2)
    files = max(500, int(profile['files_accessed'] * 12)) if bulk else int(profile['files_accessed'] * scale)
    device = 'DEV_098' if uid != 'EMP_098' else 'DEV_042'
    return Activity(user_id=uid, department=profile['department'],
        timestamp=timestamp or datetime.now(timezone.utc),
        device_id=device if unusual else profile['devices'][0],
        activity_type='login' if login else 'file_download' if bulk else random.choice(
            ['file_access', 'application_usage', 'logout', 'device_connection', 'sensitive_access']),
        resource='Identity portal' if login else 'Confidential archive' if bulk else random.choice(['Workspace', 'Team files']),
        login_hour=0 if unusual else round(profile['login_hour']),
        files_accessed=0 if login else files,
        download_mb=0 if login else 4800 if bulk else round(profile['download_mb'] * scale, 2),
        sensitive_files=0 if login else 350 if bulk else min(files, int(profile['sensitive_files'] * scale)),
        failed_logins=4 if kind == 'compromise' else 0, new_device=unusual, off_hours=unusual,
        permission_violation=kind == 'exfiltration', usb_connected=kind == 'exfiltration',
        approved_activity=kind == 'backup')
