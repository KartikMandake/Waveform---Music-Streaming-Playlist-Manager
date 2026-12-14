"""Authorization-code/PKCE exchange with issuer, signature, audience and nonce checks."""
import asyncio
import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import HTTPException


class OIDCProvider:
    def __init__(self, settings):
        self.settings = settings
        self.metadata = None
        self.keys = None
        self.metadata_until = self.keys_until = 0
        self.lock = asyncio.Lock()

    async def document(self, url):
        if urlsplit(url).scheme != 'https':
            raise ValueError('OIDC requires HTTPS')
        async with httpx.AsyncClient(timeout=8, follow_redirects=False) as client:
            response = await client.get(url)
            response.raise_for_status()
            if len(response.content) > 128000:
                raise ValueError('Identity provider document too large')
            return response.json()

    async def discover(self):
        async with self.lock:
            if self.metadata is None or time.monotonic() >= self.metadata_until:
                document = await self.document(self.settings.oidc_issuer.rstrip('/')+'/.well-known/openid-configuration')
                if document.get('issuer') != self.settings.oidc_issuer:
                    raise ValueError('OIDC issuer mismatch')
                for field in ('authorization_endpoint', 'token_endpoint', 'jwks_uri'):
                    if urlsplit(document[field]).scheme != 'https':
                        raise ValueError('Unsafe OIDC endpoint')
                self.metadata, self.metadata_until = document, time.monotonic()+3600
            return self.metadata

    async def signing_keys(self, uri, refresh=False):
        async with self.lock:
            if refresh or self.keys is None or time.monotonic() >= self.keys_until:
                document = await self.document(uri)
                if not isinstance(document.get('keys'), list) or not 1 <= len(document['keys']) <= 32:
                    raise ValueError('Invalid JWKS')
                self.keys, self.keys_until = document['keys'], time.monotonic()+3600
            return self.keys

    @property
    def redirect_uri(self):
        return self.settings.frontend_origin+'/auth/callback'

    async def authorize(self, challenge, state, nonce):
        try:
            metadata = await self.discover()
            return metadata['authorization_endpoint']+'?'+urlencode({
                'client_id': self.settings.oidc_client_id, 'redirect_uri': self.redirect_uri,
                'response_type': 'code', 'scope': 'openid email', 'state': state, 'nonce': nonce,
                'code_challenge': challenge, 'code_challenge_method': 'S256',
            })
        except Exception:
            raise HTTPException(503, 'Sign-in provider is unavailable. Please try again.') from None

    async def exchange(self, code, verifier, nonce):
        try:
            metadata = await self.discover()
            body = {'grant_type': 'authorization_code', 'code': code, 'code_verifier': verifier,
                    'redirect_uri': self.redirect_uri, 'client_id': self.settings.oidc_client_id}
            secret = self.settings.oidc_client_secret.get_secret_value()
            if secret:
                body['client_secret'] = secret
            async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
                response = await client.post(metadata['token_endpoint'], data=body)
                response.raise_for_status()
                token = response.json()['id_token']
            if not isinstance(token, str) or len(token) > 16384:
                raise ValueError('Invalid ID token')
            header = jwt.get_unverified_header(token)
            if header.get('alg') != 'RS256' or not isinstance(header.get('kid'), str):
                raise ValueError('Unsupported signing key')
            keys = await self.signing_keys(metadata['jwks_uri'])
            key = next((key for key in keys if key.get('kid') == header['kid']), None)
            if key is None:
                # Unknown keys can trigger at most one refresh per minute.
                if self.keys_until-time.monotonic() < 3540:
                    keys = await self.signing_keys(metadata['jwks_uri'], refresh=True)
                    key = next((key for key in keys if key.get('kid') == header['kid']), None)
            if key is None or key.get('kty') != 'RSA' or key.get('use', 'sig') != 'sig':
                raise ValueError('Unknown signing key')
            claims = jwt.decode(token, jwt.PyJWK.from_dict(key).key, algorithms=['RS256'],
                issuer=self.settings.oidc_issuer, audience=self.settings.oidc_client_id,
                options={'require': ['iss', 'sub', 'aud', 'exp', 'iat', 'nonce', 'email', 'email_verified']})
            if not secrets.compare_digest(str(claims['nonce']), nonce):
                raise ValueError('Nonce mismatch')
            if claims.get('azp', self.settings.oidc_client_id) != self.settings.oidc_client_id:
                raise ValueError('Authorized party mismatch')
            if isinstance(claims['aud'], list) and len(claims['aud']) > 1 and 'azp' not in claims:
                raise ValueError('Authorized party required')
            if claims['email_verified'] is not True or not isinstance(claims['sub'], str) or not 1 <= len(claims['sub']) <= 255:
                raise ValueError('Verified identity required')
            return claims
        except Exception:
            raise HTTPException(401, 'Sign-in could not be verified. Please start sign-in again.') from None
