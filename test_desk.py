import base64, io, os, secrets, tempfile, unittest
from fastapi.testclient import TestClient
from PIL import Image
from pathlib import Path
import server

class Desk(unittest.TestCase):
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
        self.assertEqual(self.s.get('/voice').json()['voice_id'],'u85ZUJcrmMUUrog2JcvZ')
        self.s.post('/fees',json=self.record).raise_for_status()
        self.assertEqual(self.s.get('/voice/1').status_code,409)
        self.r.post('/fees',json=dict(id=1,revision=1,status=2)).raise_for_status()
        self.assertEqual(self.s.get('/voice/1').status_code,404)
        (server.DATA/'hanifa-hi.mp3').write_bytes(b'ID3-test-fixture')
        response=self.s.get('/voice/1')
        self.assertEqual(response.headers['content-type'],'audio/mpeg')
        self.assertEqual(response.content,b'ID3-test-fixture')
        self.r.post('/fees',json=dict(id=1,revision=2,status=4)).raise_for_status()
        self.assertEqual(self.s.get('/voice/1').status_code,409)

    def test_invalid(self):
        for change in [dict(amount=-5),dict(date='bad'),dict(photo='bad'),dict(name=' ')]:
            self.assertEqual(self.s.post('/fees',json=dict(self.record,**change)).status_code,400)
