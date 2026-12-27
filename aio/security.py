"""Who may use the page.

By default only a browser on this computer: compose publishes the port on 127.0.0.1,
and this middleware refuses any request whose Host is not localhost (DNS rebinding)
and any state-changing request whose Origin is another site (CSRF).

To use it from the local network (a NAS), AIO_BIND publishes it there and AIO_PASSWORD
is then asked on every request, whatever the Host. Published without a password, the
page stays closed."""
import base64
import hmac
import os
from urllib.parse import urlsplit

LOCAL_HOSTS = {'localhost', '127.0.0.1', '[::1]', '::1'}
SAFE_METHODS = {'GET', 'HEAD', 'OPTIONS'}


def _hostname(value: str) -> str:
    value = value.strip().lower()
    if value.startswith('['):  # [::1]:8765
        return value.split(']')[0] + ']'
    return value.rsplit(':', 1)[0] if value.count(':') == 1 else value


def is_local_host(host: str) -> bool:
    return _hostname(host) in LOCAL_HOSTS


def is_local_origin(origin: str) -> bool:
    parts = urlsplit(origin.strip().lower())
    return parts.scheme in ('http', 'https') and is_local_host(parts.netloc)


def _has_password(header: str, password: str) -> bool:
    kind, _, value = header.partition(' ')
    try:
        given = base64.b64decode(value, validate=True).partition(b':')[2]   # any user name
    except ValueError:
        return False
    return kind.lower() == 'basic' and hmac.compare_digest(given, password.encode('utf-8'))


class LocalOnly:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] in ('http', 'websocket'):
            refusal = self.refusal(scope)
            if refusal:
                if scope['type'] == 'websocket':
                    await send({'type': 'websocket.close', 'code': 1008})
                    return
                status, body, extra = refusal
                await send({'type': 'http.response.start', 'status': status,
                            'headers': [(b'content-type', b'text/plain; charset=utf-8'), *extra]})
                await send({'type': 'http.response.body', 'body': body.encode('utf-8')})
                return
        await self.app(scope, receive, send)

    @staticmethod
    def refusal(scope):
        """None to let the request through, else (status, text, extra headers)."""
        headers = {k.decode('latin-1'): v.decode('latin-1') for k, v in scope['headers']}
        host, origin = headers.get('host', ''), headers.get('origin')
        changes = scope['type'] == 'websocket' or scope.get('method') not in SAFE_METHODS
        if scope.get('path') == '/health' and not changes and is_local_host(host):
            return None                                    # the container's own health check
        password = os.environ.get('AIO_PASSWORD', '')
        if password:
            if not _has_password(headers.get('authorization', ''), password):
                return (401, 'Se necesita la contraseña / Password required',
                        [(b'www-authenticate', b'Basic realm="elvigilante", charset="UTF-8"')])
            if changes and origin is not None and urlsplit(origin).netloc.lower() != host.lower():
                return 403, 'Forbidden: another site', []
            return None
        if os.environ.get('AIO_BIND', '') not in ('', '127.0.0.1'):
            return 403, 'Falta la contraseña (AIO_PASSWORD) / Set a password first (AIO_PASSWORD)', []
        if not is_local_host(host) or (changes and origin is not None and not is_local_origin(origin)):
            return 403, 'Forbidden: local use only', []
        return None
