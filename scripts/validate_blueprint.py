"""Validate against Render's published Blueprint schema without provisioning resources."""
from pathlib import Path
import httpx
import jsonschema
import yaml


def main():
    response = httpx.get('https://render.com/schema/render.yaml.json', timeout=30)
    response.raise_for_status()
    schema = response.json()
    data = yaml.safe_load(Path('render.yaml').read_text(encoding='utf-8'))
    validator = jsonschema.validators.validator_for(schema)(schema)
    errors = list(validator.iter_errors(data))
    if errors:
        for error in errors:
            print(f"Invalid Blueprint at {'.'.join(map(str, error.path))}: {error.message[:300]}")
        raise SystemExit(1)
    assert all(service['type'] != 'worker' for service in data['services'])
    assert all(service.get('plan', 'free') == 'free' for service in data['services'])
    assert not data.get('databases'), 'PostgreSQL is supplied by Neon, not provisioned on Render'
    assert all(service.get('autoDeployTrigger') == 'off' for service in data['services'] if service['type']=='web')
    print('PASS Render Blueprint schema; no hosted worker or paid plans; auto-deploy off')


if __name__ == '__main__':
    main()
