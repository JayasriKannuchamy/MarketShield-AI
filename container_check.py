"""Run only inside the disposable CI container. No password output."""
import http.cookiejar
import json
import os
import urllib.request
import urllib.error
import server

if os.getuid()!=10001 or os.environ.get('MS_DISPOSABLE')!='yes':
    raise SystemExit('Requires a disposable CI container.')
base='http://127.0.0.1:8000'
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def call(path,body=None):
    req=urllib.request.Request(base+path,data=json.dumps(body).encode() if body else None,
                               headers={'Content-Type':'application/json','X-MarketShield':'1','Origin':base})
    with client.open(req,timeout=10) as res:
        return json.load(res)
assert call('/healthz')=={'status':'ok'}
try:
    call('/api/dashboard')
except urllib.error.HTTPError as err:
    assert err.code==401
else:
    raise AssertionError('Anonymous access')
assert not os.access('/app/server.py',os.W_OK)
assert os.access('/app/private',os.W_OK)
creds=server.setup(reset=True)
call('/api/login',dict(name='analyst',password=creds['analyst']))
assert len(call('/api/dashboard')['events'])==2000
call('/api/soc/control',dict(action='Start'))
assert call('/api/soc')['alerts']
call('/api/soc/control',dict(action='Pause'))
call('/api/logout',{'end':True})
print('Container smoke tests passed')
