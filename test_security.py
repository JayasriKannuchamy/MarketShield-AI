"""Regression checks on a disposable local FastAPI test database."""
from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
import server

def check():
    creds=server.setup()
    base='http://127.0.0.1:8000'
    c=TestClient(server.app,base_url=base,headers={'X-MarketShield':'1','Origin':base})
    assert c.get('/healthz').json()=={'status':'ok'}
    assert c.get('/',headers={'host':'invalid.example'}).status_code==400
    for path in ('/api/dashboard','/api/admin','/api/incidents','/api/soc','/api/soc/live'):
        assert c.get(path).status_code==401
    for path in ('/server.py','/private/access.db','/data/review.db','/openapi.json'):
        assert c.get(path).status_code==404
    login={'name':'viewer','password':creds['viewer']}
    assert c.post('/api/login',json=login,headers={'Origin':'https://other.example'}).status_code==403
    r=c.post('/api/login',json=login)
    assert r.status_code==200
    cookie=r.headers['set-cookie'].lower()
    assert 'httponly' in cookie and 'samesite=strict' in cookie
    r=c.get('/api/dashboard')
    assert r.headers['cache-control']=='no-store' and r.headers['x-content-type-options']=='nosniff'
    assert "frame-ancestors 'none'" in r.headers['content-security-policy']
    assert r.json()['me']=={'name':'viewer','role':'viewer'}
    assert login['password'] not in r.text
    assert c.post('/api/soc/control',json={'action':'Start'}).status_code==403
    with server.store() as db:
        u=db.execute("SELECT * FROM users WHERE name='viewer'").fetchone()
        assert u['digest']==server.derive(creds['viewer'],u['salt'])
        assert db.execute('SELECT token FROM sessions').fetchone()[0]!=c.cookies['ms_session']
        assert db.execute('SELECT count(distinct salt) FROM users').fetchone()[0]==3
    c.post('/api/logout')
    assert c.get('/api/soc').status_code==401
    with server.store(True) as db:
        db.executemany('INSERT INTO attempts VALUES(?)',[(int(server.time.time()),)]*12)
    assert c.post('/api/login',json=login).status_code==429
    print('Security regression tests passed')

if __name__=='__main__':
    with TemporaryDirectory() as folder:
        server.PRIVATE=Path(folder)
        check()
