def test_localhost_host_is_allowed(client):
    r = client.get('/health', headers={'Host': 'localhost:8765'})
    assert r.status_code == 200
    assert r.json() == {'ok': True}


def test_loopback_ip_host_is_allowed(client):
    assert client.get('/health', headers={'Host': '127.0.0.1:8765'}).status_code == 200


def test_foreign_host_is_rejected(client):
    # DNS rebinding: a page on evil.com resolved to 127.0.0.1 still sends Host: evil.com
    assert client.get('/health', headers={'Host': 'evil.com'}).status_code == 403


def test_lookalike_host_is_rejected(client):
    assert client.get('/health', headers={'Host': 'localhost.evil.com'}).status_code == 403


def test_post_from_foreign_origin_is_rejected(client):
    r = client.post('/health', headers={'Host': 'localhost:8765', 'Origin': 'http://evil.com'})
    assert r.status_code == 403


def test_post_from_null_origin_is_rejected(client):
    r = client.post('/health', headers={'Host': 'localhost:8765', 'Origin': 'null'})
    assert r.status_code == 403


def test_post_without_origin_is_allowed(client):
    r = client.post('/health', headers={'Host': '127.0.0.1'})
    assert r.status_code != 403


def test_post_from_local_origin_is_allowed(client):
    r = client.post('/health', headers={'Host': 'localhost:8765', 'Origin': 'http://localhost:8765'})
    assert r.status_code != 403


# -- opened to the local network: AIO_PASSWORD ------------------------------------------------

def lan_client(monkeypatch, password='clave-de-prueba', bind='192.168.0.10'):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from aio.security import LocalOnly
    app = FastAPI()
    app.add_middleware(LocalOnly)

    @app.api_route('/health', methods=['GET'])
    def health():
        return {}

    @app.api_route('/page', methods=['GET', 'POST'])
    def page():
        return {}

    monkeypatch.setenv('AIO_PASSWORD', password)
    monkeypatch.setenv('AIO_BIND', bind)
    return TestClient(app)


NAS = {'Host': '192.168.0.10:8765'}


def test_lan_needs_the_password(monkeypatch):
    c = lan_client(monkeypatch)
    r = c.get('/page', headers=NAS)
    assert r.status_code == 401 and r.headers['www-authenticate'].startswith('Basic')
    assert c.get('/page', headers=NAS, auth=('yo', 'otra')).status_code == 401
    assert c.get('/page', headers=NAS, auth=('yo', 'clave-de-prueba')).status_code == 200


def test_a_local_host_name_does_not_skip_the_password(monkeypatch):
    # anyone on the network can write "Host: localhost"
    assert lan_client(monkeypatch).get('/page', headers={'Host': 'localhost'}).status_code == 401


def test_lan_post_must_come_from_the_same_page(monkeypatch):
    c, auth = lan_client(monkeypatch), ('yo', 'clave-de-prueba')
    same = dict(NAS, Origin='http://192.168.0.10:8765')
    assert c.post('/page', headers=same, auth=auth).status_code == 200
    assert c.post('/page', headers=dict(NAS, Origin='http://evil.com'), auth=auth).status_code == 403


def test_published_without_a_password_is_closed(monkeypatch):
    c = lan_client(monkeypatch, password='')
    assert c.get('/page', headers={'Host': 'localhost'}).status_code == 403
    assert c.get('/health', headers={'Host': 'localhost'}).status_code == 200


def test_health_needs_no_password(monkeypatch):
    assert lan_client(monkeypatch).get('/health', headers={'Host': 'localhost'}).status_code == 200
