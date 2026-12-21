import base64, io, os, secrets, tempfile, unittest
from fastapi.testclient import TestClient
from PIL import Image
from pathlib import Path
import server

class Desk(unittest.TestCase):
    def test_android_repeat(self):
        row=dict(self.record,importKey='fee-11111111-2222-3333-4444-555555555555')
        for _ in range(2):
            self.assertEqual(self.s.post('/fees',json=row).json(),{'id':1})
        self.assertEqual(len(self.s.get('/fees').json()['records']),1)

    def test_conversation(self):
        from unittest.mock import patch
        plan=self.plan()
        with server.database() as db:
            db.execute("INSERT INTO call_attempts VALUES('+919000000001','2030-01-10',1,'hi','Submitted','call1',CURRENT_TIMESTAMP)")
        client=TestClient(server.app)
        event={'metadata':{'call_sid':'call1'},'session_state':'session_end','events':[
            {'event_type':'outcome','event_data':{'label':'payment_reported'}}]}
        with patch.dict(os.environ,{'EXOTEL_WEBHOOK_SECRET':'x'*40}):
            self.assertEqual(client.post('/exotel/events',json=event).status_code,403)
            client.headers['Authorization']='Bearer '+'x'*40
            client.post('/exotel/events',json=event).raise_for_status()
            row=self.s.get('/fees').json()['records'][0]
            self.assertEqual(row['outcome'],'payment_reported')
            self.assertEqual(row['status'],2)
            event['events'][0]['event_data']['label']='opt_out'
            for _ in range(2):
                client.post('/exotel/events',json=event).raise_for_status()
            event['events']=[]
            client.post('/exotel/events',json=event).raise_for_status()
            row=self.s.get('/fees').json()['records'][0]
            self.assertEqual(row['outcome'],'opt_out')
            self.assertTrue(row['blocked'])
            event['metadata']['call_sid']='other'
            self.assertEqual(client.post('/exotel/events',json=event).status_code,409)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        previous=server.DATA
        self.addCleanup(setattr,server,'DATA',previous)
        server.DATA=Path(tmp.name)
        with server.database() as db:
            db.executescript(server.SCHEMA)
        self.clients={}
        for role in ['staff','reviewer']:
            password=secrets.token_urlsafe(24)
            server.account(role,role,password)
            client=TestClient(server.app,headers={'x-fee-desk':'1'},base_url='https://testserver')
            self.assertEqual(client.post('/login',json=dict(login=role,password=password)).status_code,200)
            self.clients[role]=client
        self.s=self.clients['staff']
        self.r=self.clients['reviewer']
        self.record=dict(name='Test',grade='9 B',status=1,amount=1500,date='2020-01-20')

    def test_access(self):
        guest=TestClient(server.app)
        for path in ['/fees','/photo/1','/voice','/voice/1']:
            self.assertEqual(guest.get(path).status_code,401)
        self.assertEqual(guest.post('/fees',json={}).status_code,403)
        self.assertEqual(guest.get('/').status_code,200)
        self.assertEqual(guest.get('/desk.js').status_code,200)
        self.r.post('/logout',json={})
        self.assertEqual(self.r.get('/fees').status_code,401)

    def test_ledger(self):
        image=io.BytesIO()
        Image.new('RGB',(10,10)).save(image,'JPEG')
        data=dict(self.record,photo='data:image/jpeg;base64,'+base64.b64encode(image.getvalue()).decode())
        self.assertEqual(self.s.post('/fees',json=data).json(),{'id':1})
        self.assertEqual(self.r.get('/photo/1').headers['content-type'],'image/jpeg')
        approve=dict(id=1,revision=1,status=2)
        self.assertEqual(self.s.post('/fees',json=approve).status_code,403)
        self.assertEqual(self.r.post('/fees',json=dict(approve,status=3,reason='Check date')).status_code,200)
        self.assertEqual(self.s.post('/fees',json=dict(self.record,id=1,revision=2,keepPhoto=True)).status_code,200)
        self.assertEqual(self.r.post('/fees',json=approve).status_code,409)
        self.assertEqual(self.r.post('/fees',json=dict(approve,revision=3)).status_code,200)
        self.assertEqual(self.r.get('/fees').json()['totals'],[1500,0,1,0,1500])
        self.assertEqual(self.r.post('/fees',json=dict(id=1,revision=4,status=4)).status_code,200)
        self.assertEqual(self.s.get('/fees').json()['totals'],[0,0,0,1,0])
        self.assertEqual(self.s.post('/fees',json=dict(self.record,id=1,revision=5)).status_code,409)
        with server.database() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0],5)

    def test_voice(self):
        import io, wave
        from unittest.mock import patch
        self.assertEqual(set(self.s.get('/voice').json()),{'hi','gu','en'})
        self.s.post('/fees',json=self.record).raise_for_status()
        self.assertEqual(self.s.get('/voice/1').status_code,409)
        self.assertEqual(self.s.get('/voice/0').status_code,403)
        self.r.post('/fees',json=dict(id=1,revision=1,status=2)).raise_for_status()
        with io.BytesIO() as buf:
            with wave.open(buf,'wb') as wav:
                wav.setparams((1,2,16000,0,'NONE',''))
                wav.writeframes(b'\x01\x00'*24000)
            raw=buf.getvalue()
        upload=dict(format='wav',audio=base64.b64encode(raw).decode())
        with patch('voices.synthesize',return_value=raw) as synth:
            for _ in range(2):
                self.s.get('/voice/1?lang=hi').raise_for_status()
            synth.assert_called_once_with('hi')
        self.assertEqual(self.s.post('/recording/en',json=upload).status_code,403)
        self.assertEqual(self.r.post('/recording/xx',json=upload).status_code,400)
        for code in ['hi','gu','en']:
            self.r.post('/recording/'+code,json=upload).raise_for_status()
            audio=self.s.get('/voice/1?lang='+code)
            self.assertEqual(audio.headers['content-type'],'audio/mpeg')
            self.assertGreater(len(audio.content),5000)
            self.assertEqual(self.r.get('/voice/0?lang='+code).content,audio.content)
            self.assertEqual(self.r.post('/recording/'+code,json=dict(format='wav',audio='AAAA')).status_code,400)
            self.assertEqual(self.r.get('/voice/0?lang='+code).content,audio.content)
        self.r.post('/fees',json=dict(id=1,revision=2,status=4)).raise_for_status()
        self.assertEqual(self.s.get('/voice/1').status_code,409)

    def test_phone(self):
        for invalid in ['tel:123','+911234567890;123','*111#','+1',12]:
            self.assertEqual(self.s.post('/fees',json=dict(self.record,phone=invalid)).status_code,400)
        self.s.post('/fees',json=dict(self.record,phone='+12025550123')).raise_for_status()
        self.assertEqual(self.r.get('/fees').json()['records'][0]['phone'],'+12025550123')
        self.r.post('/fees',json=dict(id=1,revision=1,status=2)).raise_for_status()
        self.s.post('/fees',json=dict(self.record,id=1,revision=2,phone='+12025550124')).raise_for_status()
        row=self.r.get('/fees').json()['records'][0]
        self.assertEqual((row['phone'],row['status']),('+12025550124',1))

    def plan(self,phone='+919000000001',date='2030-01-10'):
        key=self.s.post('/fees',json=dict(self.record,phone=phone,date=date)).json()['id']
        self.r.post('/fees',json=dict(id=key,revision=1,status=2)).raise_for_status()
        return dict(id=key,revision=2,action='enable',language='hi',consent=True,reference='Test consent')

    def test_due_calls(self):
        import due_calls as calls
        from unittest.mock import patch
        import datetime as dt
        today=dt.datetime(2030,1,10,10,tzinfo=calls.IST)
        plan=self.plan()
        with patch.object(calls,'now',return_value=today):
            self.assertEqual(self.s.post('/schedule',json=plan).status_code,403)
            self.assertEqual(self.r.post('/schedule',json=dict(plan,consent=False)).status_code,400)
            self.assertEqual(self.r.post('/schedule',json=dict(plan,reference='')).status_code,400)
            self.r.post('/schedule',json=plan).raise_for_status()
            self.r.post('/schedule',json=self.plan()).raise_for_status()
            self.r.post('/schedule',json=self.plan('+919000000002','2030-01-11')).raise_for_status()
            self.assertEqual(self.r.post('/schedule',json=self.plan('+919000000003','2030-01-09')).status_code,409)
            for suffix,action in [('4','cancel'),('5','block'),('6','paid'),('7','edit')]:
                record=self.plan('+91900000000'+suffix)
                self.r.post('/schedule',json=record).raise_for_status()
                if action in ('cancel','block'):
                    self.r.post('/schedule',json=dict(record,action=action)).raise_for_status()
                    if action=='block':
                        self.assertEqual(self.r.post('/schedule',json=record).status_code,409)
                else:
                    self.r.post('/fees',json=dict(self.record,id=record['id'],revision=2,status=4 if action=='paid' else 1)).raise_for_status()
        with patch.object(calls,'submit',side_effect=TimeoutError()) as send:
            with patch.dict(os.environ,{},clear=True):
                self.assertFalse(calls.tick(server.database,lambda:today))
            with patch.object(calls,'ready',return_value=True):
                for hour in [9,17,23]:
                    self.assertFalse(calls.tick(server.database,lambda:today.replace(hour=hour)))
                self.assertTrue(calls.tick(server.database,lambda:today))
                self.assertFalse(calls.tick(server.database,lambda:today))
                send.assert_called_once_with('+919000000001','hi')
                rows=self.r.get('/fees').json()['records']
                self.assertEqual(rows[-1]['attempt'],'Unconfirmed')
                self.assertTrue(calls.tick(server.database,lambda:today+dt.timedelta(days=1)))
                self.assertEqual(send.call_count,2)

    def test_provider_contract(self):
        import due_calls as calls
        from unittest.mock import patch
        from urllib.parse import parse_qs
        with patch.dict(os.environ,dict(DUE_CALLS='live',EXOTEL_SID='school',EXOTEL_KEY='test',
            EXOTEL_TOKEN='dummy',EXOTEL_CALLER_ID='01234567890',EXOTEL_FLOW_GU='1234'),clear=True), \
            patch.object(calls.http.client,'HTTPSConnection') as client:
            response=client.return_value.getresponse.return_value
            response.status=200
            response.read.return_value=b'<TwilioResponse><Call><Sid>test123</Sid></Call></TwilioResponse>'
            self.assertEqual(calls.submit('+919000000001','gu'),('Submitted','test123'))
            args=client.return_value.request.call_args.args
            self.assertEqual(args[1],'/v1/Accounts/school/Calls/connect')
            self.assertEqual(parse_qs(args[2]),dict(From=['09000000001'],CallerId=['01234567890'],
                CallType=['trans'],Url=['http://my.exotel.in/exoml/start/1234']))
            self.assertFalse(calls.ready('hi'))
            response.status=403
            self.assertEqual(calls.submit('+919000000001','gu'),('Rejected',''))

    def test_invalid(self):
        for change in [dict(amount=-5),dict(date='bad'),dict(photo='bad'),dict(name=' ')]:
            self.assertEqual(self.s.post('/fees',json=dict(self.record,**change)).status_code,400)
