import due_calls, threading
from contextlib import asynccontextmanager
import re
import subprocess, voices
import base64, ctypes as c, datetime as dt, getpass, hashlib, io, os, secrets, sqlite3, sys, time
from contextlib import contextmanager
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from PIL import Image

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("FEE_DATA", ROOT / "data"))
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
os.umask(0o077)
native = c.CDLL(str(ROOT / "totals.so")).summarize
native.argtypes = [c.POINTER(c.c_int64), c.c_size_t, c.POINTER(c.c_int64)]
native.restype = None
@asynccontextmanager
async def lifespan(app):
    stop=threading.Event()
    worker=threading.Thread(target=due_calls.worker,args=(database,stop),daemon=True)
    if os.environ.get('DUE_CALLS')=='live':
        worker.start()
    try:
        yield
    finally:
        stop.set()
        if worker.is_alive():
            worker.join(timeout=10)

app = FastAPI(lifespan=lifespan,docs_url=None, redoc_url=None, openapi_url=None)

@contextmanager
def database():
    db = sqlite3.connect(DATA / "desk.sqlite", timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()

SCHEMA="""
    CREATE TABLE IF NOT EXISTS voice_results(sid TEXT PRIMARY KEY, code TEXT, priority INTEGER);
    CREATE TABLE IF NOT EXISTS imports(import_key TEXT PRIMARY KEY, fee INTEGER);

    CREATE TABLE IF NOT EXISTS users(login TEXT PRIMARY KEY, salt BLOB, digest BLOB, role TEXT);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, login TEXT, expires INTEGER);
    CREATE TABLE IF NOT EXISTS fees(id INTEGER PRIMARY KEY,name TEXT,grade TEXT,amount INTEGER,
      date TEXT,photo BLOB,status INTEGER,reason TEXT,revision INTEGER,phone TEXT NOT NULL DEFAULT '');
    CREATE TABLE IF NOT EXISTS events(fee INTEGER, login TEXT, action INTEGER,
      at TEXT DEFAULT CURRENT_TIMESTAMP);
    """ + due_calls.SCHEMA
with database() as db:
    db.executescript(SCHEMA)
    if "phone" not in [row[1] for row in db.execute("PRAGMA table_info(fees)")]:
        db.execute("ALTER TABLE fees ADD COLUMN phone TEXT NOT NULL DEFAULT ''")


def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)

def account(login, role, password):
    if role not in ('staff','reviewer') or not login.strip() or len(password)<12:
        raise ValueError('Specify a login, staff or reviewer, and a password of 12+ characters.')
    salt = secrets.token_bytes(16)
    with database() as db:
        db.execute('INSERT OR REPLACE INTO users VALUES(?,?,?,?)',
                   (login.strip(), salt, digest(password,salt), role))
        db.execute('DELETE FROM sessions WHERE login=?',(login.strip(),))

@app.middleware('http')
async def protect(request: Request, call_next):
    if request.method == 'POST':
        if request.url.path!='/exotel/events' and (request.headers.get('x-fee-desk')!='1' or request.headers.get('sec-fetch-site','same-origin')!='same-origin'):
            return Response(status_code=403)
        if not request.headers.get('content-length','').isdigit() or int(request.headers['content-length'])>4000000:
            return Response(status_code=413)
    response = await call_next(request)
    response.headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
        'Referrer-Policy':'no-referrer','X-Frame-Options':'DENY',
        'Content-Security-Policy':"default-src 'self'; img-src 'self' data:; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
    return response

@app.get('/')
def home():
    return FileResponse(ROOT/'index.html')

@app.get('/desk.js')
def script():
    return FileResponse(ROOT/'desk.js',media_type='text/javascript')

@app.get('/voice')
def greeting(request: Request):
    with database() as db:
        user(db, request)
    return {code:dict(prompt=script, source=voices.source(DATA,code))
            for code,script in voices.SCRIPTS.items()}


@app.get('/voice/{key}')
def recording(key: int, request: Request, lang: str='hi'):
    with database() as db:
        actor=user(db, request)
        if key==0:
            if actor['role']!='reviewer':
                raise HTTPException(403,'Reviewer access required.')
        else:
            fee=db.execute('SELECT status FROM fees WHERE id=?',(key,)).fetchone()
            if not fee or fee['status']!=2:
                raise HTTPException(409,'Select an approved record.')
    try:
        audio=voices.read_voice(DATA,lang)
    except ValueError as e:
        raise HTTPException(400,str(e))
    except (OSError,subprocess.SubprocessError):
        raise HTTPException(503,'Voice unavailable. Ask a reviewer to install a recording or check the local speech tools.')
    return Response(audio,media_type='audio/mpeg')


