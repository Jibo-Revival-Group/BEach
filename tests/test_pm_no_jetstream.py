"""Step 5 of post-mod.sh: robots without a jetstream config carry on; robots with one get pointed at the hub."""
from pathlib import Path
import json
import os
import subprocess

SCRIPT = Path(__file__).resolve().parents[1] / 'PM' / 'post-mod.sh'


def run_step5(tmp_path, config):
    source = SCRIPT.read_text()
    start = source.index('echo "=== Step 5')
    step = source[start:source.index('\nfi\n', start) + 4]
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    (bin_dir / 'python').symlink_to(subprocess.check_output(['which', 'python3'], text=True).strip())
    script = 'set -e\nCONFIG_FILE="%s"\nHUB_HOST=api.5x1.com\nHUB_PORT=443\n%secho done\n' % (config, step)
    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'])
    return subprocess.run(['sh', '-c', script], env=env, capture_output=True, text=True)


def test_missing_jetstream_config_is_skipped(tmp_path):
    result = run_step5(tmp_path, tmp_path / 'jibo-jetstream-service.json')
    assert result.returncode == 0, result.stderr
    assert 'skipping' in result.stdout and result.stdout.rstrip().endswith('done')
    assert not (tmp_path / 'jibo-jetstream-service.json').exists()


def test_existing_jetstream_config_is_pointed_at_the_hub(tmp_path):
    config = tmp_path / 'jibo-jetstream-service.json'
    config.write_text(json.dumps({'HubClient': {'override': {}}, 'other': 1}))
    result = run_step5(tmp_path, config)
    assert result.returncode == 0, result.stderr
    data = json.loads(config.read_text())
    assert data['HubClient']['override'] == {'hub_port': 443, 'hub_hostname': 'api.5x1.com', 'entrypoint_hostname': 'api.5x1.com'}
    assert data['other'] == 1
