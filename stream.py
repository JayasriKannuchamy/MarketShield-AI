"""Shared synthetic replay, incident lifecycle and generated reports."""
import asyncio
import json
import math
import time
from contextlib import asynccontextmanager, suppress
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, Request
from fastapi.responses import StreamingResponse, PlainTextResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

SCHEMA = """
CREATE TABLE IF NOT EXISTS control(id INTEGER PRIMARY KEY, remaining INTEGER, pace INTEGER, due REAL);
INSERT OR IGNORE INTO control VALUES(1,0,2,0);
CREATE TABLE IF NOT EXISTS feed(id INTEGER PRIMARY KEY, payload TEXT, risk REAL);
CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY, state TEXT, version INTEGER, report TEXT);
CREATE TABLE IF NOT EXISTS timeline(id INTEGER, at TEXT, actor TEXT, action TEXT);
CREATE INDEX IF NOT EXISTS incident_steps ON timeline(id);
"""
def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')

def score(r,model):
    inputs=[math.log(r['jpy']/r['usual']),r['device'],r['region'],r['reset'],r['failures']]
    z=model['bias']+sum(w*x for w,x in zip(model['weights'],inputs))
    return 100/(1+math.exp(-z))

def render(db,i):
    rec=db.execute('SELECT * FROM feed JOIN incidents USING(id) WHERE id=?',(i,)).fetchone()
    event=json.loads(rec['payload'])
    steps=[dict(r) for r in db.execute('SELECT at,actor,action FROM timeline WHERE id=? ORDER BY rowid',(i,))]
    report=[
        f"MarketShield AI | Incident INC-{i} | Simulated purchase",
        f"Updated {steps[-1]['at']} UTC | Status: {rec['state']} | Version: {rec['version']}",
        f"Transaction TX-{i} | Source {event['event']} | Account {event['account']}",
        f"Risk {rec['risk']:.2f}/100 | {event['severity']} | Alert threshold 50/100",
        f"Purchase ¥{event['jpy']:,} | Usually ¥{event['usual']:,}",
        f"Unfamiliar device: {'Yes' if event['device'] else 'No'} | New region: {'Yes' if event['region'] else 'No'}",
        f"Password reset within 24h: {'Yes' if event['reset'] else 'No'} | Failed sign-ins: {event['failures']}",
        "", "Timeline (UTC)"]
    report.extend(f"{s['at']} | {s['actor']} | {s['action']}" for s in steps)
    report+=['',{'Open':'Compare the purchase with the usual amount and check recent sign-ins.','Acknowledged':'Check whether the device and region changes fit the account history.',
                  'Escalated':'Ask a second analyst to review the evidence before taking action.','Resolved':'No pending action. Reopen if needed.'}[rec['state']],
             'Simulated risk is not proof of fraud. No real accounts were affected.']
    db.execute('UPDATE incidents SET report=? WHERE id=?',('\n'.join(report),i))

class Control(BaseModel):
    action:Literal['Start','Pause']
    pace:Literal[1,2,5]=2

class Decision(BaseModel):
    state:Literal['Acknowledged','Escalated','Resolved','Open']
    version:int=Field(ge=0)
    note:str=Field(default='',max_length=240)

NEXT={'Open':['Acknowledged','Escalated','Resolved'],'Acknowledged':['Escalated','Resolved'],
      'Escalated':['Resolved'],'Resolved':['Open']}

