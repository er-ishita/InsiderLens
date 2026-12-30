import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import JSON, Column, ForeignKey, Integer, MetaData, String, Table, create_engine, event

path = Path(__file__).with_name('demo.sqlite')
engine = create_engine(os.getenv('INSIDER_DB', f'sqlite:///{path}'), connect_args={'check_same_thread': False})
schema = MetaData()


@event.listens_for(engine, 'connect')
def foreign_keys(connection, record):
    connection.execute('PRAGMA foreign_keys=ON')


def now():
    return datetime.now(timezone.utc).isoformat()


def entity(name, *fields):
    return Table(name, schema, Column('id', String, primary_key=True), *fields)


def record(name, *fields):
    return Table(name, schema, Column('id', Integer, primary_key=True),
                 Column('created', String, default=now), *fields, sqlite_autoincrement=True)


def link(name, target):
    return Column(name, ForeignKey(target + '.id'), index=True, nullable=False)


departments = entity('departments')
devices = entity('devices')
resources = entity('resources')
users = entity('users', link('department', 'departments'), Column('role', String))
profiles = record('profiles', link('user_id', 'users'), Column('data', JSON))
incidents = record('incidents', link('user_id', 'users'), Column('status', String),
                   Column('updated', String), Column('category', String), Column('decision', String))
activities = record('activities', Column('event_id', String, unique=True), link('user_id', 'users'),
                    link('device_id', 'devices'), link('resource', 'resources'),
                    Column('incident_id', ForeignKey('incidents.id'), index=True), Column('data', JSON))
risks = record('risk_history', link('activity_id', 'activities'), Column('result', JSON))
factors = record('risk_factors', link('risk_id', 'risk_history'), Column('reason', String))
notes = record('notes', link('incident_id', 'incidents'), Column('text', String))
audit = record('audit', link('incident_id', 'incidents'), Column('action', String))
simulations = record('simulations', link('incident_id', 'incidents'), Column('data', JSON), Column('selected', String))