@app.post('/recording/{lang}')
def upload_voice(lang: str, body: dict, request: Request):
    with database() as db:
        actor=user(db,request)
        if actor['role']!='reviewer':
            raise HTTPException(403,'Reviewer access required.')
    try:
        custom,_=voices.paths(DATA,lang)
        raw=base64.b64decode(body.get('audio',''),validate=True)
        audio=voices.encode(raw,body.get('format'))
    except (ValueError,TypeError,subprocess.SubprocessError):
        raise HTTPException(400,'Use a valid 1–60 second MP3 or WAV under 2.9 MB.')
    except OSError:
        raise HTTPException(503,'Audio conversion unavailable. Check FFmpeg.')
    with voices.LOCK:
        voices.write_file(custom,audio)
    return {'saved':lang}


def user(db, request):
    token = request.cookies.get('desk','')
    row = db.execute('SELECT login,role FROM sessions JOIN users USING(login) WHERE token=? AND expires>?',
                     (token,time.time())).fetchone()
    if not row:
        raise HTTPException(401,'Sign in to continue.')
    return row

@app.post('/login')
def login(body:dict):
    with database() as db:
        row = db.execute('SELECT * FROM users WHERE login=?',(str(body.get('login','')).strip(),)).fetchone()
        check = digest(str(body.get('password','')),row['salt'] if row else bytes(16))
        if not row or not secrets.compare_digest(row['digest'],check):
            raise HTTPException(401,'Check your username and password.')
        token = secrets.token_urlsafe(32)
        db.execute('DELETE FROM sessions WHERE expires<=?',(time.time(),))
        db.execute('INSERT INTO sessions VALUES(?,?,?)',(token,row['login'],time.time()+28800))
        response = JSONResponse({})
        response.set_cookie('desk',token,httponly=True,samesite='strict',max_age=28800,
                            secure=os.getenv('HTTPS_ONLY')=='1')
        return response

@app.post('/logout')
def logout(request:Request):
    with database() as db:
        db.execute('DELETE FROM sessions WHERE token=?',(request.cookies.get('desk',''),))
    response=JSONResponse({})
    response.delete_cookie('desk')
    return response

OUTCOMES={'opt_out':100,'wrong_number':90,'human_requested':80,'payment_reported':70,
          'callback_requested':60,'payment_promised':50,'acknowledged':40,'unresolved':20,
          'ended':10}

@app.post('/exotel/events')
def voice_event(body:dict,request:Request):
    token=os.getenv('EXOTEL_WEBHOOK_SECRET','')
    if len(token)<32 or not secrets.compare_digest(request.headers.get('authorization','').encode(),
                                                  ('Bearer '+token).encode()):
        raise HTTPException(403,'Webhook disabled or unauthorized')
    metadata=body.get('metadata') or {}
    if not isinstance(metadata,dict) or not isinstance(body.get('events',[]),list):
        raise HTTPException(400,'Invalid event')
    sid=metadata.get('call_sid') or body.get('external_id')
    if not isinstance(sid,str) or not re.fullmatch('[A-Za-z0-9_-]{1,100}',sid):
        raise HTTPException(400,'Missing call ID')
    codes=[]
    if body.get('trigger_reason')=='pre-agent-transfer':
        codes.append('human_requested')
    if body.get('session_state')=='session_end':
        codes.append('ended')
    for event in body.get('events',[]):
        if not isinstance(event,dict) or event.get('event_type') not in ('outcome','intent'):
            continue
        info=event.get('event_data') or {}
        if not isinstance(info,dict):
            continue
        for key in ('outcome','intent','value','label','name'):
            value=info.get(key)
            if isinstance(value,str) and value.strip().lower() in OUTCOMES:
                codes.append(value.strip().lower())
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        attempt=db.execute("SELECT phone FROM call_attempts WHERE sid=? AND sid!=''",(sid,)).fetchone()
        if not attempt:
            raise HTTPException(409,'Unmatched call ID')
        if codes:
            code=max(codes,key=OUTCOMES.get)
            db.execute("""INSERT INTO voice_results(sid,code,priority) VALUES(?,?,?)
                ON CONFLICT(sid) DO UPDATE SET code=excluded.code,priority=excluded.priority
                WHERE excluded.priority>voice_results.priority""",(sid,code,OUTCOMES[code]))
            if code in ('opt_out','wrong_number'):
                db.execute("INSERT OR IGNORE INTO call_blocks(phone,reviewer) VALUES(?,'Exotel voicebot')",(attempt[0],))
                db.execute("DELETE FROM call_plans WHERE fee IN (SELECT id FROM fees WHERE phone=?)",(attempt[0],))
    return {'http_code':200,'response':{'data':{}}}

