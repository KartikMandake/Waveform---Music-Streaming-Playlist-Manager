import json
import ssl
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from pydantic import ValidationError

from waveform.auth.oidc import OIDCProvider
from waveform.catalog.media import issue_token, media_url, rewrite_playlist, verify_token
from waveform.core.config import Settings
from waveform.core.engine import database_engine


@pytest.mark.asyncio
async def test_resources_builds_traced_redis_without_forwarding_tracer_to_connection_pool():
    from waveform.core.resources import Resources
    resources = Resources(Settings())
    assert 'tracer' not in resources.redis.connection_pool.connection_kwargs
    assert resources.redis.tracer is resources.tracer
    await resources.close()


@pytest.fixture
def identity(monkeypatch):
    settings = Settings(oidc_issuer='https://accounts.google.com', oidc_client_id='waveform-client', frontend_origin='https://waveform.example')
    provider = OIDCProvider(settings)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update(kid='test-key', use='sig')
    provider.discover = AsyncMock(return_value={'authorization_endpoint':'https://identity.example/authorize', 'token_endpoint':'https://identity.example/token', 'jwks_uri':'https://identity.example/keys'})
    provider.signing_keys = AsyncMock(return_value=[jwk])
    claims = {'iss':settings.oidc_issuer, 'aud':settings.oidc_client_id, 'sub':'verified-subject',
        'email':'listener@example.com', 'email_verified':True, 'iat':int(time.time()), 'exp':int(time.time())+300, 'nonce':'n'*43}
    sent = []
    response = {}
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, data):
            sent.append(data)
            return SimpleNamespace(raise_for_status=lambda:None, json=lambda:response)
    monkeypatch.setattr('waveform.auth.oidc.httpx.AsyncClient', Client)
    return provider, key, claims, sent, response


@pytest.mark.asyncio
async def test_pkce_exchange_and_authorization_are_bound_to_fixed_frontend(identity):
    provider, key, claims, sent, response = identity
    response['id_token'] = jwt.encode(claims, key, algorithm='RS256', headers={'kid':'test-key'})
    assert (await provider.exchange('one-use-code', 'v'*43, 'n'*43))['sub'] == 'verified-subject'
    assert sent[0]['code_verifier'] == 'v'*43
    assert sent[0]['redirect_uri'] == 'https://waveform.example/auth/callback'
    url = await provider.authorize('c'*43, 's'*43, 'n'*43)
    params = parse_qs(urlsplit(url).query)
    assert params['code_challenge_method'] == ['S256']
    assert params['state'] == ['s'*43] and params['nonce'] == ['n'*43]


@pytest.mark.asyncio
@pytest.mark.parametrize('change', [
    {'iss':'https://evil.example'}, {'aud':'other-client'}, {'exp':1}, {'nonce':'wrong'},
    {'email_verified':False}, {'azp':'other-client'}, {'sub':''}, {'aud':['waveform-client','other']},
])
async def test_invalid_identity_claims_are_rejected_without_private_error(identity, change):
    provider, key, claims, _, response = identity
    response['id_token'] = jwt.encode({**claims, **change}, key, algorithm='RS256', headers={'kid':'test-key'})
    with pytest.raises(HTTPException) as error:
        await provider.exchange('private-code', 'v'*43, 'n'*43)
    assert error.value.status_code == 401
    assert 'private-code' not in error.value.detail


@pytest.mark.asyncio
async def test_untrusted_signing_key_is_rejected(identity):
    provider, _, claims, _, response = identity
    forged = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    response['id_token'] = jwt.encode(claims, forged, algorithm='RS256', headers={'kid':'test-key'})
    with pytest.raises(HTTPException):
        await provider.exchange('code', 'v'*43, 'n'*43)


def test_r2_segments_are_individually_signed_and_manifest_urls_use_api_origin(monkeypatch):
    settings = Settings(api_public_url='https://api.example', media_delivery='presigned')
    track = uuid4()
    prefix = f'catalog/{track}/'+'a'*20+'/'
    token, _ = issue_token(track, prefix, settings)
    claims = verify_token(token, track, settings)
    calls = []
    def sign(settings, key, seconds):
        calls.append((key, seconds))
        return 'https://bucket.r2.cloudflarestorage.com/'+key+'?signature=expiring'
    monkeypatch.setattr('waveform.catalog.media.presigned_object', sign)
    master = rewrite_playlist('#EXTM3U\nv96/index.m3u8', 'master.m3u8', track, token, settings, claims)
    assert 'https://api.example/media/' in master and not calls
    variant = rewrite_playlist('#EXTM3U\nsegment_000.ts\nsegment_001.ts', 'v96/index.m3u8', track, token, settings, claims)
    assert variant.count('signature=expiring') == 2
    assert calls[0][0] == prefix+'v96/segment_000.ts'
    assert 0 < calls[0][1] <= settings.media_token_seconds
    assert media_url(track, 'master.m3u8', token).startswith('/api/media/')
    with pytest.raises(ValueError):
        rewrite_playlist('../outside.ts', 'v96/index.m3u8', track, token, settings, claims)


