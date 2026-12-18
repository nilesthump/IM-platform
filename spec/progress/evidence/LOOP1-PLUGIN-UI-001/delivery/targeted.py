from pathlib import Path
import sys, json
assert Path.cwd().as_posix() == 'H:/.codex/worktrees/u/IM-platform'
sys.path.insert(0,str(Path.cwd()/'tests/e2e'))
import go_tls_messaging as tls, registry_tls as registry, render_tls as render
from functools import partial

class Checked(Exception):
    pass

def setup(profile,port,context,sql,users,tokens,conv,compose,pipe,change_core):
    call=partial(registry.exchange,port,context)
    custom=next(x for x in registry.SURFACE['positive'] if x['name']=='custom')
    manifest=custom['request']['package']['manifest']
    plugin=manifest['pluginId']
    key=f"decode('{manifest['signerKey']}','base64')"
    sql(f"""INSERT INTO registry_keys(public_key) VALUES ({key});
            INSERT INTO registry_publishers(plugin_id,publisher_id,public_key) VALUES ('{plugin}','{users[1]}',{key})""")
    smoke(profile,port,context,call,sql,users,tokens,compose,pipe,change_core,custom)
    raise Checked

def run(profile):
    registry.exercise=setup
    try:
        tls.run_profile(profile)
    except Checked:
        print("PASS targeted HTTPS checks",profile,flush=True)
    else:
        raise AssertionError('Did not run targeted checks')

def smoke(profile,port,context,call,sql,users,tokens,compose,pipe,change_core,custom):
    def auth(path,data):
        client=registry.http.client.HTTPSConnection('localhost',port,context=context,timeout=12)
        try:
            client.request('POST','/v1/auth/'+path,json.dumps(data).encode(),{'Content-Type':'application/json'})
            with client.getresponse() as res:
                return res.status,json.loads(res.read())
        finally:
            client.close()
    # Create a separate real DESKTOP login to verify wrong client type.
    fixture='contracts/fixtures/auth-user-friend/positive.json'
    signup=tls.fixture(fixture,'registration-and-authorized-user-search')['steps'][0]['request']['body']
    user=dict(signup,username='renderDesktop')
    registry.check(auth('register',user)[0]==201,'registration')
    login=tls.fixture(fixture,'same-slot-login-replaces-only-that-slot')['steps'][0]['request']['body']
    creds=dict(login,username=user['username'],password=user['password'],clientType='DESKTOP')
    desktop=auth('login',creds)[1]['tokens']['accessToken']
    render.exercise(profile,port,context,call,sql,users,tokens,compose,pipe,change_core,desktop)
run(sys.argv[1])
