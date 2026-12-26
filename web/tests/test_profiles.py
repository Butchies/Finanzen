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
        with tempfile.TemporaryDirectory() as folder, patch.object(vault, 'ROOT', Path(folder)), patch.object(vault, 'FILE', Path(folder)/'FinanzDaten.txt'), patch.dict(os.environ, {'FINANZ_STORAGE':'sqlite'}):
            a=TestClient(server.app,headers={'Origin':server.ORIGIN})
            b=TestClient(server.app,headers={'Origin':server.ORIGIN})
            keys_of={}
            for client,name in [(a,'alice'),(b,'bobby')]:
                response=client.post('/api/register',json={'username':name,'password':'a-test-password'})
                self.assertEqual(response.status_code,200,response.text)
                token=response.json()
                keys_of[name]=token['secret']
                self.assertEqual(client.get('/api/book').status_code,401)
                result=client.post('/api/register/confirm',json={'token':token['token'],'code':pyotp.TOTP(token['secret']).now()})
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(client.get('/api/book').status_code,401)
                denied=client.post('/api/login',json={'username':name,'password':'a-test-password'})
                self.assertEqual(denied.status_code,403,denied.text)
            salt=os.urandom(16); secret=pyotp.random_base32()
            vault.current_file.set(None); vault.write(vault.derive('abc123',salt),salt,[['2',secret]])
            owner=TestClient(server.app,headers={'Origin':server.ORIGIN})
            def sign_in(client,name,password,key):
                server.last_steps.clear()
                self.assertEqual(client.post('/api/login',json={'username':name,'password':password}).status_code,200)
                self.assertEqual(client.post('/api/code',json={'code':pyotp.TOTP(key).now()}).status_code,200)
            sign_in(owner,'bestand','abc123',secret)
            self.assertEqual([u['pending'] for u in owner.get('/api/users').json()['users']],[True,True])
            for name in ('alice','bobby'):
                self.assertEqual(owner.post('/api/users',json={'name':name,'action':'approve'}).status_code,200)
            sign_in(a,'alice','a-test-password',keys_of['alice'])
            sign_in(b,'bobby','a-test-password',keys_of['bobby'])
            self.assertEqual(a.post('/api/users',json={'name':'bobby','action':'delete'}).status_code,403)
            bank=a.post('/api/accounts',json={'kind':'Visa','name':'Reisekarte','suffix':'1234'}).json()['id']
            self.assertEqual(len(b.get('/api/book').json()['accounts']),1)
            self.assertEqual(b.get('/api/book',params={'account':bank}).status_code,404)
            target='/api/book?account='+bank
            data=a.get(target).json()
            result=a.post(target,json={'action':'import','version':data['version'],'text':'Datum;Betrag;Name\n01.12.2026;-32,10;A'})
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(len(a.get(target).json()['transactions']),1)
            self.assertEqual(a.get('/api/book').json()['transactions'],[])
            # Sperre trifft nur den Angreifer beim angegriffenen Namen
            server.attempts.clear()
            bad={'username':'alice','password':'falsch'}
            codes=[a.post('/api/login',json=bad,headers={'X-Forwarded-For':'203.0.113.9'}).status_code for _ in range(16)]
            self.assertEqual(codes[-1],429)
            good={'username':'alice','password':'a-test-password'}
            self.assertEqual(a.post('/api/login',json=good,headers={'X-Forwarded-For':'198.51.100.7'}).status_code,200)
            self.assertEqual(owner.post('/api/login',json={'username':'bestand','password':'abc123'},headers={'X-Forwarded-For':'203.0.113.9'}).status_code,200)
            self.assertEqual(owner.post('/api/login',json={'username':'bestand','password':'abc123'}).status_code,200)
