"""Generate a fictional marketplace, fit on early days and package offline inference."""
import csv, datetime as dt, json, math, random, sqlite3
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, average_precision_score

ROOT = Path(__file__).resolve().parent
def generate():
    rng = random.Random(2027)
    for i in range(6000):
        day = i // 200
        stamp = dt.datetime(2026, 11, 1) + dt.timedelta(days=day, seconds=rng.randrange(86400))
        fraud = rng.random() < (.115 if day in (23, 27) else .055)
        # Include benign outliers and quieter fraud.
        unusual = rng.random() < (.91 if fraud else .013)
        def flag(normal, risky):
            return int(rng.random() < (risky if unusual else normal))
        typical = rng.randrange(8,201)*100
        amount = max(100,round(typical*rng.lognormvariate(1.15 if unusual else 0,.75)))
        yield dict(event=f'MS-{10001+i}',time=stamp.isoformat(' ',timespec='minutes'),
                   account=f'U-{rng.randrange(1000,1999)}',jpy=amount,usual=typical,
                   device=flag(.15,.79),region=flag(.08,.61),reset=flag(.04,.52),
                   failures=sum(flag(.08,.43) for _ in range(6)),fraud=int(fraud),
                   split='train' if day<20 else 'test')

def features(r):
    return [math.log(r['jpy']/r['usual']),r['device'],r['region'],r['reset'],r['failures']]

def main():
    data = sorted(generate(),key=lambda r:r['time'])
    with (ROOT/'data/events.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=data[0])
        w.writeheader()
        w.writerows(data)
    x=np.array(list(map(features,data)))
    y=np.array([r['fraud'] for r in data])
    clf=LogisticRegression(max_iter=500).fit(x[:4000],y[:4000])
    scores=clf.predict_proba(x[4000:])[:,1]
    test=data[4000:]
    model=dict(weights=clf.coef_[0].tolist(),bias=clf.intercept_[0].item(),
               ap=average_precision_score(y[4000:],scores),
               matrix=confusion_matrix(y[4000:],scores>=.5).tolist())
    print(model)
    (ROOT/'model.json').write_text(json.dumps(model,indent=2))
    with sqlite3.connect(ROOT/'data/review.db') as db:
        db.execute('DROP TABLE IF EXISTS events')
        db.execute('CREATE TABLE events(event TEXT PRIMARY KEY,time TEXT,account TEXT,jpy INTEGER,usual INTEGER,device INTEGER,region INTEGER,reset INTEGER,failures INTEGER,fraud INTEGER,split TEXT,score REAL)')
        db.executemany('INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                       [(*r.values(),float(s)) for r,s in zip(test,scores)])

if __name__=='__main__':
    main()
