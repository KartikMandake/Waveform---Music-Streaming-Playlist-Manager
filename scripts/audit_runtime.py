"""Audit exact Python packages installed in the built Linux API image."""
import subprocess
import sys
from pathlib import Path


def main():
    temporary = Path('.cache')
    temporary.mkdir(exist_ok=True)
    requirements = temporary/'api-runtime-requirements.txt'
    packages = subprocess.run(['docker','compose','exec','-T','api','python','-m','pip','freeze'], capture_output=True, text=True, check=True)
    requirements.write_text(packages.stdout, encoding='utf-8')
    report = Path('docs/artifacts/phase-5-python-audit.json')
    result = subprocess.run([sys.executable,'-m','pip_audit','--no-deps','--disable-pip','-r',str(requirements),'--format','json','--output',str(report)])
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
