"""Controlled Chat scenarios. Run from the assigned repository root with isolated test accounts."""
from __future__ import annotations
import argparse
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess as sp
import sys
import tempfile
from functools import partial
from uuid import UUID, uuid4

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
if not __debug__ or not (ROOT/'tests/e2e/go_tls_messaging.py').is_file():
    raise RuntimeError("Run at the repository root with assertions enabled")
sys.path.insert(0,str(ROOT/'tests/e2e'))
import go_tls_messaging as tls
import registry_tls as registry
from presentation_tls import grants, snapshot, update, request_id, PERMISSION

def digest(data):
    return hashlib.sha256(data).hexdigest()

def canon_uuid(raw):
    value = str(UUID(raw))
    assert value == raw
    return value

class Chat:
    def __init__(self, profile, port, context, sql, users, tokens, direct, compose, pipe, change_core, *, android):
        self.profile = profile
        self.port, self.context = port, context
        self.sql, self.compose, self.pipe = sql, compose, pipe
        self.site = f'https://localhost:{port}'
        self.owner, self.owner_id = tokens[0], canon_uuid(users[0])
        self.call = partial(registry.exchange,port,context)
        self.accounts = {}
        self.records = []
        self.view = None
        self.revision = 0
        # Separate accounts from the owner, publisher and approver. No reusable credentials on disk.
        ids = []
        for actor, display in (('A','Rowan'),('B','Jamie')):
            username = 'trail' + secrets.token_hex(6)
            password = 'Trail7!' + secrets.token_hex(15)
            from urllib.request import urlopen,Request
            data = dict(username=username, password=password,displayName=display)
            req = Request(self.site+'/v1/auth/register', data=json.dumps(data).encode(),
                          headers={'Content-Type':'application/json'})
            with urlopen(req,context=context,timeout=10) as res:
                assert res.status == 201
                member = canon_uuid(json.load(res)['user']['userId'])
            with urlopen(Request(self.site+'/v1/friends/'+member, method='PUT',
                                 headers={'Authorization':'Bearer '+self.owner,
                                          'Content-Type':'application/json'}),context=context,timeout=10) as res:
                assert res.status in (200,201) and member in json.load(res)['memberUserIds']
            self.accounts[actor] = dict(username=username,password=password,userId=member)
            ids.append(member)
        status, created = self.call('POST','/v1/groups', self.owner,
                                    {'requestId':request_id(),'memberUserIds':ids})
        assert status == 201
        self.group = canon_uuid(created['conversationId'])
        self.url = f'/v1/groups/{self.group}/presentation'
        fixture = ['node',str(HERE/'surface_fixture.mjs')]
        if android:
            fixture.append('--android')
        self.packs = json.loads(sp.check_output(fixture))
        assert self.packs['custom']['receipt']['version'] == ('1.2.1' if android else '1.2.0')
        assert set(self.packs)=={'declarative','custom','reject'}
        key = self.packs['custom']['request']['package']['manifest']['signerKey']
        assert all(v['request']['package']['manifest']['signerKey']==key for v in self.packs.values())
        assert len(base64.b64decode(key,validate=True)) == 32
        sql(f"INSERT INTO registry_keys(public_key) VALUES (decode('{key}','base64'))")
        change_core(False,writes21=True)
        for kind, bundle in self.packs.items():
            receipt = bundle['receipt']
            plugin = canon_uuid(receipt['pluginId'])
            version = receipt['version']
            assert re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',version)
            sql(f"INSERT INTO registry_publishers(plugin_id,publisher_id,public_key) "
                f"VALUES ('{plugin}','{users[1]}',decode('{key}','base64'))")
            code, ack = self.call('POST',registry.POST,tokens[1],bundle['request'])
            assert code==201 and ack==receipt, (kind,code,ack.get('error',{}).get('code'))
            sql(f"""INSERT INTO registry_version_access VALUES ('{plugin}','{version}','{users[1]}','{users[2]}');
                    INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status,grants)
                    VALUES ('{self.group}','{plugin}','{version}','ENABLED','{grants(version)}');
                    INSERT INTO registry_grants VALUES
                    ('{users[0]}','{self.group}','{plugin}','{version}','PUBLIC',true,false,false),
                    ('{ids[0]}','{self.group}','{plugin}','{version}','PUBLIC',true,false,false)""")
        change_core(False)
        self.actor = ids[0]
        # A pre-existing plugin row, followed by ordinary TEXT, with no new PLUGIN delivery.
        old = self.packs['reject']['receipt']
        self.history = request_id()
        sql(f"""BEGIN;
            INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,
                                 plugin_id,plugin_version,fallback_text)
            VALUES ('{self.history}','{self.group}','{users[0]}','{uuid4()}',1,'PLUGIN',
                    '{old["pluginId"]}','{old["version"]}','Field notes · 09:30');
            INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body)
            VALUES ('{uuid4()}','{self.group}','{users[0]}','{uuid4()}',2,'TEXT','See you by the river.');
            UPDATE conversations SET next_seq=3 WHERE conversation_id='{self.group}' AND next_seq=1;
            COMMIT;""")
        assert sql(f"SELECT next_seq FROM conversations WHERE conversation_id='{self.group}'")=='3'
        snapshot(self.call,self.group,self.owner,0,None)

    def action(self, step):
        if step in ('restore','revoke'):
            assert self.view == 'custom'
            plugin = self.packs['custom']['receipt']['pluginId']
            row = self.sql(f"""UPDATE registry_grants SET granted={'true' if step=='restore' else 'false'}
                           WHERE actor_id='{self.actor}' AND conversation_id='{self.group}'
                           AND plugin_id='{plugin}' AND purpose='PUBLIC'""")
            assert row == 'UPDATE 1', row
        else:
            kind = 'custom' if step == 'customAgain' else step
            if kind == 'reset':
                kind = None
            target = None
            if kind:
                a = self.packs[kind]['receipt']
                target = {k:a[k] for k in ('pluginId','version')}
            req = update(self.revision,target)
            status, reply = self.call('PUT', self.url, self.owner, req)
            expected = self.revision + (self.view != kind)
            assert status==200 and reply==dict(requestId=req['requestId'], conversationId=self.group,
                                                revision=expected), (step,status)
            self.view = kind
            self.revision = expected
        view = None
        if self.view:
            r = self.packs[self.view]['receipt']
            view = {k:r[k] for k in ('pluginId','version','packageHash')}
            view.update(purpose='PUBLIC',permissions=[PERMISSION])
        snapshot(self.call,self.group,self.owner,self.revision,view)
        self.records.append(dict(step=step,revision=self.revision,selection=view))
        print('verified',step,'owner revision',self.revision,flush=True)
        return self.revision

    def check_pure(self):
        # Check the registered inventory and all durable dispatch effects for this isolated group.
        group = "conversation_id='"+self.group+"'"
        assert self.sql(f"SELECT count(*) FROM plugin_instances WHERE {group}")=="3"
        for bundle in self.packs.values():
            assert all(item['role']!='BACKEND' for item in bundle['request']['package']['files'])
            registry.public_read(self.call,self.group,self.owner,bundle['request'])
        for table in ('wasm_execution_results','wasm_action_receipts','wasm_action_attempts','plugin_kv'):
            assert self.sql(f"SELECT count(*) FROM {table} WHERE {group}")=='0',table
        print('PASS registered pure UI files and no Wasm execution, receipts, attempts or storage',flush=True)

def run(target,profile='go', *, android=False):
    class Finished(Exception):
        pass
    def setup(*args):
        scenario=Chat(*args,android=android)
        target(scenario)
        scenario.check_pure()
        raise Finished
    registry.exercise = setup
    try:
        tls.run_profile(profile)
    except Finished:
        return
    raise AssertionError('Chat was not exercised')

def smoke(chat):
    for step in ('declarative','custom','revoke','restore','reject','customAgain','reset'):
        chat.action(step)

if __name__=='__main__':
    run(smoke)
