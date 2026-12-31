from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi.testclient import TestClient
import server

def run_test():
    passwords=server.setup()
    def client():
        return TestClient(server.app,base_url='http://127.0.0.1',headers={'X-MarketShield':'1'})
    def login(c,name):
        return c.post('/api/login',json=dict(name=name,password=passwords[name]))
    a,b,c=client(),client(),client()
    assert a.get('/api/dashboard').status_code==401
    assert a.get('/private/access.db').status_code==404
    assert a.post('/api/login',json=dict(name='admin',password='wrong')).status_code==401
    assert a.post('/api/login',headers={'X-MarketShield':'0'}).status_code==403
    for conn,name in zip((a,b,c),('admin','analyst','viewer')):
        assert login(conn,name).status_code==200
        assert conn.get('/api/dashboard').json()['me']['role']==name
    control='/api/soc/control'
    start=dict(action='Start',pace=1)
    assert client().get('/api/soc').status_code==401
    assert c.post(control,json=start).status_code==403
    assert b.post(control,json=start).status_code==200
    assert a.post(control,json=start).status_code==409
    assert a.post(control,json={'action':'Pause'}).status_code==200
    assert c.get('/api/soc').json()['counts']['Open']==1
    inc='/api/incidents/1'
    step=dict(state='Escalated',version=0)
    assert c.put(inc,json=step).status_code==403
    assert b.put(inc,json=step).status_code==200
    assert a.put(inc,json=step).status_code==409
    assert a.put(inc,json=dict(state='Acknowledged',version=1)).status_code==400
    assert a.put(inc,json=dict(state='Resolved',version=1,note='Demo verified')).status_code==200
    assert client().get(inc+'?download=true').status_code==401
    assert 'Demo verified' in c.get(inc+'?download=true').text
    assert server.setup()=={}
    assert c.get('/api/incidents').json()[0]['state']=='Resolved'
    for row in server.EVENTS:
        assert abs(server.stream.score(row,server.MODEL)-row['score']*100)<1e-8
    url='/api/reviews/MS-14001'
    body=dict(state='Cleared',version=0)
    assert c.put(url,json=body).status_code==403
    assert b.get('/api/admin').status_code==403
    assert b.put('/api/users/viewer',json=dict(active=False,role='viewer')).status_code==403
    assert b.put(url,json=body).status_code==200
    assert a.put(url,json=body).status_code==409
    assert a.put(url,json=dict(state='Open',version=1)).status_code==200
    assert c.get('/api/dashboard').json()['reviews'][0]['version']==2
    assert a.put('/api/users/analyst',json=dict(active=False,role='viewer')).status_code==200
    assert b.get('/api/dashboard').status_code==401
    assert login(b,'analyst').status_code==401
    assert a.put('/api/users/analyst',json=dict(active=True,role='viewer')).status_code==200
    assert login(b,'analyst').status_code==200
    assert b.put(url,json=body).status_code==403
    assert a.get('/api/admin').json()['history']
    cookie=a.cookies.get('ms_session')
    a.post('/api/logout')
    assert a.get('/api/admin',headers={'cookie':'ms_session='+cookie}).status_code==401
    with server.store(True) as db:
        db.execute('UPDATE sessions SET expires=0')
    assert c.get('/api/dashboard').status_code==401
    print('API tests passed')

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        server.PRIVATE=Path(tmp)
        run_test()
