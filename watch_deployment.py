#!/usr/bin/env python3
"""Local SCCM4910 deployment watcher. Python 3.10+; no third-party modules.
Run from your own public Calculator repository. Never commit this local tool.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
import zipfile

ASSETS = ('calculator-source.zip', 'calculator-image.tar', 'SHA256SUMS')
VERSION = re.compile(r'v\.[0-9]+\.[0-9]+\.[0-9]+\Z')
REPOSITORY = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z')


def repository_from_origin():
    remote = subprocess.check_output(['git', 'remote', 'get-url', 'origin'], text=True).strip()
    if remote.startswith('git@github.com:'):
        name = remote.split(':', 1)[1]
    else:
        parsed = urlsplit(remote)
        if parsed.hostname != 'github.com' or parsed.scheme not in ('https', 'ssh'):
            raise ValueError('origin must point to github.com')
        name = parsed.path.strip('/')
    return validate_repository(name.removesuffix('.git'))


def validate_repository(name):
    if not REPOSITORY.fullmatch(name) or any(x in ('.', '..') for x in name.split('/')):
        raise ValueError('Expected a GitHub owner/repository name')
    return name.lower()


def request(url):
    return Request(url, headers={'User-Agent': 'SCCM4910-Deployment-Watcher',
                                 'Accept': 'application/vnd.github+json'})


def latest_release(repo):
    with urlopen(request(f'https://api.github.com/repos/{repo}/releases/latest'), timeout=30) as response:
        return json.load(response)


def download(asset, folder, repo, version):
    url = asset['browser_download_url']
    expected = f'/{repo}/releases/download/{version}/{asset["name"]}'
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname != 'github.com' or parsed.path.lower() != expected.lower():
        raise ValueError('Unexpected release asset URL')
    file = folder / asset['name']
    with urlopen(Request(url, headers={'User-Agent': 'SCCM4910-Deployment-Watcher'}), timeout=90) as response, file.open('wb') as output:
        shutil.copyfileobj(response, output, length=1024 * 1024)
    if file.stat().st_size != asset['size']:
        raise ValueError(f'Incomplete download: {file.name}')


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def verify(folder):
    expected = {}
    for line in (folder / 'SHA256SUMS').read_text(encoding='ascii').splitlines():
        match = re.fullmatch(r'([0-9a-fA-F]{64}) [ *](.+)', line)
        if not match or match[2] not in ASSETS[:2] or match[2] in expected:
            raise ValueError('Invalid SHA256SUMS entry')
        expected[match[2]] = match[1].lower()
    if set(expected) != set(ASSETS[:2]):
        raise ValueError('Both archive checksums are required')
    for name, digest in expected.items():
        if sha256(folder / name) != digest:
            raise ValueError(f'SHA-256 mismatch: {name}; deployment refused')
        print(f'{name}: SHA-256 OK', flush=True)


def extract_source(archive, destination):
    # Reject traversal, absolute paths, links and non-portable path components.
    with zipfile.ZipFile(archive) as z:
        for member in z.infolist():
            path = PurePosixPath(member.filename)
            if (path.is_absolute() or '..' in path.parts or '\\' in member.filename
                or ':' in member.filename or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError(f'Unsafe ZIP member: {member.filename}')
        z.extractall(destination)


def image_name(repo, version):
    repo_id = hashlib.sha256(repo.encode('utf-8')).hexdigest()[:12]
    return f'localhost/sccm4910-{repo_id}:{version}'


def run_podman(*args):
    subprocess.run(['podman', *map(str, args)], check=True)


def image_present(image):
    return subprocess.run(['podman', 'image', 'inspect', image], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0


def atomic_text(path, text, executable=False):
    # Replace only once a complete new file is available.
    with tempfile.NamedTemporaryFile(dir=path.parent, mode='w', encoding='utf-8',
                                     newline='', delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(text)
    try:
        if executable:
            temporary.chmod(0o755)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def launcher_text(image, windows):
    if windows:
        return f'@echo off\r\npodman run --rm -it --pull=never "{image}"\r\nexit /b %errorlevel%\r\n'
    return f'#!/usr/bin/env bash\nexec podman run --rm -it --pull=never "{image}"\n'


def deploy_once(repo, destination, cache, windows):
    release = latest_release(repo)
    version = release['tag_name']
    if not VERSION.fullmatch(version) or release.get('draft') or release.get('prerelease'):
        print(f'Skipping unsupported release {version}', flush=True)
        return
    assets = {a['name']: a for a in release['assets'] if a.get('state') == 'uploaded'}
    if not all(name in assets for name in ASSETS):
        print(f'{version}: waiting for all three deployment assets', flush=True)
        return
    image = image_name(repo, version)
    launcher = destination / ('run_calculator.cmd' if windows else 'run_calculator.sh')
    state_file = destination / '.sccm4910-deployment.json'
    source = destination / 'releases' / version / 'source'
    state = {'repository': repo, 'version': version, 'assets': {n: assets[n]['id'] for n in ASSETS}}
    if state_file.exists():
        previous = json.loads(state_file.read_text(encoding='utf-8'))
        if previous.get('repository') != repo:
            raise ValueError('Destination belongs to another repository; use a different destination')
        if previous == state and launcher.is_file() and source.is_dir() and image_present(image):
            print(f'{version}: already deployed', flush=True)
            return
    print(f'{version}: downloading deployment artefacts', flush=True)
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='incoming-', dir=cache) as tmp:
        incoming = Path(tmp)
        for name in ASSETS:
            download(assets[name], incoming, repo, version)
        verify(incoming)
        # Validate and extract the archive before changing the current launcher.
        source.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='source-', dir=source.parent) as staged:
            extract_source(incoming / ASSETS[0], Path(staged))
            run_podman('load', '-i', incoming / ASSETS[1])
            if not image_present(image):
                raise ValueError(f'Expected image not found after load: {image}')
            if source.exists():
                # A version already deployed is normally skipped; replace only its source snapshot.
                shutil.rmtree(source)
            shutil.copytree(staged, source)
        saved = cache / version
        saved.mkdir(exist_ok=True)
        for name in ASSETS:
            os.replace(incoming / name, saved / name)
    atomic_text(launcher, launcher_text(image, windows), executable=not windows)
    atomic_text(state_file, json.dumps(state, indent=2) + '\n')
    print(f'Deployed {repo} {version}\nImage: {image}\nSource: {source}\nLauncher: {launcher}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', help='Optional owner/repository; default: Git origin in current directory')
    parser.add_argument('--destination', type=Path, default=Path.home() / 'Desktop')
    parser.add_argument('--interval', type=int, default=30, help='Polling interval in seconds (minimum 30)')
    args = parser.parse_args()
    if args.interval < 30:
        parser.error('--interval must be at least 30 seconds')
    try:
        repo = validate_repository(args.repository) if args.repository else repository_from_origin()
        destination = args.destination.expanduser().resolve()
        destination.mkdir(parents=True, exist_ok=True)
        cache = Path.home() / 'Downloads' / 'SCCM4910-Deployment' / repo
        windows = os.name == 'nt'
        run_podman('info')
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f'Cannot start Watcher: {exc}\nRun from your Calculator repository and check podman info.\n')
    print(f'Watching {repo} every {args.interval} seconds; destination: {destination}', flush=True)
    try:
        while True:
            delay = args.interval
            try:
                deploy_once(repo, destination, cache, windows)
            except HTTPError as exc:
                print(f'GitHub HTTP {exc.code}; no deployment performed', flush=True)
                if exc.code in (403, 429):
                    delay = max(delay, 120)
                    reset = exc.headers.get('X-RateLimit-Reset')
                    if reset and reset.isdigit():
                        delay = max(delay, int(reset) - int(time.time()) + 1)
            except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
                print(f'Deployment not completed: {exc}', flush=True)
            time.sleep(delay)
    except KeyboardInterrupt:
        print('\nWatcher stopped.', flush=True)


if __name__ == '__main__':
    main()
