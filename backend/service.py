from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select, func

from . import database as db, ml_adapter as ml


def get(conn, table, key):
    row = conn.execute(select(table).where(table.c.id == key)).mappings().first()
    if not row:
        raise HTTPException(404, f'{table.name}: unknown ID')
    return dict(row)


def score(activity):
    try:
        return ml.analyze_activity(activity.model_dump(mode='json'))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


def log(conn, incident_id, action):
    conn.execute(db.audit.insert().values(incident_id=incident_id, action=action))


def ingest(conn, activity):
    if conn.scalar(select(db.activities.c.id).where(db.activities.c.event_id == activity.event_id)):
        raise HTTPException(409, 'Duplicate event ID')
    result = score(activity)
    case_id = None
    if result['anomaly_detected'] or result['v2']['review']:
        cases = db.incidents
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
        case_id = conn.scalar(select(cases.c.id).where(
            cases.c.user_id == activity.user_id, cases.c.category == result['threat_type'],
            cases.c.updated >= cutoff, cases.c.status.in_(['Open', 'Investigating'])).order_by(cases.c.id.desc()))
        if case_id:
            conn.execute(cases.update().where(cases.c.id == case_id).values(updated=db.now()))
        else:
            case_id = conn.execute(cases.insert().values(user_id=activity.user_id, status='Open',
                category=result['threat_type'], updated=db.now())).inserted_primary_key[0]
            log(conn, case_id, 'Opened')
    for table, key in [(db.devices, activity.device_id), (db.resources, activity.resource)]:
        conn.execute(table.insert().prefix_with('OR IGNORE').values(id=key))
    data = activity.model_dump(mode='json')
    row_id = conn.execute(db.activities.insert().values(data=data, incident_id=case_id,
        **{key: data[key] for key in ('event_id', 'user_id', 'device_id', 'resource')})).inserted_primary_key[0]
    risk_id = conn.execute(db.risks.insert().values(activity_id=row_id, result=result)).inserted_primary_key[0]
    for reason in result['risk_factors']:
        conn.execute(db.factors.insert().values(risk_id=risk_id, reason=reason))
    return dict(data, **{'incident_id': case_id, 'id': row_id}) | result


def seed(conn):
    for uid, profile in ml.profiles():
        team = profile['department']
        conn.execute(db.departments.insert().prefix_with('OR IGNORE').values(id=team))
        conn.execute(db.users.insert().values(id=uid, department=team,
            role='Administrator' if team == 'IT Administration' else 'Staff'))
        conn.execute(db.profiles.insert().values(user_id=uid, data=profile))
        for device in profile['devices']:
            conn.execute(db.devices.insert().prefix_with('OR IGNORE').values(id=device))
    for index in range(24):
        ingest(conn, ml.scenario(f'EMP_{index+1:03}', 'normal',
            datetime.now(timezone.utc) - timedelta(seconds=20 * (24-index))))


def events(conn, *conditions, limit=None):
    activity = db.activities.c
    query = select(activity.id, activity.data, activity.incident_id, db.risks.c.result).join_from(
        db.activities, db.risks).where(*conditions).order_by(activity.id.desc()).limit(limit)
    return [data | result | dict(id=row_id, incident_id=case_id) for row_id, data, case_id, result in conn.execute(query)]


def latest(conn, column):
    return events(conn, db.activities.c.id.in_(select(func.max(db.activities.c.id)).group_by(column)))


def queue(conn):
    snapshots = {row['incident_id']: row for row in latest(conn, db.activities.c.incident_id)}
    return [dict(row, snapshot=snapshots[row['id']]) for row in conn.execute(
        select(db.incidents).order_by(db.incidents.c.updated.desc())).mappings()]


def graph(rows):
    nodes, edges = {}, {}
    for row in rows:
        def node(kind, label):
            key = f'{kind}:{label}'
            nodes.setdefault(key, dict(id=key, kind=kind, label=label, score=0))
            nodes[key]['score'] = max(nodes[key]['score'], row['risk_score'])
            return key

        def connect(source, target, label, flag=False):
            key = (source, target, label)
            if key not in edges or flag:
                edges[key] = dict(source=source, target=target, label=label, suspicious=flag)

        user = node('Employee', row['user_id'])
        device = node('Device', row['device_id'])
        connect(user, node('Department', row['department']), 'belongs to')
        connect(user, device, 'connected', row['new_device'])
        for peer in row['v2']['historical_device_peers']:
            connect(node('Historical peer', peer), device, 'previously used')
        kind = 'Application' if row['activity_type'] in ('login', 'application_usage') else 'File'
        label = {'login':'logged into', 'file_download':'downloaded'}.get(row['activity_type'], 'accessed')
        connect(device, node(kind, row['resource']), label, bool(row['incident_id']))
        connect(device, node('Server', row['department'] + ' server'), 'connected', row['permission_violation'])
        if row['usb_connected']:
            connect(device, node('Storage', 'External USB'), 'connected', True)
    return dict(nodes=list(nodes.values()), edges=list(edges.values()))
