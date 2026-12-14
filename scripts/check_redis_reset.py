"""Test loss of a disposable Redis instance; never flush the user's datastore."""
import json
import subprocess
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4
import httpx


def docker(*args, timeout=90):
    result = subprocess.run(['docker', *args], capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError('Disposable Redis validation failed (private configuration omitted)')
    return result.stdout


def main():
    source = json.loads(docker('inspect', 'waveform-api-1'))[0]
    network = next(iter(source['NetworkSettings']['Networks']))
    suffix = uuid4().hex[:10]
    cache, api_name = 'waveform-test-cache-'+suffix, 'waveform-test-api-'+suffix
    names = []
    temporary = Path('.cache').resolve()
    temporary.mkdir(exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=temporary, suffix='.env', delete=False) as handle:
        path = Path(handle.name)
        for value in source['Config']['Env']:
            if not value.startswith(('WAVEFORM_REDIS_URL=', 'WAVEFORM_AUTO_SEED=', 'WAVEFORM_WORKER_REQUIRED=', 'WAVEFORM_REDIS_REQUIRED=')):
                handle.write(value+'\n')
        handle.write(f'WAVEFORM_REDIS_URL=redis://{cache}:6379/0\nWAVEFORM_AUTO_SEED=false\nWAVEFORM_WORKER_REQUIRED=false\nWAVEFORM_REDIS_REQUIRED=false\n')
    try:
        docker('run', '-d', '--name', cache, '--network', network, 'redis:7.4.2-bookworm', 'redis-server', '--save', '', '--appendonly', 'no')
        names.append(cache)
        docker('run', '-d', '--name', api_name, '--network', network, '--env-file', str(path), '-p', '127.0.0.1:4187:8000', 'waveform-api')
        names.append(api_name)
        with httpx.Client(base_url='http://127.0.0.1:4187', timeout=90) as client:
            for _ in range(60):
                try:
                    if client.get('/healthz').status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(1)
            else:
                raise RuntimeError('Disposable API did not start')
            identity = client.post('/auth/login', json={'email':f'cache-reset-{suffix}@waveform.local'}).json()
            headers = {'Authorization':'Bearer '+identity['access_token']}
            def play():
                response = client.post('/aura/play', headers=headers, json={'text':'calming peaceful music','consent':True})
                assert response.status_code == 200
                return response.json()
            baseline = play()
            assert play()['trace']['cache'] == 'hit'
            track_id = baseline['queue'][0]['id']
            assert client.put('/library/'+track_id, headers=headers, json={'saved':True}).status_code == 200
            docker('stop', cache)
            assert client.get('/healthz').status_code == 200
            assert client.get('/readyz').status_code == 200  # Explicit cloud fallback policy.
            outage = play()
            assert outage['queue'] and outage['trace']['rate_limit'] == 'local_fallback'
            assert client.get('/library', headers=headers).json()['total'] == 1
            docker('start', cache)
            assert docker('exec', cache, 'redis-cli', 'DBSIZE').strip() == '0'
            restored = client.get('/home', headers=headers).json()
            assert [track['id'] for track in restored['current_queue']] == [track['id'] for track in outage['queue']]
            assert play()['trace']['cache'] == 'miss'
            # Reconstruct/consume jobs through the laptop operator after broker state loss.
            docker('run', '--rm', '--network', network, '--env-file', str(path), 'waveform-worker',
                   'python', '-m', 'waveform_worker.operator', '--timeout', '180', timeout=240)
            assert client.get('/catalog/status').json()['ready_count'] == 12
            result = {'disposable_cache_restarted_empty':True,'database_queue_and_library_preserved':True,
                      'outage_ranking_and_local_limits':True,'worker_optional_readiness':True,
                      'operator_reconstructed_and_verified_12_tracks':True,'existing_redis_flushed':False}
            Path('docs/artifacts/phase-5-cache-reset-check.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')
            print(json.dumps(result, indent=2))
    finally:
        for name in reversed(names):
            docker('rm', '-f', name)  # Only generated test containers; no volumes or production datastore.
        path.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
