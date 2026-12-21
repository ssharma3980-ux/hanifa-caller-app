"""Single-attempt India due-date voice reminders. No network unless explicitly enabled."""
import base64
import datetime as dt
import http.client
import logging
import os
import re
import sqlite3
import urllib.parse
import xml.etree.ElementTree as ET

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
SCHEMA = """
CREATE TABLE IF NOT EXISTS call_plans(
    fee INTEGER PRIMARY KEY, revision INTEGER, language TEXT, reviewer TEXT,
    consent_ref TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS call_attempts(
    phone TEXT, due TEXT, fee INTEGER, language TEXT, state TEXT, sid TEXT,
    created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(phone,due));
CREATE TABLE IF NOT EXISTS call_blocks(
    phone TEXT PRIMARY KEY, reviewer TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS call_history(
    fee INTEGER, revision INTEGER, reviewer TEXT, action TEXT, consent_ref TEXT,
    created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS due_index ON fees(date,status);
"""
MOBILE = re.compile(r'\+91[6-9][0-9]{9}')
HOSTS = {'mumbai':'api.in.exotel.com','singapore':'api.exotel.com'}


def now():
    return dt.datetime.now(IST)


def ready(language):
    env=os.environ
    return bool(env.get('DUE_CALLS')=='live'
        and env.get('EXOTEL_REGION','mumbai') in HOSTS
        and env.get('EXOTEL_KEY') and env.get('EXOTEL_TOKEN')
        and re.fullmatch('[a-zA-Z0-9_-]+',env.get('EXOTEL_SID',''))
        and re.fullmatch(r'\+?[0-9]{8,15}',env.get('EXOTEL_CALLER_ID',''))
        and language in ('hi','gu','en')
        and re.fullmatch('[0-9]+',env.get('EXOTEL_FLOW_'+language.upper(),'')))


def submit(phone,language):
    if not ready(language) or not MOBILE.fullmatch(phone):
        raise ValueError('Calling unavailable')
    env=os.environ
    flow=env['EXOTEL_FLOW_'+language.upper()]
    data=urllib.parse.urlencode(dict(From='0'+phone[3:],CallerId=env['EXOTEL_CALLER_ID'],
        CallType='trans',Url='http://my.exotel.in/exoml/start/'+flow))
    auth=base64.b64encode((env['EXOTEL_KEY']+':'+env['EXOTEL_TOKEN']).encode()).decode()
    connection=http.client.HTTPSConnection(HOSTS[env.get('EXOTEL_REGION','mumbai')],timeout=8)
    try:
        connection.request('POST','/v1/Accounts/'+env['EXOTEL_SID']+'/Calls/connect',data,
            {'Authorization':'Basic '+auth,'Content-Type':'application/x-www-form-urlencoded'})
        res=connection.getresponse()
        if 400<=res.status<500:
            return 'Rejected',''
        if not 200<=res.status<300:
            return 'Unconfirmed',''
        sid=ET.fromstring(res.read(65536)).findtext('.//Call/Sid','').strip()
        if not re.fullmatch('[a-zA-Z0-9_-]{1,100}',sid):
            return 'Unconfirmed',''
        return 'Submitted',sid
    finally:
        connection.close()


def claim(database,clock):
    with database() as db:
        db.execute('BEGIN IMMEDIATE')
        current=clock().astimezone(IST)
        if not 10<=current.hour<17:
            return
        day=current.date().isoformat()
        candidates=db.execute("""
            SELECT f.id,f.phone,p.language FROM fees f
            JOIN call_plans p ON p.fee=f.id AND p.revision=f.revision
            LEFT JOIN call_blocks b ON b.phone=f.phone
            LEFT JOIN call_attempts a ON a.phone=f.phone AND a.due=f.date
            WHERE f.date=? AND f.status=2 AND b.phone IS NULL AND a.phone IS NULL
            AND length(trim(p.consent_ref))>0 ORDER BY p.created,f.id
        """,(day,))
        for row in candidates:
            key,phone,language=row
            if not MOBILE.fullmatch(phone) or not ready(language):
                continue
            db.execute("INSERT INTO call_attempts VALUES(?,?,?,?,'Reserved','',CURRENT_TIMESTAMP)",
                       (phone,day,key,language))
            return key,phone,language,day


def tick(database,clock=now):
    # Commit the reservation before contacting Exotel. Never redial after a timeout or crash.
    job=claim(database,clock)
    if not job:
        return False
    key,phone,language,day=job
    with database() as db:
        valid=db.execute("""SELECT 1 FROM fees f JOIN call_plans p
            ON p.fee=f.id AND p.revision=f.revision
            WHERE f.id=? AND f.phone=? AND f.status=2 AND f.date=? AND p.language=?
            AND NOT EXISTS(SELECT 1 FROM call_blocks WHERE phone=f.phone)""",
            (key,phone,day,language)).fetchone()
    current=clock().astimezone(IST)
    state,sid='Cancelled',''
    if valid and day==current.date().isoformat() and 10<=current.hour<17 and ready(language):
        try:
            state,sid=submit(phone,language)
        except (OSError,http.client.HTTPException,ET.ParseError,ValueError):
            state='Unconfirmed'
    with database() as db:
        db.execute('UPDATE call_attempts SET state=?,sid=? WHERE phone=? AND due=?',
                   (state,sid,phone,day))
    return True


def worker(database,stop):
    while not stop.is_set():
        try:
            active=tick(database)
        except sqlite3.Error:
            logging.error('Call scheduler database unavailable')
            active=False
        stop.wait(5 if active else 60)
