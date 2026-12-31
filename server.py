"""Local single-machine review desk. Start with python server.py."""
import stream
import hashlib, json, secrets, sqlite3, sys, time, webbrowser
from contextlib import contextmanager
from pathlib import Path
from threading import Timer, BoundedSemaphore
from typing import Literal
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, SecretStr
import uvicorn

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT/'private'
TTL = 8*3600
app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1'])
slots = BoundedSemaphore(2)

@contextmanager
def store(write=False):
    db = sqlite3.connect(PRIVATE/'access.db',timeout=12)
    db.row_factory = sqlite3.Row
    try:
        with db:
            if write:
                db.execute('BEGIN IMMEDIATE')
            yield db
    finally:
        db.close()

def derive(password,salt):
    with slots:
        return hashlib.scrypt(password.encode(), salt=salt, n=2**15,r=8,p=3,maxmem=64*1024**2)

def audit(db,actor,action,target):
    db.execute('INSERT INTO history VALUES(datetime("now"),?,?,?)',(actor,action,target))

def setup(reset=False):
    PRIVATE.mkdir(mode=0o700,exist_ok=True)
    issued={}
    with store(True) as db:
        db.executescript(stream.SCHEMA)
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY,salt BLOB,digest BLOB,role TEXT,active INTEGER);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,name TEXT,expires INTEGER);
        CREATE TABLE IF NOT EXISTS reviews(event TEXT PRIMARY KEY,state TEXT,version INTEGER,author TEXT);
        CREATE TABLE IF NOT EXISTS history(at TEXT,actor TEXT,action TEXT,target TEXT);
        CREATE TABLE IF NOT EXISTS attempts(at INTEGER);
        """)
        db.execute('BEGIN IMMEDIATE')
        if reset or not db.execute('SELECT 1 FROM users').fetchone():
            db.execute('DELETE FROM sessions')
            db.execute('DELETE FROM attempts')
            for name in ['admin','analyst','viewer']:
                issued[name]=secrets.token_urlsafe(14)
                salt=secrets.token_bytes(16)
                db.execute('INSERT OR REPLACE INTO users VALUES(?,?,?,?,1)',
                           (name,salt,derive(issued[name],salt),name))
            audit(db,'local','initialize' if not reset else 'reset accounts','all')
    return issued

@app.middleware('http')
async def protect(request:Request, call_next):
    if request.method!='GET' and (request.headers.get('x-marketshield')!='1' or
            request.headers.get('origin',str(request.base_url).rstrip('/'))!=str(request.base_url).rstrip('/')):

        return JSONResponse({'detail':'Invalid request origin or client header'},403)
    response=await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
        'Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"})
    return response

def token(req):
    return hashlib.sha256(req.cookies.get('ms_session','').encode()).hexdigest()

def user(db,req,roles=None):
    u=db.execute('SELECT name,role FROM sessions JOIN users USING(name) WHERE token=? AND expires>? AND active=1',
                 (token(req),time.time())).fetchone()
    if not u:
        raise HTTPException(401,'Sign in again')
    if roles and u['role'] not in roles:
        raise HTTPException(403,'Permission denied')
    return dict(u)

class Login(BaseModel):
    name:str=Field(max_length=32)
    password:SecretStr=Field(max_length=128)

from fastapi.exceptions import RequestValidationError
@app.exception_handler(RequestValidationError)
async def invalid(req,exc):
    return JSONResponse({'detail':'Invalid input'},422)

@app.post('/api/login')
def login(body:Login,request:Request,response:Response):
    now=int(time.time())
    with store(True) as db:
        db.execute('DELETE FROM attempts WHERE at<=?',(now-60,))
        if db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]>=12:
            raise HTTPException(429,'Too many attempts. Wait one minute.')
        db.execute('INSERT INTO attempts VALUES(?)',(now,))
        u=db.execute('SELECT * FROM users WHERE name=?',(body.name,)).fetchone()
        candidate=derive(body.password.get_secret_value(),u['salt'] if u else bytes(16))
        if not u or not secrets.compare_digest(candidate,u['digest']) or not u['active']:
            audit(db,'guest','failed login','account')
            return JSONResponse({'detail':'Invalid credentials or inactive account'},401)
        db.execute('DELETE FROM attempts WHERE rowid=last_insert_rowid()')
        db.execute('DELETE FROM sessions WHERE expires<=? OR token=?',(now,token(request)))
        raw=secrets.token_urlsafe(32)
        db.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(raw.encode()).hexdigest(),body.name,now+TTL))
        audit(db,body.name,'signed in','session')
    response.set_cookie('ms_session',raw,httponly=True,samesite='strict',max_age=TTL)
    return {'ok':True}

@app.post('/api/logout')
def logout(request:Request,response:Response):
    with store(True) as db:
        db.execute('DELETE FROM sessions WHERE token=?',(token(request),))
    response.delete_cookie('ms_session')
    return {'ok':True}

@app.get('/',response_class=HTMLResponse)
def page(request:Request):
    with store() as db:
        try:
            user(db,request)
        except HTTPException:
            return (ROOT/'login.html').read_text(encoding='utf8')
    return (ROOT/'dashboard.html').read_text(encoding='utf8')

def dataset():
    db=sqlite3.connect((ROOT/'data/review.db').as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    try:
        return [dict(r) for r in db.execute('SELECT * FROM events ORDER BY rowid')]
    finally:
        db.close()

EVENTS=dataset()
IDS={r['event'] for r in EVENTS}
MODEL=json.loads((ROOT/'model.json').read_text())

@app.get('/api/dashboard')
def dashboard(request:Request):
    with store() as db:
        me=user(db,request)
        return dict(me=me,model=MODEL,events=EVENTS,reviews=[dict(r) for r in db.execute('SELECT * FROM reviews')])

class Review(BaseModel):
    state:Literal['Open','Escalated','Cleared']
    version:int=Field(ge=0)

@app.put('/api/reviews/{event}')
def review(event:str,body:Review,request:Request):
    with store(True) as db:
        me=user(db,request,('admin','analyst'))
        if event not in IDS:
            raise HTTPException(404,'Unknown event')
        old=db.execute('SELECT version FROM reviews WHERE event=?',(event,)).fetchone()
        if body.version!=(old[0] if old else 0):
            raise HTTPException(409,'Another reviewer updated this event. Reload before deciding.')
        db.execute('INSERT OR REPLACE INTO reviews VALUES(?,?,?,?)',(event,body.state,body.version+1,me['name']))
        audit(db,me['name'],body.state,event)
        return dict(version=body.version+1)

@app.get('/api/admin')
def admin(request:Request):
    with store() as db:
        user(db,request,('admin',))
        return dict(users=[dict(r) for r in db.execute('SELECT name,role,active FROM users')],
                    history=[dict(r) for r in db.execute('SELECT * FROM history ORDER BY rowid DESC LIMIT 100')])

class Access(BaseModel):
    role:Literal['analyst','viewer']
    active:bool

@app.put('/api/users/{name}')
def access(name:str,body:Access,request:Request):
    with store(True) as db:
        me=user(db,request,('admin',))
        if name not in ('analyst','viewer'):
            raise HTTPException(400,'Choose a non-admin demo account')
        db.execute('UPDATE users SET role=?,active=? WHERE name=?',(body.role,body.active,name))
        db.execute('DELETE FROM sessions WHERE name=?',(name,))
        audit(db,me['name'],body.role+(' enabled' if body.active else ' disabled'),name)
        return {'ok':True}

@app.get('/healthz')
def health():
    with store() as db:
        db.execute('SELECT remaining FROM control').fetchone()
    return {'status':'ok'}

stream.install(app,store,user,audit,EVENTS,MODEL)

if __name__=='__main__':
    passwords=setup('--reset' in sys.argv)
    container='--container' in sys.argv
    if container:
        print('For first access run docker compose exec marketshield python accounts.py --reset')
    elif passwords:
        print('Save these local demo credentials privately. Shown only at setup or reset.')
        for name,password in passwords.items():
            print(f'{name:10} {password}')
    print('Open http://127.0.0.1:8000 or press Ctrl+C to stop.',flush=True)
    if '--open' in sys.argv:
        Timer(1.8,webbrowser.open,args=['http://127.0.0.1:8000']).start()
    # Compose publishes the container port only on host loopback.
    bind='0.0.0.0' if container else '127.0.0.1'  # nosec B104
    uvicorn.run(app,host=bind,port=8000,proxy_headers=False)