def test_provider_database_url_normalizes_driver_and_requires_verified_tls(monkeypatch):
    monkeypatch.setattr('waveform.core.engine.create_async_engine', lambda url, **kwargs: (url, kwargs))
    url, options = database_engine('postgres://user:password@host.example/database?sslmode=require')
    assert url.drivername == 'postgresql+asyncpg'
    assert not url.query
    assert options['connect_args']['ssl'].verify_mode == ssl.CERT_REQUIRED
    assert options['connect_args']['ssl'].check_hostname
    assert options['connect_args']['ssl'].cert_store_stats()['x509_ca'] > 0


def test_neon_default_url_uses_verified_tls_without_libpq_only_options(monkeypatch):
    monkeypatch.setattr('waveform.core.engine.create_async_engine', lambda url, **kwargs: (url, kwargs))
    url, options = database_engine('postgresql://user:password@ep-demo.eu-central-1.aws.neon.tech/database?sslmode=require&channel_binding=require', connect_args={'timeout':10})
    assert not url.query
    assert options['connect_args']['ssl'].verify_mode == ssl.CERT_REQUIRED
    assert options['connect_args']['ssl'].check_hostname
    assert options['connect_args']['timeout'] == 10


def test_neon_pooler_is_rejected_before_session_lock_migrations():
    with pytest.raises(ValueError, match='direct Neon'):
        database_engine('postgresql://user:password@ep-demo-pooler.eu-central-1.aws.neon.tech/database?sslmode=require')


def test_playback_metadata_cannot_persist_raw_mood_text_or_unbounded_values():
    from waveform.history.router import PlaybackEvent
    assert PlaybackEvent(track_id=uuid4(), event_type='play', mood_context={'energy':.5}).mood_context == {'energy':.5}
    for context in ({'text':'private mood text'},{'energy':2},{'valence':True},{'energy':None}):
        with pytest.raises(ValidationError):
            PlaybackEvent(track_id=uuid4(), event_type='play', mood_context=context)


def test_public_configuration_rejects_wildcard_cors_and_local_storage():
    values = dict(environment='production', public_origin='https://web.example', frontend_origin='https://web.example',
        api_public_url='https://api.example', oidc_issuer='https://accounts.google.com', oidc_client_id='client',
        jwt_signing_key='a'*48, media_signing_key='b'*48, cors_origins=['https://web.example'], s3_endpoint_url='https://account.r2.cloudflarestorage.com')
    assert Settings(**values).environment == 'production'
    aws_values = {**values, 's3_endpoint_url': '', 's3_region': 'eu-central-1', 's3_bucket': 'waveform-media'}
    assert Settings(**aws_values).environment == 'production'
    with pytest.raises(ValidationError):
        Settings(**{**values, 'cors_origins':['*']})
    with pytest.raises(ValidationError):
        Settings(**{**values, 's3_endpoint_url':'http://minio:9000'})
    with pytest.raises(ValidationError):
        Settings(**{**aws_values, 's3_bucket': ''})
    with pytest.raises(ValidationError):
        Settings(**{**values, 'frontend_origin':'https://web.example/path'})


def test_aws_s3_presigned_urls_work_without_custom_endpoint():
    from waveform.core.storage import presigned_object
    settings = Settings(s3_endpoint_url='', s3_region='eu-central-1', s3_bucket='waveform-media',
        s3_access_key='AKIAEXAMPLE', s3_secret_key='secret-example')
    url = presigned_object(settings, 'catalog/track/v96/segment_000.ts', 120)
    parsed = urlsplit(url)
    assert parsed.scheme == 'https'
    assert parsed.netloc == 'waveform-media.s3.eu-central-1.amazonaws.com'
    assert parsed.path == '/catalog/track/v96/segment_000.ts'
    assert 'X-Amz-Signature=' in parsed.query


@pytest.fixture
def deploy_script(monkeypatch):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location('deploy_render', Path(__file__).resolve().parents[3]/'scripts/deploy_render.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for key, value in {'RELEASE_SHA':'a'*40, 'RENDER_API_KEY':'test-api-key',
        'RENDER_API_SERVICE_ID':'srv-api', 'RENDER_WEB_SERVICE_ID':'srv-web',
        'RENDER_API_DEPLOY_HOOK':'https://api.render.com/deploy/srv-api?key=api-secret',
        'RENDER_WEB_DEPLOY_HOOK':'https://api.render.com/deploy/srv-web?key=web-secret'}.items():
        monkeypatch.setenv(key, value)
    calls = []
    class Client:
        def __init__(self, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def post(self, url):
            assert url.params['key'] in ('api-secret','web-secret')
            assert url.params['ref'] == 'a'*40
            calls.append(str(url.path))
            return SimpleNamespace(status_code=200, json=lambda:{'deploy':{'id':'dep-test'}})
        def get(self, url, headers):
            return SimpleNamespace(status_code=200, json=lambda:{'status':'live','commit':{'id':'a'*40}})
    monkeypatch.setattr(module.httpx, 'Client', Client)
    return module, calls


def test_deploy_preserves_secret_hook_query_and_pins_both_services(deploy_script):
    module, calls = deploy_script
    module.main()
    assert calls == ['/deploy/srv-api','/deploy/srv-web']


def test_deploy_validates_all_service_configuration_before_side_effects(deploy_script, monkeypatch):
    module, calls = deploy_script
    monkeypatch.setenv('RENDER_WEB_DEPLOY_HOOK', '')
    with pytest.raises(RuntimeError):
        module.main()
    assert calls == []
