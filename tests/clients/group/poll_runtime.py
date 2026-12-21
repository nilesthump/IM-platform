"""Drive the same signed Chat scenario on one disposable Compose profile per GUI run."""
import json
import secrets
import subprocess as sp
import sys
import time
from functools import partial
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path.cwd()
if not __debug__ or not (ROOT/'tests/e2e/go_tls_messaging.py').is_file():
    raise RuntimeError("Run at repository root with assertions enabled")
sys.path.insert(0, str(ROOT/'tests/e2e'))
import fixture_tls as fixtures
import go_tls_messaging as tls
import registry_tls as registry
from presentation_tls import request_id, snapshot
from surface_runtime import canon_uuid, digest

STEPS = ('declarative', 'custom', 'revoke', 'restore', 'echo', 'poll',
         'selected', 'counted', 'withdraw', 'restoreVote', 'upgrade')


def member(site, context, owner):
    login = dict(username='field'+secrets.token_hex(6), password='Field7!'+secrets.token_hex(15))
    request = Request(site+'/v1/auth/register', headers={'Content-Type': 'application/json'},
                      data=json.dumps(dict(login, displayName='Rowan')).encode())
    with urlopen(request, context=context, timeout=10) as response:
        assert response.status == 201
        login['userId'] = canon_uuid(json.load(response)['user']['userId'])
    request = Request(site+'/v1/friends/'+login['userId'], method='PUT',
                      headers={'Authorization': 'Bearer '+owner, 'Content-Type': 'application/json'})
    with urlopen(request, context=context, timeout=10) as response:
        assert response.status in (200, 201) and login['userId'] in json.load(response)['memberUserIds']
    return login


