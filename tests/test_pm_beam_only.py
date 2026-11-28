"""post-mod.sh installs BEam from its GitHub archive, then hands Jibo to BEam's setup screens (oobe mode).
BEnch (os and services) is not installed by PM: the update in BEam's setup screens brings it."""
from pathlib import Path
import re
import subprocess
import zipfile

SCRIPT = Path(__file__).resolve().parents[1] / 'PM' / 'post-mod.sh'


def installer():
    source = SCRIPT.read_text()
    code = re.search(r"^python <<'PM_INSTALL'\n(.*?)^PM_INSTALL$", source, re.M | re.S).group(1)
    namespace = {'__name__': 'fixture'}
    exec(compile(code, 'PM_INSTALL', 'exec'), namespace)
    return namespace


def test_pm_downloads_only_beam_and_never_runs_an_update():
    subprocess.run(['sh', '-n', str(SCRIPT)], check=True)
    source = SCRIPT.read_text()
    assert 'BEam/archive/refs/heads/master.zip' in source
    assert 'BEnch/archive' not in source and 'bench.zip' not in source
    for update_tool in ('jibo-apply-update', 'jibo-get-update', 'jibo-download-update'):
        assert update_tool not in source
    assert 'jibo-setmode normal' not in source
    assert 'jibo-mount --rw' not in source
    assert source.index('mount -o remount,rw /\n') < source.index('mount -o remount,rw /usr/local\n') < source.index("python <<'PM_INSTALL'")
    assert source.index("python <<'PM_INSTALL'") < source.index('jibo-setmode oobe') < source.rindex('reboot')


def test_installer_puts_beam_in_skills_and_leaves_services_alone(tmp_path):
    m = installer()
    root, stage = tmp_path / 'robot', tmp_path / 'stage'
    stage.mkdir()
    for path, data in (('opt/jibo/Jibo/Skills/@be/be/package.json', '{"name":"@be/be","version":"old"}'),
                       ('usr/local/bin/jibo-service-version', 'stock services'),
                       ('var/jibo/identity.json', '{"name":"Fixture"}'),
                       ('var/jibo/lps/CameraModelParamsL.json', '{"f":1}'),
                       ('var/jibo/lps/CameraModelParamsR.json', '{"f":1}'),
                       ('var/jibo/lps/InterCameraTransform.json', '{"f":1}')):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(data)
    beam = {'@be/be/package.json': '{"name":"@be/be","version":"new"}', '@be/be/index.js': 'js',
            '@be/be/index.html': 'html', '@be/be/runtime-state.js': 'state', 'oobe-config/package.json': '{}',
            'README.md': 'not a skill'}
    with zipfile.ZipFile(tmp_path / 'beam.zip', 'w') as archive:
        for name, data in beam.items():
            archive.writestr('BEam-master/' + name, data)
    stopped = []
    m['install'](str(tmp_path / 'beam.zip'), str(stage), root=str(root), stopper=lambda r: stopped.append(r) or [],
                 unmount=lambda path: None)
    skills = root / 'opt/jibo/Jibo/Skills'
    assert (skills / '@be/be/package.json').read_text() == beam['@be/be/package.json']
    assert (skills / 'oobe-config/package.json').exists()
    assert (root / 'usr/local/bin/jibo-service-version').read_text() == 'stock services'
    assert not (root / 'etc/init.d/S04jibo-bootstrap').exists(), 'the boot hook comes with the BEnch os'
    assert stopped == [str(root)]