def install(app,store,user,audit,events,model):
    hot=[r for r in events if r['score']>=.8]
    roles=('admin','analyst')

    def emit(db):
        i=db.execute('SELECT COALESCE(MAX(id),0)+1 FROM feed').fetchone()[0]
        # Scripted high-risk example every tenth event, including the first.
        src=hot[(i//10)%len(hot)] if i%10==1 else events[(i*137)%len(events)]
        r={k:src[k] for k in ('event','account','jpy','usual','device','region','reset','failures')}
        risk=score(r,model)
        r.update(at=now(),severity='High' if risk>=80 else 'Elevated' if risk>=50 else 'Routine')
        db.execute('INSERT INTO feed VALUES(?,?,?)',(i,json.dumps(r),risk))
        if risk>=50:
            db.execute("INSERT INTO incidents VALUES(?,'Open',0,'')",(i,))
            db.executemany('INSERT INTO timeline VALUES(?,?,?,?)',
                           [(i,r['at'],'system',s) for s in ('Transaction received',f'Model scored {risk:.2f}/100',r['severity']+' alert opened')])
            render(db,i)

    def tick():
        with store() as db:
            c=db.execute('SELECT * FROM control').fetchone()
            if not c['remaining'] or c['due']>time.time():
                return
        with store(True) as db:
            c=db.execute('SELECT * FROM control').fetchone()
            if c['remaining'] and c['due']<=time.time():
                emit(db)
                db.execute('UPDATE control SET remaining=remaining-1,due=?',(time.time()+c['pace'],))
                if c['remaining']==1:
                    audit(db,'system','replay complete','SOC')

    async def worker():
        while True:
            try:
                await run_in_threadpool(tick)
            except Exception:
                import logging
                logging.exception('Replay tick failed')
                await asyncio.sleep(2)
            await asyncio.sleep(.2)

    @asynccontextmanager
    async def lifespan(_):
        with store(True) as db:
            db.execute('UPDATE control SET remaining=0')
        task=asyncio.create_task(worker())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    app.router.lifespan_context=lifespan

    @app.post('/api/soc/control')
    def control(body:Control,request:Request):
        with store(True) as db:
            actor=user(db,request,roles)['name']
            if body.action=='Start':
                if db.execute('SELECT remaining FROM control').fetchone()[0]:
                    raise HTTPException(409,'Replay already running')
                emit(db)
                db.execute('UPDATE control SET remaining=99,pace=?,due=?',(body.pace,time.time()+body.pace))
            else:
                db.execute('UPDATE control SET remaining=0')
            audit(db,actor,body.action,'SOC')
        return {'ok':True}

    def snapshot(request):
        with store() as db:
            db.execute('BEGIN')
            user(db,request)
            c=db.execute('SELECT * FROM control').fetchone()
            rows=[dict(id=r['id'],score=r['risk'],**json.loads(r['payload'])) for r in db.execute('SELECT * FROM feed ORDER BY id DESC LIMIT 30')]
            alerts=[dict(id=r['id'],score=r['risk'],state=r['state'],version=r['version'],**json.loads(r['payload']))
                    for r in db.execute("SELECT id,risk,state,version,payload FROM incidents JOIN feed USING(id) ORDER BY state='Resolved', id DESC LIMIT 100")]
            counts=dict(db.execute('SELECT state,count(*) FROM incidents GROUP BY state'))
            return dict(total=rows[0]['id'] if rows else 0,rows=rows,alerts=alerts,counts=counts,
                        remaining=c['remaining'],pace=c['pace'])

    @app.get('/api/soc')
    def status(request:Request):
        return snapshot(request)

    @app.get('/api/soc/live')
    async def live(request:Request):
        await run_in_threadpool(snapshot,request)
        async def stream():
            last=None
            while not await request.is_disconnected():
                try:
                    current=json.dumps(await run_in_threadpool(snapshot,request))
                except HTTPException:
                    yield 'event: expired\ndata: {}\n\n'
                    break
                if current!=last:
                    yield 'data: '+current+'\n\n'
                    last=current
                else:
                    yield ': heartbeat\n\n'
                await asyncio.sleep(.8)
        return StreamingResponse(stream(),media_type='text/event-stream',headers={'X-Accel-Buffering':'no'})

    @app.get('/api/incidents')
    def archive(request:Request,offset:int=0):
        with store() as db:
            user(db,request)
            if offset<0 or offset>10**9:
                raise HTTPException(400,'Invalid offset')
            return [dict(r) for r in db.execute('SELECT id,state,risk FROM incidents JOIN feed USING(id) ORDER BY id DESC LIMIT 51 OFFSET ?',(offset,))]

    @app.get('/api/incidents/{i}')
    def detail(i:int,request:Request,download:bool=False):
        with store() as db:
            user(db,request)
            r=db.execute('SELECT * FROM incidents JOIN feed USING(id) WHERE id=?',(i,)).fetchone()
            if not r:
                raise HTTPException(404,'Unknown incident')
            if download:
                return PlainTextResponse(r['report'],headers={'Content-Disposition':f'attachment; filename="INC-{i}.txt"'})
            return dict(id=i,state=r['state'],version=r['version'],options=NEXT[r['state']],report=r['report'],
                        score=r['risk'],**json.loads(r['payload']))

    @app.put('/api/incidents/{i}')
    def decision(i:int,body:Decision,request:Request):
        with store(True) as db:
            actor=user(db,request,roles)['name']
            r=db.execute('SELECT state,version FROM incidents WHERE id=?',(i,)).fetchone()
            if not r:
                raise HTTPException(404,'Unknown incident')
            if r['version']!=body.version:
                raise HTTPException(409,'Incident changed. Close and reopen it to refresh.')
            if body.state not in NEXT[r['state']]:
                raise HTTPException(400,'Invalid transition')
            note=' '.join(body.note.split())
            if body.state=='Resolved' and not note:
                raise HTTPException(400,'Add a resolution note.')
            db.execute('UPDATE incidents SET state=?,version=version+1 WHERE id=?',(body.state,i))
            db.execute('INSERT INTO timeline VALUES(?,?,?,?)',(i,now(),actor,body.state+(' — '+note if note else '')))
            audit(db,actor,body.state,'INC-'+str(i))
            render(db,i)
        return {'ok':True}
