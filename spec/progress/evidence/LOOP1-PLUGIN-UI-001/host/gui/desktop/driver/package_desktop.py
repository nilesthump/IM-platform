"""Package actual Chat with a private loopback origin and app ID for the test profile."""
import hashlib, json, os, secrets, shutil, socket, subprocess as sp, sys, tempfile
from pathlib import Path

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    app = Path('clients/desktop')
    output = Path(sys.argv[1]).resolve()
    output.mkdir(exist_ok=False)
    target = Path('H:/.codex/toolchains/client-gui/target/x86_64-pc-windows-msvc/release/im-client-storage.exe')
    rev = sp.check_output(['git','rev-parse','HEAD'],text=True).strip()
    tracked = ['clients/desktop','clients/shared']
    sp.run(['git','diff','--exit-code','HEAD','--',*tracked],check=True)
    assert not sp.check_output(['git','ls-files','--others','--exclude-standard','--',*tracked])
    name = 'im.platform.chatqa' + secrets.token_hex(6)
    with socket.socket() as tmp:
        tmp.bind(('127.0.0.1',0))
        port = tmp.getsockname()[1]
    assert 1024 < port < 65536 and port != 8443
    for base in ['APPDATA','LOCALAPPDATA']:
        assert not (Path(os.environ[base])/name).exists()
    sp.run(['npm.cmd','run','build'],cwd=app,check=True)
    with tempfile.TemporaryDirectory(dir=app/'node_modules',prefix='chat-web-assets-') as temp:
        web = Path(temp)/'ui'
        shutil.copytree(app/'dist', web)
        paths = [p for p in web.rglob('workspace.js') if p.read_bytes().count(b'https://localhost:8443')]
        assert len(paths)==1
        workspace=paths[0]
        old=workspace.read_bytes()
        assert old.count(b'https://localhost:8443')==1
        original=sha(workspace)
        workspace.write_bytes(old.replace(b'https://localhost:8443',f'https://localhost:{port}'.encode()))
        cfg = dict(identifier=name, build=dict(frontendDist='../node_modules/'+web.parent.name+'/ui',beforeBuildCommand=None))
        config = output/'profile.json'
        config.write_text(json.dumps(cfg))
        sp.run([sys.executable,'-Xutf8','-B','tests/clients/gui/native.py','package',
                '--no-bundle','--config',str(config)],check=True)
        sp.run(['git','diff','--exit-code','HEAD','--',*tracked],check=True)
        exe = output/target.name
        shutil.copyfile(target,exe)
        assert sha(exe)==sha(target)
        doc = dict(candidate=rev, sha256=sha(exe), platform='x86_64-pc-windows-msvc', identifier=name,port=port,
                   endpointAsset=workspace.relative_to(web).as_posix(),original=original, isolated=sha(workspace))
        (output/'build.json').write_text(json.dumps(doc,indent=2)+'\n')
        print(json.dumps(doc))

if __name__=='__main__':
    main()
