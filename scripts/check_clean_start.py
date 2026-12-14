"""Fresh isolated stack with volatile test storage and no container internet access."""
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4
import httpx


def command(args, timeout=120):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError('Isolated startup command failed; user stack was not modified')
    return result.stdout


def main():
    project = 'waveform-validation-'+uuid4().hex[:8]
    temporary = Path('.cache').resolve()
    temporary.mkdir(exist_ok=True)
    path = temporary/(project+'.json')
    config = json.loads(command(['docker','compose','config','--format','json']))
    config.pop('volumes', None)
    config['name'] = project
    config['networks'] = {'default':{'internal':True},'edge':{}}
    for name, service in config['services'].items():
        service.pop('build', None)
        service.pop('container_name', None)
        service['restart'] = 'no'
        if name in ('api','minio-init'):
            service['image'] = 'waveform-api'
        elif name == 'worker':
            service['image'] = 'waveform-worker'
        elif name in ('web','minio'):
            service['image'] = 'waveform-'+name
        environment = service.get('environment', {})
        if 'WAVEFORM_ENVIRONMENT' in environment:
            environment.update(WAVEFORM_ENVIRONMENT='local', WAVEFORM_GEMINI_API_KEY='',
                WAVEFORM_DATABASE_URL='postgresql+asyncpg://waveform:waveform-test@postgres:5432/waveform',
                WAVEFORM_S3_ACCESS_KEY='waveform-test', WAVEFORM_S3_SECRET_KEY='waveform-test-storage',
                WAVEFORM_JWT_SIGNING_KEY='waveform-isolated-test-login-key-123456789',
                WAVEFORM_MEDIA_SIGNING_KEY='waveform-isolated-test-media-key-123456789',
                WAVEFORM_CORS_ORIGINS='["http://127.0.0.1:4193"]')
        if name == 'postgres':
            environment['POSTGRES_PASSWORD'] = 'waveform-test'
            service['volumes'] = [mount for mount in service.get('volumes', []) if mount['type']=='bind']
            service['tmpfs'] = ['/var/lib/postgresql/data:rw,size=268435456']
        if name == 'minio':
            environment.update(MINIO_ROOT_USER='waveform-test', MINIO_ROOT_PASSWORD='waveform-test-storage', MINIO_API_CORS_ALLOW_ORIGIN='http://127.0.0.1:4193')
            service.pop('volumes', None)
            service['tmpfs'] = ['/data:rw,size=268435456,uid=10001,gid=10001']
        if name == 'redis':
            service.pop('volumes', None)
            service['command'] = ['redis-server','--save','','--appendonly','no']
        if name == 'nginx':
            # Only the gateway needs a host-facing network; inference/ingestion stay offline.
            service['networks'] = {'default':None,'edge':None}
            service['ports'] = [{'target':80,'published':'4193','host_ip':'127.0.0.1','protocol':'tcp'}]
    path.write_text(json.dumps(config), encoding='utf-8')
    compose = ['docker','compose','-p',project,'-f',str(path)]
    try:
        command([*compose,'up','-d','--no-build','--wait','--wait-timeout','180'], timeout=210)
        command([*compose,'exec','-T','api','python','-m','waveform.seed','--wait','--timeout','300'], timeout=330)
        with httpx.Client(base_url='http://127.0.0.1:4193', timeout=30) as client:
            assert client.get('/api/readyz').json()['status'] == 'ready'
            tracks = client.get('/api/catalog/tracks').json()['tracks']
            assert len(tracks) == 12
        command([sys.executable,'scripts/smoke_live.py','--api','http://127.0.0.1:4193/api','--web','http://127.0.0.1:4193','--demo','--browser'], timeout=90)
        result = {'fresh_database_and_bucket':True,'api_and_worker_external_network_disabled':True,
            'no_remote_ai_key':True,'tracks_ingested':12,'browser_audio_and_analyser':True,
            'user_stack_modified':False,'persistent_test_volumes_created':False}
        Path('docs/artifacts/phase-5-clean-start-check.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(result,indent=2))
    finally:
        # Generated project only; its tmpfs data is explicitly disposable test state.
        command([*compose,'down'], timeout=90)
        path.unlink(missing_ok=True)


if __name__ == '__main__':
    main()