@app.post('/schedule')
def schedule(body:dict,request:Request):
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        actor=user(db,request)
        if actor['role']!='reviewer':
            raise HTTPException(403,'Reviewer required.')
        key=body.get('id')
        if type(key)!=int or not 0<key<2**63:
            raise HTTPException(400,'Invalid record.')
        row=db.execute('SELECT * FROM fees WHERE id=?',(key,)).fetchone()
        if not row or row['revision']!=body.get('revision'):
            raise HTTPException(409,'Record changed. Refresh first.')
        phone=row['phone']
        if not due_calls.MOBILE.fullmatch(phone):
            raise HTTPException(400,'An Indian mobile number is required.')
        action=body.get('action')
        reviewer=actor['login']
        reference=''
        if action=='block':
            db.execute('INSERT OR REPLACE INTO call_blocks(phone,reviewer) VALUES(?,?)',(phone,reviewer))
            db.execute('DELETE FROM call_plans WHERE fee IN (SELECT id FROM fees WHERE phone=?)',(phone,))
        elif action=='cancel':
            db.execute('DELETE FROM call_plans WHERE fee=?',(key,))
        elif action=='enable':
            if row['status']!=2 or body.get('consent') is not True:
                raise HTTPException(400,'Confirm parent consent on an approved fee.')
            reference=field(body,'reference',100)
            language=body.get('language')
            if language not in ('hi','gu','en'):
                raise HTTPException(400,'Choose a supported language.')
            current=due_calls.now()
            today=current.date().isoformat()
            if row['date']<today or (row['date']==today and current.hour>=17):
                raise HTTPException(409,'The due-date call window has closed.')
            if db.execute('SELECT 1 FROM call_blocks WHERE phone=?',(phone,)).fetchone():
                raise HTTPException(409,'Parent opted out. Calls blocked.')
            if db.execute('SELECT 1 FROM call_attempts WHERE phone=? AND due=?',(phone,row['date'])).fetchone():
                raise HTTPException(409,'Already handled for this number and date.')
            db.execute('INSERT OR REPLACE INTO call_plans(fee,revision,language,reviewer,consent_ref) VALUES(?,?,?,?,?)',
                       (key,row['revision'],language,reviewer,reference))
        else:
            raise HTTPException(400,'Unknown action.')
        db.execute('INSERT INTO call_history(fee,revision,reviewer,action,consent_ref) VALUES(?,?,?,?,?)',
                   (key,row['revision'],reviewer,action,reference))
    return {'saved':True}


@app.get('/fees')
def fees(request:Request):
    with database() as db:
        actor=user(db,request)
        rows=[dict(r) for r in db.execute("""SELECT f.id,f.name,f.grade,f.phone,f.amount,f.date,f.status,f.reason,f.revision,
               f.photo IS NOT NULL AS attached,p.language AS plan,b.phone IS NOT NULL AS blocked,
               a.state AS attempt,v.code AS outcome FROM fees f
               LEFT JOIN call_plans p ON p.fee=f.id AND p.revision=f.revision
               LEFT JOIN call_blocks b ON b.phone=f.phone
               LEFT JOIN call_attempts a ON a.phone=f.phone AND a.due=f.date
               LEFT JOIN voice_results v ON v.sid=a.sid AND a.fee=f.id
               ORDER BY f.id DESC""")]
    today=dt.datetime.now(dt.timezone(dt.timedelta(hours=5,minutes=30))).date().isoformat()
    data=(c.c_int64*(3*len(rows)))(*(v for r in rows for v in (r['amount'],r['status'],r['date']<today)))
    totals=(c.c_int64*5)()
    native(data,len(rows),totals)
    for r in rows:
        r['photo']=f"/photo/{r['id']}?v={r['revision']}" if r.pop('attached') else ''
    return dict(actor=dict(actor),records=rows,totals=list(totals),calling=[l for l in ('hi','gu','en') if due_calls.ready(l)])

