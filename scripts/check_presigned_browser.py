"""Real cross-origin API + presigned S3 HLS browser playback, using private local MinIO.

MinIO stands in for R2; a live Cloudflare account is still required for cloud acceptance.
No existing service is restarted and no public bucket access is granted.
"""
import json
import os
import socket
import subprocess
import time
from pathlib import Path
from uuid import uuid4
import httpx
from playwright.sync_api import sync_playwright


def docker(*args):
    result = subprocess.run(['docker',*args],capture_output=True,text=True,timeout=90)
    if result.returncode:
        raise RuntimeError('Presigned browser test container operation failed (private configuration omitted)')
    return result.stdout


def main():
    for port in (5193, 9000, 4189):
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', port))  # Refuse to interrupt an existing developer service.
    source = json.loads(docker('inspect','waveform-api-1'))[0]
    network = next(iter(source['NetworkSettings']['Networks']))
    suffix = uuid4().hex[:8]
    temporary = Path('.cache').resolve()
    temporary.mkdir(exist_ok=True)
    environment_file = temporary/f'presigned-{suffix}.env'
    proxy_file = temporary/f'presigned-{suffix}.conf'
    store_name = 'waveform-presigned-store-'+suffix
    values = [value for value in source['Config']['Env'] if not value.startswith(('WAVEFORM_AUTO_SEED=','WAVEFORM_WORKER_REQUIRED=','WAVEFORM_API_PUBLIC_URL=','WAVEFORM_MEDIA_DELIVERY=','WAVEFORM_S3_ENDPOINT_URL=','WAVEFORM_S3_ACCESS_KEY=','WAVEFORM_S3_SECRET_KEY=','WAVEFORM_CORS_ORIGINS='))]
    values += ['WAVEFORM_AUTO_SEED=false','WAVEFORM_WORKER_REQUIRED=false','WAVEFORM_API_PUBLIC_URL=http://127.0.0.1:4189','WAVEFORM_MEDIA_DELIVERY=presigned',
        f'WAVEFORM_S3_ENDPOINT_URL=http://{store_name}:9000','WAVEFORM_S3_ACCESS_KEY=waveform-test','WAVEFORM_S3_SECRET_KEY=waveform-test-storage','WAVEFORM_CORS_ORIGINS=["http://localhost:5193"]']
    environment_file.write_text('\n'.join(values)+'\n',encoding='utf-8')
    proxy_file.write_text('server { listen 80; access_log off; location / { proxy_pass http://'+store_name+':9000; proxy_set_header Host $http_host; } }\n',encoding='utf-8')
    names, server = [], None
    try:
        api_name, proxy_name = 'waveform-presigned-api-'+suffix, 'waveform-presigned-s3-'+suffix
        docker('run','-d','--name',store_name,'--network',network,'--tmpfs','/data:rw,size=268435456,uid=10001,gid=10001',
            '-e','MINIO_ROOT_USER=waveform-test','-e','MINIO_ROOT_PASSWORD=waveform-test-storage','-e','MINIO_API_CORS_ALLOW_ORIGIN=http://localhost:5193',
            'waveform-minio','server','/data')
        names.append(store_name)
        # Copy generated catalog objects into isolated storage. Never alter the user's bucket.
        script = '''import time,urllib.request
from pydantic import SecretStr
from waveform.core.config import Settings
from waveform.core.storage import create_storage_client
settings=Settings()
source=create_storage_client(settings)
target_settings=settings.model_copy(update={"s3_endpoint_url":"http://STORE:9000","s3_access_key":SecretStr("waveform-test"),"s3_secret_key":SecretStr("waveform-test-storage")})
for _ in range(60):
    try:
        urllib.request.urlopen("http://STORE:9000/minio/health/live",timeout=2).close();break
    except Exception: time.sleep(1)
else: raise RuntimeError("Isolated storage did not start")
target=create_storage_client(target_settings)
try:
    target.create_bucket(Bucket=settings.s3_bucket)
    for page in source.get_paginator("list_objects_v2").paginate(Bucket=settings.s3_bucket,Prefix="catalog/"):
        for item in page.get("Contents",[]):
            obj=source.get_object(Bucket=settings.s3_bucket,Key=item["Key"])
            try: data=obj["Body"].read()
            finally: obj["Body"].close()
            target.put_object(Bucket=settings.s3_bucket,Key=item["Key"],Body=data,ContentType=obj["ContentType"],Metadata=obj.get("Metadata",{}))
finally: source.close();target.close()
'''.replace('STORE',store_name)
        copied = subprocess.run(['docker','compose','exec','-T','api','python','-'],input=script,capture_output=True,text=True,timeout=120)
        if copied.returncode:
            raise RuntimeError('Isolated catalog object copy failed (private configuration omitted)')
        docker('run','-d','--name',api_name,'--network',network,'--env-file',str(environment_file),'-p','127.0.0.1:4189:8000','waveform-api')
        names.append(api_name)
        docker('run','-d','--name',proxy_name,'--network',network,'-v',str(proxy_file)+':/etc/nginx/conf.d/default.conf:ro','-p','127.0.0.1:9000:80','nginx:1.28.1-alpine')
        names.append(proxy_name)
        environment = {**os.environ,'VITE_API_BASE_URL':'http://127.0.0.1:4189'}
        server = subprocess.Popen(['node','node_modules/vite/bin/vite.js','--host','127.0.0.1','--port','5193','--strictPort'],cwd='apps/web',env=environment,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        for _ in range(60):
            try:
                if httpx.get('http://127.0.0.1:4189/healthz').status_code==200 and httpx.get('http://localhost:5193').status_code==200:
                    break
            except httpx.TransportError:
                pass
            if server.poll() is not None:
                raise RuntimeError('Isolated frontend test server could not start')
            time.sleep(1)
        else:
            raise RuntimeError('Cross-origin test services did not become ready')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel='chrome',headless=True,args=[f'--host-resolver-rules=MAP {store_name} 127.0.0.1','--no-proxy-server'])
            try:
                page = browser.new_page()
                errors, segments = [], []
                page.on('pageerror',lambda error:errors.append(str(error)))
                def response(value):
                    if value.url.startswith(f'http://{store_name}:9000/') and '.ts?' in value.url:
                        segments.append((value.status,value.headers.get('access-control-allow-origin')))
                page.on('response',response)
                page.add_init_script('''const Original=window.AudioContext;window.testAnalyser=null;
                window.AudioContext=class extends Original {createAnalyser(){const a=super.createAnalyser();window.testAnalyser=a;return a}};''')
                page.goto('http://localhost:5193',wait_until='networkidle')
                page.get_by_label('Or use your own demo email').fill(f'cross-origin-{suffix}@waveform.local')
                page.get_by_role('button',name='Continue',exact=True).click()
                page.get_by_role('button',name='Play Still Water',exact=True).first.click()
                page.wait_for_function("document.querySelector('audio').currentTime>.5 && !document.querySelector('audio').paused")
                page.wait_for_function('''()=>{const a=window.testAnalyser;if(!a)return false;const data=new Uint8Array(a.frequencyBinCount);a.getByteFrequencyData(data);return data.some(v=>v>0)}''')
                assert page.locator('audio').get_attribute('crossorigin')=='anonymous'
                assert page.locator('.player-track img').get_attribute('src').startswith(f'http://{store_name}:9000/')
                page.get_by_label('Seek',exact=True).fill('8000')
                page.wait_for_function("document.querySelector('audio').currentTime>=8")
                assert segments and all(status in (200,206) and origin=='http://localhost:5193' for status,origin in segments), segments
                assert not errors,errors
                result = {'separate_api_origin':True,'individually_presigned_segments':True,'private_storage':'isolated MinIO R2-compatible adapter test','cors_origin':'http://localhost:5193','segments_observed':len(segments),'decoded_audio_and_nonzero_analyser':True,'seek':True,'presigned_artwork':True,'page_errors':errors,'live_r2_test':False}
                Path('docs/artifacts/phase-5-presigned-browser-check.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
                print(json.dumps(result,indent=2))
            finally:
                browser.close()
    finally:
        if server:
            server.terminate()
            server.wait(timeout=15)
        for name in reversed(names):
            docker('rm','-f',name)
        environment_file.unlink(missing_ok=True)
        proxy_file.unlink(missing_ok=True)


if __name__=='__main__':
    main()
