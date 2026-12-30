import asyncio
import random
from contextlib import asynccontextmanager, contextmanager, suppress
from threading import Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from . import database as db, ml_adapter as ml, service, simulator

state = dict(running=False, speed=1)
mutex = Lock()


@contextmanager
def transaction():
    with mutex, db.engine.begin() as conn:
        yield conn


def tick():
    with transaction() as conn:
        if state['running']:
            service.ingest(conn, ml.scenario(random.choice(list(ml.train()[0])), 'normal'))


async def replay():
    while True:
        await asyncio.sleep(3 / state['speed'])
        if state['running']:
            await asyncio.to_thread(tick)


@asynccontextmanager
async def lifespan(app):
    db.schema.create_all(db.engine)
    with transaction() as conn:
        ml.load()
        ml.train()
        if not conn.scalar(select(db.users.c.id)):
            service.seed(conn)
    task = asyncio.create_task(replay())
    try:
        yield
    finally:
        state['running'] = False
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title='InsiderLens · Synthetic SOC', lifespan=lifespan)


class Trigger(BaseModel):
    user_id: str = 'EMP_042'
    scenario: Literal['normal', 'midnight', 'compromise', 'exfiltration', 'backup']


class Status(BaseModel):
    status: Literal['Open', 'Investigating', 'Reviewed', 'False positive', 'Resolved']


class Note(BaseModel):
    text: str = Field(min_length=1, max_length=2000, pattern=r'\S')


class Choice(BaseModel):
    index: int = Field(ge=0, le=3)


@app.get('/api/health')
def health():
    return {'status': 'ok'}


@app.get('/api/ml/status')
def model():
    return dict(engine='V1 + V2', mock=False, threshold=ml.load()[1])


@app.get('/api/scenario/status')
def status():
    return state.copy()


@app.post('/api/scenario/start')
def start(speed: int = Query(1, ge=1, le=6)):
    with mutex:
        state.update(running=True, speed=speed)
        return status()


@app.post('/api/scenario/pause')
def pause():
    with mutex:
        state.update(running=False)
        return status()


@app.post('/api/scenario/reset')
def reset(request: Request):
    if getattr(request.state, 'public_demo', False):
        raise HTTPException(403, 'Reset is disabled in the public demo.')
    with transaction() as conn:
        state.update(running=False, speed=1)
        for table in reversed(db.schema.sorted_tables):
            conn.execute(table.delete())
        service.seed(conn)
        return status()


@app.post('/api/scenario/trigger')
def trigger(body: Trigger):
    with transaction() as conn:
        service.get(conn, db.users, body.user_id)
        return service.ingest(conn, ml.scenario(body.user_id, body.scenario))


@app.post('/api/analyze')
def analyze(body: ml.Activity):
    return service.score(body)


@app.post('/api/activities')
def ingest(body: ml.Activity):
    with transaction() as conn:
        return service.ingest(conn, body)


@app.get('/api/activities')
def activities(limit: int = Query(200, ge=1, le=1000)):
    with db.engine.connect() as conn:
        return service.events(conn, limit=limit)


@app.get('/api/users')
def users():
    with db.engine.connect() as conn:
        return conn.execute(select(db.users)).mappings().all()


@app.get('/api/users/{user_id}')
def user(user_id: str):
    with db.engine.connect() as conn:
        return service.get(conn, db.users, user_id)


@app.get('/api/users/{user_id}/profile')
def profile(user_id: str):
    with db.engine.connect() as conn:
        return service.get(conn, db.users, user_id) | conn.scalar(select(db.profiles.c.data).where(db.profiles.c.user_id == user_id))


@app.get('/api/users/{user_id}/risk-history')
def history(user_id: str):
    with db.engine.connect() as conn:
        service.get(conn, db.users, user_id)
        return service.events(conn, db.activities.c.user_id == user_id)


@app.get('/api/incidents')
def incidents():
    with db.engine.connect() as conn:
        return service.queue(conn)