@app.get('/photo/{key}')
def photo(key:int,request:Request):
    with database() as db:
        user(db,request)
        row=db.execute('SELECT photo FROM fees WHERE id=?',(key,)).fetchone()
        if not row or not row[0]:
            raise HTTPException(404)
        return Response(row[0],media_type='image/jpeg')

def image(value):
    if not value:
        return None
    try:
        raw=base64.b64decode(value.removeprefix('data:image/jpeg;base64,'),validate=True)
        with Image.open(io.BytesIO(raw),formats=['JPEG']) as im:
            if max(im.size)>1600:
                raise ValueError()
            out=io.BytesIO()
            im.convert('RGB').save(out,'JPEG',quality=88)
            return out.getvalue()
    except (ValueError,AttributeError,TypeError,OSError,Image.DecompressionBombError):
        raise HTTPException(400,'Invalid photo. Select a smaller image.')

def field(body,key,limit):
    value=body.get(key)
    if not isinstance(value,str) or not 0<len(value.strip())<=limit:
        raise HTTPException(400,'Check '+key)
    return value.strip()

@app.post('/fees')
def save(body:dict,request:Request):
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        actor=user(db,request)
        key=body.get('id',0)
        action=body.get('status')
        if type(key)!=int or not 0<=key<2**63 or type(action)!=int:
            raise HTTPException(400)
        old=db.execute('SELECT * FROM fees WHERE id=?',(key,)).fetchone()
        if key and (not old or old['revision']!=body.get('revision')):
            raise HTTPException(409,'Record changed. Refresh and try again.')
        if action not in {0:[1],1:[2,3],2:[1,4],3:[1],4:[]}[old['status'] if old else 0]:
            raise HTTPException(409,'Invalid status change.')
        if action!=1 and actor['role']!='reviewer':
            raise HTTPException(403,'Reviewer access required.')
        if action==1:
            name,grade,date=field(body,'name',60),field(body,'grade',12),field(body,'date',10)
            amount=body.get('amount')
            try:
                if not 2000<=dt.date.fromisoformat(date).year<=2100 or len(date)!=10 or date!=dt.date.fromisoformat(date).isoformat():
                    raise ValueError()
            except ValueError:
                raise HTTPException(400,'Invalid date.')
            if type(amount)!=int or not 1<=amount<=9999999:
                raise HTTPException(400,'Invalid amount.')
            slip=old['photo'] if old and body.get('keepPhoto') else image(body.get('photo'))
            phone=body.get('phone','')
            if not isinstance(phone,str) or (phone and not re.fullmatch(r'\+[1-9][0-9]{7,14}',phone)):
                raise HTTPException(400,'Invalid parent phone number.')
            imported=body.get('importKey')
            if imported is not None:
                if key or not isinstance(imported,str) or not re.fullmatch('fee-[0-9a-f-]{36}',imported):
                    raise HTTPException(400,'Invalid import')
                previous=db.execute('SELECT fee FROM imports WHERE import_key=?',(imported,)).fetchone()
                if previous:
                    return {'id':previous[0]}
            args=(name,grade,amount,date,slip,phone)
            if key:
                db.execute("UPDATE fees SET name=?,grade=?,amount=?,date=?,photo=?,phone=?,status=1,reason='',revision=revision+1 WHERE id=?",args+(key,))
            else:
                key=db.execute("INSERT INTO fees(name,grade,amount,date,photo,phone,status,reason,revision) VALUES(?,?,?,?,?,?,1,'',1)",args).lastrowid
                if imported:
                    db.execute('INSERT INTO imports VALUES(?,?)',(imported,key))
        else:
            reason=field(body,'reason',500) if action==3 else ''
            db.execute('UPDATE fees SET status=?,reason=?,revision=revision+1 WHERE id=?',(action,reason,key))
        db.execute('DELETE FROM call_plans WHERE fee=?',(key,))
        db.execute('INSERT INTO events(fee,login,action) VALUES(?,?,?)',(key,actor['login'],action))
        return {'id':key}

if __name__=='__main__':
    if len(sys.argv)!=3:
        sys.exit('python server.py USERNAME staff|reviewer')
    account(sys.argv[1],sys.argv[2],getpass.getpass('New password (12+ characters): '))
