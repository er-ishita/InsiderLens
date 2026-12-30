import os
from collections import deque
from math import ceil
from pathlib import Path
from secrets import compare_digest
from time import monotonic

from dotenv import dotenv_values
from fastapi import HTTPException
from fastapi.security import HTTPBasic
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .main import app as api, lifespan

DIST = Path(__file__).resolve().parents[1] / 'frontend' / 'dist'
ENV_FILE = Path(__file__).resolve().parents[1] / '.env'
PUBLIC_WRITES_PER_MINUTE = 30


def auth_password():
    local = dotenv_values(ENV_FILE, interpolate=False, encoding='utf-8-sig')
    enabled = os.getenv('INSIDER_AUTH_ENABLED', local.get('INSIDER_AUTH_ENABLED', 'true'))
    enabled = (enabled or '').strip().lower()
    if enabled == 'false':
        return None
    if enabled != 'true':
        raise RuntimeError('INSIDER_AUTH_ENABLED must be true or false.')
    password = os.getenv('INSIDER_PASSWORD', local.get('INSIDER_PASSWORD')) or ''
    if len(password.strip()) < 20 or not password.isascii() or not password.isprintable():
        raise RuntimeError('Set INSIDER_PASSWORD to at least 20 printable ASCII characters.')
    return password


def create_app():
    password = auth_password()
    writes = deque()
    index = DIST / 'index.html'
    if not index.is_file():
        raise RuntimeError('Build the dashboard first: npm --prefix frontend run build')

    async def dashboard(request):
        return FileResponse(index)

    hosted = Starlette(lifespan=lifespan, routes=[
        Route('/', dashboard),
        Mount('/assets', StaticFiles(directory=DIST / 'assets')),
        Mount('/', api),
    ])
    basic = HTTPBasic(auto_error=False)

    async def protect(request, call_next):
        if request.method == 'GET' and request.url.path == '/api/health':
            return await call_next(request)
        request.state.public_demo = password is None
        if password is not None:
            try:
                credentials = await basic(request)
            except HTTPException:
                credentials = None
            if not credentials or credentials.username != 'analyst' or not compare_digest(credentials.password, password):
                return Response(status_code=401, headers={'WWW-Authenticate': 'Basic realm="InsiderLens"'})
        if request.method not in ('GET', 'HEAD'):
            if request.headers.get('X-InsiderLens') != 'dashboard':
                return JSONResponse({'detail':'Dashboard header required.'}, status_code=403)
            if request.state.public_demo:
                now = monotonic()
                while writes and now - writes[0] >= 60:
                    writes.popleft()
                if len(writes) >= PUBLIC_WRITES_PER_MINUTE:
                    retry = ceil(60 - (now - writes[0]))
                    return JSONResponse({'detail':f'Public demo busy. Retry in {retry} seconds.'},
                                        status_code=429, headers={'Retry-After':str(retry)})
                writes.append(now)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    hosted.add_middleware(BaseHTTPMiddleware, dispatch=protect)
    return hosted