@app.get('/api/incidents/{incident_id}')
def incident(incident_id: int):
    with db.engine.connect() as conn:
        result = service.get(conn, db.incidents, incident_id)
        result['events'] = service.events(conn, db.activities.c.incident_id == incident_id)
        for table in (db.notes, db.audit, db.simulations):
            result[table.name] = conn.execute(select(table).where(table.c.incident_id == incident_id)
                .order_by(table.c.id.desc())).mappings().all()
        return result


@app.patch('/api/incidents/{incident_id}')
def update(incident_id: int, body: Status):
    with transaction() as conn:
        service.get(conn, db.incidents, incident_id)
        conn.execute(db.incidents.update().where(db.incidents.c.id == incident_id).values(status=body.status))
        service.log(conn, incident_id, body.status)
        return body


@app.post('/api/incidents/{incident_id}/notes')
def note(incident_id: int, body: Note):
    with transaction() as conn:
        service.get(conn, db.incidents, incident_id)
        conn.execute(db.notes.insert().values(incident_id=incident_id, text=body.text.strip()))
        service.log(conn, incident_id, 'Note added')
        return body


@app.get('/api/graph')
def graph():
    with db.engine.connect() as conn:
        return service.graph(service.events(conn))


@app.get('/api/graph/{user_id}')
def network(user_id: str, incident_id: int | None = None):
    with db.engine.connect() as conn:
        service.get(conn, db.users, user_id)
        filters = [db.activities.c.user_id == user_id]
        if incident_id is not None:
            filters.append(db.activities.c.incident_id == incident_id)
        return service.graph(service.events(conn, *filters))


@app.post('/api/simulate')
def simulate(body: simulator.Simulation):
    with transaction() as conn:
        service.get(conn, db.incidents, body.incident_id)
        snapshot = service.events(conn, db.activities.c.incident_id == body.incident_id, limit=1)[0]
        data = simulator.project(snapshot, body)
        key = conn.execute(db.simulations.insert().values(incident_id=body.incident_id, data=data)).inserted_primary_key[0]
        service.log(conn, body.incident_id, f'Simulated futures #{key}')
        return service.get(conn, db.simulations, key)


@app.get('/api/simulations/{simulation_id}')
def simulation(simulation_id: int):
    with db.engine.connect() as conn:
        return service.get(conn, db.simulations, simulation_id)


@app.post('/api/simulations/{simulation_id}/select')
def choose(simulation_id: int, body: Choice):
    with transaction() as conn:
        run = service.get(conn, db.simulations, simulation_id)
        if run['selected']:
            raise HTTPException(409, 'Decision already recorded')
        name = run['data']['outcomes'][body.index]['name']
        conn.execute(db.simulations.update().where(db.simulations.c.id == simulation_id).values(selected=name))
        conn.execute(db.incidents.update().where(db.incidents.c.id == run['incident_id']).values(decision=name))
        service.log(conn, run['incident_id'], f'Simulated #{simulation_id}: {name}')
        return service.get(conn, db.simulations, simulation_id)


@app.get('/api/dashboard')
def dashboard(request: Request):
    with db.engine.connect() as conn:
        latest = service.latest(conn, db.activities.c.user_id)
        cases = service.queue(conn)
        roster = conn.execute(select(db.users)).mappings().all()
        stats = dict(employees=len(roster), active=len(latest), incidents=len(cases),
            critical=sum(case['snapshot']['risk_score'] >= 80 and case['status'] in ('Open', 'Investigating') for case in cases),
            high=sum(row['risk_score'] >= 60 for row in latest),
            average=round(sum(row['risk_score'] for row in latest) / max(1, len(latest)), 1))
        return dict(public_demo=getattr(request.state, 'public_demo', False),
                    statistics=stats, users=roster, incidents=cases, latest=latest,
                    activities=service.events(conn, limit=200), scenario=status(), ml=model())


@app.get('/api/dashboard/statistics')
def statistics(request: Request):
    return dashboard(request)['statistics']
