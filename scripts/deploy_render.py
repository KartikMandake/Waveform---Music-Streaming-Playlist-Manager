"""Trigger exact-commit deployments only after CI success; never print hook URLs."""
import os
import re
import time
import httpx


def main():
    sha = os.environ['RELEASE_SHA']
    if not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise RuntimeError('A full validated commit SHA is required')
    token = os.environ['RENDER_API_KEY']
    if not token:
        raise RuntimeError('Render API credentials are missing')
    configurations = []
    for name in ('API', 'WEB'):
        hook = httpx.URL(os.environ[f'RENDER_{name}_DEPLOY_HOOK'])
        service = os.environ[f'RENDER_{name}_SERVICE_ID']
        if hook.scheme != 'https' or hook.host != 'api.render.com' or hook.path != '/deploy/'+service or not hook.params.get('key') or not re.fullmatch(r'srv-[a-z0-9]+', service):
            raise RuntimeError(f'{name} deploy configuration is missing or invalid')
        configurations.append((name, hook, service))
    with httpx.Client(timeout=30) as client:
        for name, hook, service in configurations:
            # Request(params=...) replaces an existing query in httpx: explicitly retain the secret key.
            response = client.post(hook.copy_merge_params({'ref': sha}))
            if response.status_code != 200:
                raise RuntimeError(f'{name} deploy was not started (HTTP {response.status_code}); no untracked queued deploy is accepted')
            deployment = response.json()['deploy']['id']
            deadline = time.monotonic()+1800
            while time.monotonic() < deadline:
                result = client.get(f'https://api.render.com/v1/services/{service}/deploys/{deployment}', headers={'Authorization': 'Bearer '+token})
                if result.status_code != 200:
                    raise RuntimeError(f'{name} deploy status unavailable (HTTP {result.status_code})')
                data = result.json()
                status = data['status']
                if status == 'live':
                    if data.get('commit', {}).get('id') != sha:
                        raise RuntimeError(f'{name} deployed a different commit')
                    print(f'{name}: validated commit is live', flush=True)
                    break
                if status in ('build_failed', 'update_failed', 'pre_deploy_failed', 'canceled', 'deactivated'):
                    raise RuntimeError(f'{name} deploy failed: {status}')
                time.sleep(10)
            else:
                raise TimeoutError(f'{name} deployment did not become live')


if __name__ == '__main__':
    try:
        main()
    except httpx.HTTPError:
        raise SystemExit('Render network request failed; inspect the dashboard (secret URL omitted)') from None