class Chat:
    def __init__(self, profile, port, context, sql, users, tokens, direct, compose, pipe, change_core):
        self.profile, self.port, self.context = profile, port, context
        self.site = f'https://localhost:{port}'
        self.sql, self.compose, self.pipe = sql, compose, pipe
        self.call = partial(registry.exchange, port, context)
        self.owner, self.witness = tokens[:2]
        self.accounts = {'A': member(self.site, context, self.owner)}
        self.actor = self.accounts['A']['userId']
        status, created = self.call('POST', '/v1/groups', self.owner,
                                    {'requestId': request_id(), 'memberUserIds': [self.actor, users[1]]})
        assert status == 201
        self.group = canon_uuid(created['conversationId'])
        self.scope = f"conversation_id='{self.group}'"
        self.revision, self.view, self.records = 0, None, []
        self.observer = {'before': self.host_tcp()}
        self.samples = fixtures.install(self.call, sql, self.group, users, tokens, change_core, pure_only=True)
        self.packages = {name: dict(fixtures.identity(req), packageHash=req['packageHash'],
                                    purpose=fixtures.purpose(req), rendererHash=fixtures.renderer_hash(req))
                         for name, req in self.samples.items()}
        snapshot(self.call, self.group, self.owner, 0, None)

    def damage_vote_receipt(self):
        # One disposable project, one known group and one ballot. Configure
        # before WSS opens. Reloading during a vote would also drop live sockets.
        service = 'tls-'+self.profile
        admin = 'http://127.0.0.1:2019'
        config = json.loads(self.compose('exec', '-T', service, 'wget', '-qO-', admin+'/config/'))
        server, = [s for s in config['apps']['http']['servers'].values() if ':443' in s['listen']]
        site, = [r for r in server['routes'] if r.get('match') == [{'host': ['localhost']}]]
        # Keep both the enclosing request filters and the exact gateway proxy.
        branch, = [r for r in site['handle'][0]['routes'] if 'match' not in r]
        routes = branch['handle'][0]['routes']
        original, = routes
        proxy, = original['handle']
        assert proxy['handler'] == 'reverse_proxy' and 'handle_response' not in proxy
        assert proxy['upstreams'] == [{'dial': f'gateway-{self.profile}:8080'}]
        uuid = '-'.join('[a-f0-9]'*n for n in (8, 4, 4, 4, 12))
        path = f'^/v1/groups/{self.group}/messages/{uuid}/poll$'
        match = dict(method=['POST'], expression="{http.request.orig_uri}.matches('"+path+"')")
        # Only replace a successful upstream receipt. No response headers
        # carrying the original length or encoding are copied to the new body.
        damaged = dict(handler='static_response', status_code=200, body='{}',
                       headers={'Cache-Control': ['no-store'], 'Content-Type': ['application/json']})
        on_success = dict(match={'status_code': [200]}, routes=[dict(handle=[damaged])])
        routes.insert(0, dict(match=[match], handle=[dict(proxy, handle_response=[on_success])], terminal=True))
        self.pipe(['exec', '-T', service, 'wget', '-qO-', '--header=Content-Type: application/json',
                   '--post-file=/dev/stdin', admin+'/load'], data=json.dumps(config).encode())
        assert json.loads(self.compose('exec', '-T', service, 'wget', '-qO-', admin+'/config/')) == config
        self.observer['receiptFault'] = dict(group=self.group, method='POST', upstreamStatus=200,
                                             body='{}', routeSHA256=digest(json.dumps(routes[0], sort_keys=True).encode()))

    def host_tcp(self):
        # Plugin Host has a dedicated network namespace. Both lifecycle preflight and
        # dispatch require an HTTP run and a successful claim before worker execution.
        service = 'plugin-host-'+self.profile
        container = self.compose('ps', '-q', service).decode().strip()
        raw = self.compose('exec', '-T', service, 'cat', '/proc/net/snmp', '/proc/1/stat').decode()
        lines = raw.splitlines()
        header, values = [line.split()[1:] for line in lines if line.startswith('Tcp:')]
        tcp = dict(zip(header, map(int, values), strict=True))
        assert container and lines[-1].startswith('1 (')
        return dict(container=container, start=lines[-1].rsplit(')', 1)[1].split()[19],
                    **{k: tcp[k] for k in ('ActiveOpens', 'PassiveOpens', 'CurrEstab', 'InSegs', 'OutSegs')})

    def candidates(self, seq):
        # The first join in both dispatchers excludes non-BUSINESS before either
        # can enqueue a task. Count this upper bound without other grant filters.
        return json.loads(self.sql(f"""SELECT json_object_agg(i.plugin_id,a.execution_type='BUSINESS')
          FROM messages m JOIN outbox_events o ON o.message_id=m.server_message_id
          JOIN wasm_event_sources s ON s.event_id=o.event_id
          JOIN plugin_instances i ON i.conversation_id=s.conversation_id AND i.status='ENABLED'
          JOIN plugin_artifacts a ON a.plugin_id=i.plugin_id AND a.version=i.active_version
          WHERE m.conversation_id='{self.group}' AND m.seq={seq} AND s.actor_id='{self.actor}'"""))

    def pure_window(self):
        # Do not infer absence of transient work from empty durable tables. Observe
        # two distinct, live scanner starts after the real message has committed.
        assert self.sql(f"""SELECT count(*) FROM messages WHERE {self.scope} AND seq=1
                AND text_body='Morning walk.' AND sender_id='{self.actor}'""") == '1'
        lower = self.sql('SELECT clock_timestamp()')
        scans = []
        end = time.monotonic()+15
        while len(scans) < 2:
            observed = self.sql(f"""SELECT max(query_start) FROM pg_stat_activity
                    WHERE datname=current_database() AND pid<>pg_backend_pid()
                    AND query_start>'{lower}' AND query ILIKE '%wasm_event_sources%'
                    AND query ILIKE '%plugin_artifacts%' AND query ILIKE '%plugin_subscriptions%'""")
            if observed:
                lower = observed
                scans.append(observed)
            assert time.monotonic() < end, 'live source scans not observed'
        pure = self.candidates(1)
        assert pure == {self.packages[k]['pluginId']: False for k in ('declarative', 'custom')}
        before, current = self.observer['before'], self.host_tcp()
        assert before['CurrEstab'] == 0 and before == current, (before, current)
        self.observer.update(scans=scans, pure=current, eligible=pure)
        fixtures.counts(self.sql, self.group, self.samples)

    def effects(self, expected, keys):
        end = time.monotonic()+20
        while int(self.sql(f"""SELECT count(*) FROM wasm_execution_results
                 WHERE {self.scope} AND outcome='success'""")) < expected:
            assert time.monotonic() < end, 'worker executions did not converge'
            time.sleep(.1)
        counts = fixtures.counts(self.sql, self.group, self.samples)
        for name, runs, actions, stored in [('echo', 3, 1, 0), ('poll', expected-3, 1+keys, keys)]:
            x = counts[name]
            assert (x['executions'], x['actions'], x['storage'], x['claims']) == (runs, actions, stored, 0), x
        return counts

    def check_messages(self):
        rows = json.loads(self.sql(f"""SELECT json_agg(json_build_array(seq,kind,coalesce(text_body,fallback_text),
              sender_id,server_message_id) ORDER BY seq) FROM messages WHERE {self.scope}"""))
        expected = ['Morning walk.', '/echo Hello', 'Echo: Hello', '/poll 午餐', '午餐 · 米饭 / 面条']
        assert [r[:4] for r in rows] == [[i,'PLUGIN' if i == 5 else 'TEXT',text,self.actor]
                                          for i, text in enumerate(expected, 1)], rows
        return canon_uuid(rows[-1][4])

    def consent(self, name, enabled):
        package = self.packages[name]
        field = 'consented' if name == 'poll' else 'granted'
        row = self.sql(f"""UPDATE registry_grants SET {field}={enabled} WHERE {self.scope}
                AND actor_id='{self.actor}' AND plugin_id='{package['pluginId']}'
                AND version='1.0.0' AND purpose='{package['purpose']}' AND {field}<>{enabled}""")
        assert row == 'UPDATE 1', row

    def check_vote(self):
        assert self.sql(f"SELECT count(*) FROM poll_votes WHERE {self.scope}") == '1'
        assert self.sql(f"""SELECT count(*) FROM poll_votes v
              JOIN poll_vote_attempts a USING(conversation_id,message_id,actor_id,request_id)
              JOIN wasm_action_receipts r USING(conversation_id,plugin_id,version,event_id)
              JOIN plugin_kv k USING(conversation_id,plugin_id)
              WHERE v.message_id='{self.mid}' AND v.actor_id='{self.actor}' AND v.version='1.0.0'
                AND v.choice=1 AND r.action='record_vote' AND k.value=to_jsonb(v.choice)
                AND k.key='poll/'||v.message_id||'/'||v.actor_id""") == '1'
        outcomes = self.sql(f"""SELECT string_agg(outcome,',' ORDER BY attempt_id)
                    FROM poll_vote_attempts WHERE {self.scope}""").split(',')
        assert outcomes == ['accepted'], outcomes
        rid = request_id()
        path = f'/v1/groups/{self.group}/messages/{self.mid}/poll?requestId={rid}'
        status, body = self.call('GET', path, self.owner)
        assert status == 200 and body['counts'] == [0, 1] and body['ownVote'] == 'NONE'
        self.observer['vote'] = dict(outcomes=outcomes, counts=body['counts'], observerVote=body['ownVote'])

    def action(self, step):
        assert len(self.records) < len(STEPS) and step == STEPS[len(self.records)], step
        print('Checking', self.profile, step, flush=True)
        if step == 'echo':
            self.pure_window()
            fixtures.install_instances(self.call, self.sql, self.group, self.owner,
                                       self.samples, ('echo', 'poll'))
        if step in ('declarative', 'custom', 'echo'):
            self.view = fixtures.select(self.call, self.group, self.owner, self.witness,
                                        self.samples[step], self.revision)
            self.revision += 1
        elif step in ('revoke', 'restore'):
            self.consent('custom', step == 'restore')
        elif step == 'poll':
            assert self.sql(f"""SELECT count(*) FROM messages WHERE {self.scope} AND seq=3
                       AND text_body='Echo: Hello' AND sender_id='{self.actor}'""") == '1'
            active = self.host_tcp()
            pure = self.observer['pure']
            assert all(active[k] == pure[k] for k in ('container', 'start'))
            assert all(active[k] > pure[k] for k in ('PassiveOpens', 'InSegs', 'OutSegs'))
            positive = self.candidates(2)
            assert positive == {self.packages[k]['pluginId']: k in ('echo', 'poll')
                                for k in ('declarative', 'custom', 'echo', 'poll')}
            self.observer.update(positive=positive, business=active)
        elif step == 'selected':
            self.mid = self.check_messages()
            assert self.sql(f"SELECT count(*) FROM poll_vote_attempts WHERE {self.scope}") == '0'
            assert self.sql(f"SELECT count(*) FROM poll_votes WHERE {self.scope}") == '0'
        elif step in ('withdraw', 'restoreVote'):
            self.consent('poll', step == 'restoreVote')
        elif step == 'upgrade':
            self.check_vote()
            fixtures.manage(self.call, self.group, self.owner, self.samples['upgrade'], 'UPGRADE', 1)
            old = self.packages['poll']
            rid = request_id()
            path = f'/v1/conversations/{self.group}/messages/{self.mid}/plugin-history?requestId={rid}'
            ref = dict(pluginId=old['pluginId'], pluginVersion='1.0.0', rendererRef=old['rendererHash'],
                       fallbackText='午餐 · 米饭 / 面条')
            assert self.call('GET', path, self.owner) == (200, dict(requestId=rid, messageId=self.mid,
                                                                    conversationId=self.group, seq=5, plugin=ref))
        snapshot(self.call, self.group, self.owner, self.revision, self.view)
        if step == 'selected':
            counts = self.effects(5, 0)
        elif step in ('counted', 'withdraw', 'restoreVote', 'upgrade'):
            counts = self.effects(6, 1)
            if step == 'counted':
                self.check_vote()
        else:
            counts = fixtures.counts(self.sql, self.group, self.samples)
        instances = json.loads(self.sql(f"""SELECT json_object_agg(i.plugin_id,
                json_build_array(i.active_version, l.revision)) FROM plugin_instances i
                JOIN plugin_lifecycle l USING(conversation_id,plugin_id)
                WHERE {self.scope} AND i.status='ENABLED'"""))
        expected = {self.packages[name]['pluginId']: ['1.0.1', 2] if step == 'upgrade' and name == 'poll'
                    else ['1.0.0', 1] for name in counts if self.revision >= 3 or name in ('declarative', 'custom')}
        assert instances == expected, instances
        self.records.append(dict(step=step, revision=self.revision, selection=self.view,
                                 instances=instances, counts=counts))
        return self.revision


def run(profile, target, *, damage_receipt=False):
    """Invoke target(chat) synchronously. Return only public observations after cleanup."""
    assert profile in ('go', 'java')
    source = sp.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    summary = {}

    class Finished(Exception):
        pass

    def setup(*args):
        chat = Chat(*args)
        chat.damage_receipt = damage_receipt
        if damage_receipt:
            chat.damage_vote_receipt()
        target(chat)
        assert tuple(r['step'] for r in chat.records) == STEPS
        assert chat.check_messages() == chat.mid
        chat.effects(6, 1)
        assert chat.sql(f"SELECT count(*) FROM poll_vote_attempts WHERE {chat.scope}") == '1'
        summary.update(task='LOOP1-PLUGIN-FIX-001', source=source, profile=profile, group=chat.group,
                       actor=chat.actor, message=chat.mid, steps=chat.records, packages=chat.packages,
                       observer=chat.observer)
        raise Finished

    # Same single-project interception as surface_runtime. Stop before the
    # independent protocol suite installs its own overlapping Registry fixtures.
    original = registry.exercise
    registry.exercise = setup
    try:
        tls.run_profile(profile)
    except Finished:
        return summary
    finally:
        registry.exercise = original
    raise AssertionError('Chat was never invoked')
