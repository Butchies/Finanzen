import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pyotp
from fastapi.testclient import TestClient
import server
import vault


class ProfilesTest(unittest.TestCase):
    def test_isolation(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(vault, 'ROOT', Path(folder)), patch.dict(os.environ, {'FINANZ_STORAGE':'sqlite'}):
            a=TestClient(server.app,headers={'Origin':server.ORIGIN})
            b=TestClient(server.app,headers={'Origin':server.ORIGIN})
            for client,name in [(a,'alice'),(b,'bobby')]:
                response=client.post('/api/register',json={'username':name,'password':'a-test-password'})
                self.assertEqual(response.status_code,200,response.text)
                token=response.json()
                self.assertEqual(client.get('/api/book').status_code,401)
                result=client.post('/api/register/confirm',json={'token':token['token'],'code':pyotp.TOTP(token['secret']).now()})
                self.assertEqual(result.status_code,200,result.text)
            bank=a.post('/api/accounts',json={'kind':'Visa','name':'Reisekarte','suffix':'1234'}).json()['id']
            self.assertEqual(len(b.get('/api/book').json()['accounts']),1)
            self.assertEqual(b.get('/api/book',params={'account':bank}).status_code,404)
            target='/api/book?account='+bank
            data=a.get(target).json()
            result=a.post(target,json={'action':'import','version':data['version'],'text':'Datum;Betrag;Name\n01.12.2026;-32,10;A'})
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(len(a.get(target).json()['transactions']),1)
            self.assertEqual(a.get('/api/book').json()['transactions'],[])
