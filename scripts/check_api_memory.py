"""Measure the actual API image in a disposable 512 MiB container on the local stack."""
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4
import httpx


def docker(*args):
    result = subprocess.run(['docker', *args], capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise RuntimeError('Docker memory validation operation failed (private configuration omitted)')
    return result.stdout


def main():
    source = json.loads(docker('inspect', 'waveform-api-1'))[0]
    network = next(iter(source['NetworkSettings']['Networks']))
    name = 'waveform-memory-'+uuid4().hex[:10]
    temporary = Path('.cache').resolve()
    temporary.mkdir(exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=temporary, suffix='.env', delete=False) as handle:
        path = Path(handle.name)
        for value in source['Config']['Env']:
            if not value.startswith(('WAVEFORM_AUTO_SEED=', 'WAVEFORM_WORKER_REQUIRED=')):
                handle.write(value+'\n')
        handle.write('WAVEFORM_AUTO_SEED=false\nWAVEFORM_WORKER_REQUIRED=false\n')
    started = False
    try:
        docker('run', '-d', '--rm', '--name', name, '--label', 'waveform.validation=memory', '--memory', '512m', '--memory-swap', '512m',
               '--network', network, '--env-file', str(path), '-p', '127.0.0.1:4184:8000', 'waveform-api')
        started = True
        with httpx.Client(base_url='http://127.0.0.1:4184', timeout=90) as client:
            for _ in range(60):
                try:
                    if client.get('/healthz').status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('Constrained API did not start')
            response = client.post('/auth/login', json={'email':f'memory-{uuid4().hex}@waveform.local'})
            response.raise_for_status()
            headers = {'Authorization':'Bearer '+response.json()['access_token']}
            # Force embedding-anchor inference at the maximum accepted mood-input length.
            text = ('a silver horizon floating over a quiet unfamiliar constellation '*10)[:500]
            def inference(_):
                response = client.post('/aura/play', json={'text':text,'consent':True}, headers=headers)
                if response.status_code != 200:
                    raise RuntimeError(f'Constrained inference failed: HTTP {response.status_code}')
                assert response.json()['queue']
            inference(0)
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(inference, range(8)))
            peak = int(docker('exec', name, 'cat', '/sys/fs/cgroup/memory.peak').strip())
            events = docker('exec', name, 'cat', '/sys/fs/cgroup/memory.events')
            assert 'oom_kill 0' in events and peak < 512*1024*1024
            result = {'limit_mib':512,'peak_bytes':peak,'peak_mib':round(peak/1024/1024,2),'max_input_characters':500,'concurrent_clients':4,'requests':9,'oom_kills':0,'embedding_version':'minilm-1110a243-quint8-avx2-mean-v1','scope':'Local Docker cold/warm API with real Postgres/Redis/MinIO; not a Render load benchmark'}
            Path('docs/artifacts/phase-5-memory-check.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
            print(json.dumps(result, indent=2))
    finally:
        if started:
            docker('stop', name)  # --rm removes only this generated test container; no volumes.
        path.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
