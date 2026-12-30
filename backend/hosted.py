import os
from pathlib import Path
from secrets import compare_digest

from fastapi import HTTPException
from fastapi.security import HTTPBasic
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import FileResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .main import app as api, lifespan

DIST = Path(__file__).resolve().parents[1] / 'frontend' / 'dist'


def create_app():
    password = os.getenv('INSIDER_PASSWORD', '')
    if len(password.strip()) < 20 or not password.isascii() or not password.isprintable():
        raise RuntimeError('Set INSIDER_PASSWORD to at least 20 printable ASCII characters.')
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
        try:
            credentials = await basic(request)
        except HTTPException:
            credentials = None
        if not credentials or credentials.username != 'analyst' or not compare_digest(credentials.password, password):
            return Response(status_code=401, headers={'WWW-Authenticate': 'Basic realm="InsiderLens"'})
        if request.method not in ('GET', 'HEAD') and request.headers.get('X-InsiderLens') != 'dashboard':
            return Response(status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    hosted.add_middleware(BaseHTTPMiddleware, dispatch=protect)
    return hosted
