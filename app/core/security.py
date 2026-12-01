from collections import defaultdict, deque
from threading import Lock
from time import monotonic
from urllib.parse import urlparse
import secrets
from fastapi import HTTPException, Request
from app.core.config import get_settings

_calls = defaultdict(deque)
_lock = Lock()


def manager(request: Request):
    settings = get_settings()
    return request.session.get('manager', False) or (settings.app_env != 'production' and not settings.admin_password)


def rate_limit(request, group, limit, seconds=60):
    key = (request.client.host if request.client else 'local', group)
    now = monotonic()
    with _lock:
        if len(_calls) > 2000:
            for old_key in list(_calls):
                if not _calls[old_key] or now - _calls[old_key][-1] > 3600:
                    _calls.pop(old_key, None)
        q = _calls[key]
        while q and now - q[0] > seconds:
            q.popleft()
        if len(q) >= limit:
            raise HTTPException(429, 'Too many requests. Please wait before trying again.')
        q.append(now)


def csrf(request: Request):
    expected = request.session.get('csrf', '')
    actual = request.headers.get('x-csrf-token', '')
    if not expected or not secrets.compare_digest(expected, actual):
        raise HTTPException(403, 'Refresh the page and retry (CSRF token missing or invalid)')
    origin = request.headers.get('origin')
    if origin and urlparse(origin).netloc != request.url.netloc:
        raise HTTPException(403, 'Cross-origin writes are not allowed')


def require_write(request: Request):
    csrf(request)
    if not manager(request):
        raise HTTPException(401, 'Manager login is required to change data')
    rate_limit(request, 'writes', 120)
