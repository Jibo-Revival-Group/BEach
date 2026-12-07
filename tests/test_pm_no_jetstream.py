"""Steps 5-6 of post-mod.sh: robots without a jetstream config or OTA credentials carry on."""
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



def run_step6(tmp_path, creds):
    source = SCRIPT.read_text()
    start = source.index('echo "=== Step 6')
    step = source[start:source.index('# ----', start)]
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir(exist_ok=True)
    if not (bin_dir / 'python').exists():
        (bin_dir / 'python').symlink_to(subprocess.check_output(['which', 'python3'], text=True).strip())
    script = 'set -e\nCREDS_FILE="%s"\nOTA_ENDPOINT=http://joap.5x1.com:80\n%secho done\n' % (creds, step)
    env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'])
    return subprocess.run(['sh', '-c', script], env=env, capture_output=True, text=True)


def test_missing_empty_or_keyless_credentials_get_local_keys(tmp_path):
    for i, content in enumerate((None, '', '{"other": 1}')):
        creds = tmp_path / ('credentials%d.json' % i)
        if content is not None:
            creds.write_text(content)
        result = run_step6(tmp_path, creds)
        assert result.returncode == 0, result.stderr
        data = json.loads(creds.read_text())
        assert data['accessKeyId'].startswith('local-') and len(data['secretAccessKey']) == 64
        assert (data['endpoint'], data['region']) == ('http://joap.5x1.com:80', 'api')
        assert content is not None or creds.stat().st_mode & 0o777 == 0o600


def test_existing_keys_are_kept(tmp_path):
    creds = tmp_path / 'credentials.json'
    creds.write_text('{"accessKeyId": "AK", "secretAccessKey": "SK", "endpoint": "old"}')
    assert run_step6(tmp_path, creds).returncode == 0
    data = json.loads(creds.read_text())
    assert (data['accessKeyId'], data['secretAccessKey'], data['endpoint']) == ('AK', 'SK', 'http://joap.5x1.com:80')
