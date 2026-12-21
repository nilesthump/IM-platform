"""Build once and capture the same real Edge application on both backends."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import platform
import runpy
import subprocess as sp
import sys
import tempfile
import time

from surface_tls import ROOT, HERE, install, pin, artifact_hash
from poll_runtime import run, STEPS, digest


def observe(chat, build, out):
    install(chat, build)
    with tempfile.TemporaryDirectory(prefix='poll-control-') as folder:
        spec = dict(host=chat.site, group=chat.group, login=chat.accounts['A'], out=str(out),
                    control=folder, packages=chat.packages, damageReceipt=chat.damage_receipt,
                    pins=[pin(chat, h) for h in ('localhost', 'render.localhost')])
        with ThreadPoolExecutor(max_workers=1) as pool:
            runner = pool.submit(sp.run, ['node', str(HERE/'poll_browser.mjs')], input=json.dumps(spec).encode(),
                                 check=True, creationflags=sp.CREATE_NO_WINDOW, timeout=450)
            for index, step in enumerate(STEPS):
                request = Path(folder)/f'{index}.request'
                deadline = time.monotonic()+105
                while not request.exists() and not runner.done() and time.monotonic() < deadline:
                    time.sleep(.1)
                if runner.done():
                    runner.result()
                assert request.read_text() == step
                revision = chat.action(step)
                marker = request.with_suffix('.writing')
                marker.write_text(str(revision))
                marker.rename(request.with_suffix('.ready'))
            runner.result()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('--profile', choices=['go', 'java', 'both'], default='both')
    parser.add_argument('--damage-receipt', action='store_true',
                        help='Discard only the successful vote receipt fields after upstream submission')
    args = parser.parse_args()
    root = args.out.resolve()
    assert root != ROOT and ROOT not in root.parents
    root.mkdir(exist_ok=False)
    source = sp.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()

    def clean():
        assert not sp.check_output(['git', 'status', '--porcelain'])
        assert sp.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() == source

    clean()
    with tempfile.TemporaryDirectory(prefix='poll-web-') as temp:
        build = runpy.run_path(str(HERE/'verify.py'))['build_web'](ROOT, Path(temp))
        expected = artifact_hash(build)
        for profile in (['go', 'java'] if args.profile == 'both' else [args.profile]):
            out = root/profile
            out.mkdir()
            summary = run(profile, lambda chat: observe(chat, build, out), damage_receipt=args.damage_receipt)
            clean()
            assert source == summary['source'] and expected == artifact_hash(build)
            manifest = (out/'browser.json').read_bytes()
            record = json.loads(manifest)
            assert record['status'] == 'PASS'
            if args.damage_receipt:
                assert record['damagedMessage'] == summary['message']
            for shot in record['screenshots']:
                assert digest((out/shot['file']).read_bytes()) == shot['sha256']
            summary.update(build=expected, system=platform.platform(), browserReceipt=digest(manifest),
                           browser=record['browser'], python=platform.python_version(),
                           node=sp.check_output(['node', '--version'], text=True).strip())
            (out/'verified.json').write_text(json.dumps(summary, indent=2), encoding='utf8', newline='\n')
            print('PASS Edge', profile, expected, len(record['screenshots']), 'frames', flush=True)


if __name__ == '__main__':
    main()
