"""Reset only an explicitly inventoried, exclusively owned disposable Compose QA.

The manifest is operator-supplied authorization, not an auto-discovery heuristic.
It pins resolved configuration, bind contents and existing Docker resource IDs.
No database connection is needed to authorize a stopped instance. Only one
MySQL service with one owned data volume/network and read-only binds is allowed.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

from etl.errors import ConfigError
from scripts.acceptance_runtime import SUBPROCESS_ENV, verify_runtime


def config_digest(config):
    return hashlib.sha256(json.dumps(config, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def bind_digest(path):
    """Include relative file names and bytes for a read-only bind tree."""
    path = Path(path).resolve(strict=True)
    files = [path] if path.is_file() else sorted(p for p in path.rglob('*') if p.is_file())
    records = [(p.name if path.is_file() else p.relative_to(path).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest()) for p in files]
    return config_digest(records)


def _require(condition, message):
    if not condition:
        raise ConfigError('Reset ownership refused: ' + message)


def _docker(args, timeout=30):
    try:
        result = subprocess.run(['docker', *args], env=SUBPROCESS_ENV.get(), capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        raise ConfigError('Reset Docker command unavailable or timed out; no continuation') from None
    if result.returncode:
        # Docker stderr/config may contain interpolated credentials.
        raise ConfigError(f'Reset Docker step failed (exit={result.returncode}); no continuation')
    return result.stdout


def _json(args):
    try:
        return json.loads(_docker(args))
    except (ValueError, TypeError):
        raise ConfigError('Reset Docker metadata is malformed') from None


def verify_ownership(settings, manifest_path):
    _require(os.getenv('ETL_TEST_ISOLATED') == '1', 'explicit test isolation is required')
    _require(manifest_path is not None, '--reset requires --reset-manifest')
    try:
        manifest = json.loads(Path(manifest_path).resolve(strict=True).read_text(encoding='utf-8'))
        project = manifest['project']
        file = Path(manifest['compose_file']).resolve(strict=True)
        directory = Path(manifest['project_directory']).resolve(strict=True)
        labels = {'qa.owner': 'THHTCK', 'qa.purpose': 'acceptance-reset', 'qa.session': manifest['session']}
        _require(bool(re.fullmatch(r'thhtckqa_[a-z0-9_]+', project)), 'dedicated QA project required')
        _require(bool(re.fullmatch(r'[A-Za-z0-9_-]{16,100}', manifest['session'])), 'explicit session required')
        _require(file.parent == directory, 'Compose file must belong to declared project directory')
        _require(settings.db.host == '127.0.0.1' and 1024 < settings.db.port <= 65535 and settings.db.port != 3306, 'dedicated loopback endpoint required')
        _require(settings.db.source_db == 'payment_db' and settings.db.target_db == 'edu_dw', 'bootstrap schemas differ from settings')
        compose = ['compose', '--project-name', project, '--project-directory', str(directory), '--file', str(file)]
        config = _json([*compose, 'config', '--format', 'json'])
        _require(config_digest(config) == manifest['config_sha256'], 'resolved Compose configuration changed')
        _require(config['name'] == project and set(config['services']) == {'mysql'}, 'exactly one mysql service required')
        service = config['services']['mysql']
        _require(not any(service.get(k) for k in ('privileged','network_mode','pid','ipc','volumes_from','devices','external_links','extends')), 'unsupported service privileges or shared resources')
        _require(all(service.get('labels', {}).get(k) == v for k,v in labels.items()), 'service ownership labels differ')
        port = service['ports']
        _require(len(port) == 1 and port[0]['host_ip'] == '127.0.0.1' and int(port[0]['published']) == settings.db.port and int(port[0]['target']) == 3306, 'Compose endpoint differs from settings')
        env = service['environment']
        _require(env.get('MYSQL_DATABASE') == settings.db.source_db and env.get('MYSQL_USER') == settings.db.user and env.get('MYSQL_PASSWORD') == settings.db.password and bool(env.get('MYSQL_ROOT_PASSWORD')), 'Compose database settings conflict')
        _require(set(config['volumes']) == {'data'} and set(config['networks']) == {'qa'} and set(service['networks']) == {'qa'}, 'single managed data volume/network required')
        volume_name = config['volumes']['data']['name']; network_name = config['networks']['qa']['name']
        for section in ('volumes','networks'):
            entry = next(iter(config[section].values()))
            _require(not entry.get('external') and all(entry.get('labels', {}).get(k) == v for k,v in labels.items()), 'external or unowned resource configuration')
        mounts = service['volumes']
        data_mounts = [m for m in mounts if m['type'] == 'volume']
        _require(len(data_mounts) == 1 and data_mounts[0]['source'] == 'data' and data_mounts[0]['target'] == '/var/lib/mysql', 'unexpected writable volume')
        binds = [m for m in mounts if m['type'] == 'bind']
        _require(len(binds) + 1 == len(mounts) and all(m.get('read_only') for m in binds), 'all other mounts must be read-only binds')
        _require({m['source']: bind_digest(m['source']) for m in binds} == manifest['bind_sha256'], 'bootstrap bind contents changed')
        container = _json(['inspect', manifest['container_id']])[0]
        actual_labels = container['Config']['Labels']
        _require(all(actual_labels.get(k) == v for k,v in labels.items()) and actual_labels.get('com.docker.compose.project') == project and actual_labels.get('com.docker.compose.service') == 'mysql', 'container identity/labels differ')
        _require(Path(actual_labels['com.docker.compose.project.working_dir']).resolve() == directory and Path(actual_labels['com.docker.compose.project.config_files']).resolve() == file, 'container originated from another Compose path')
        _require(_docker(['ps','-aq','--no-trunc','--filter',f'label=com.docker.compose.project={project}']).split() == [manifest['container_id']], 'other containers belong to this project')
        actual_ports = container['HostConfig']['PortBindings']
        _require(actual_ports == {'3306/tcp':[{'HostIp':'127.0.0.1','HostPort':str(settings.db.port)}]}, 'container port mapping differs')
        actual_volumes = [m for m in container['Mounts'] if m['Type'] == 'volume']
        _require(len(actual_volumes) == 1 and actual_volumes[0]['Name'] == volume_name and actual_volumes[0]['Destination'] == '/var/lib/mysql', 'container data volume differs')
        _require(all(not m.get('RW') for m in container['Mounts'] if m['Type'] != 'volume'), 'container has writable foreign mounts')
        _require(set(container['NetworkSettings']['Networks']) == {network_name}, 'container has another network')
        volume = _json(['volume','inspect',volume_name])[0]
        network = _json(['network','inspect',network_name])[0]
        for resource in (volume,network):
            _require(all(resource.get('Labels',{}).get(k) == v for k,v in labels.items()) and resource['Labels'].get('com.docker.compose.project') == project, 'live volume/network ownership differs')
        _require(volume['Name'] == manifest['volume_name'] and volume['CreatedAt'] == manifest['volume_created_at'] and not volume.get('Options'), 'volume inventory differs or driver options share external data')
        _require(network['Id'] == manifest['network_id'] and set(network.get('Containers') or {}) <= {manifest['container_id']}, 'network inventory/consumers differ')
        _require(_docker(['volume','ls','--format','{{.Name}}','--filter',f'label=com.docker.compose.project={project}']).split() == [volume_name], 'additional project volumes exist')
        _require(_docker(['network','ls','--no-trunc','--format','{{.ID}}','--filter',f'label=com.docker.compose.project={project}']).split() == [manifest['network_id']], 'additional project networks exist')
        # A foreign container can consume an owned volume without joining its
        # network; down -v must never act on a shared data resource.
        consumers = _docker(['ps','-aq','--no-trunc','--filter',f'volume={volume_name}']).split()
        _require(consumers == [manifest['container_id']], 'data volume has another consumer')
    except ConfigError:
        raise
    except (OSError, ValueError, TypeError, KeyError, IndexError):
        raise ConfigError('Reset ownership manifest or Docker inventory is incomplete; no reset attempted') from None
    return compose


def reset_and_verify(settings, manifest_path, timeout=180, interval=2):
    compose = verify_ownership(settings, manifest_path)
    _docker([*compose, 'down', '--volumes'], timeout=120)
    _docker([*compose, 'up', '-d', '--wait', '--wait-timeout', str(timeout)], timeout=timeout+15)
    deadline = time.monotonic() + timeout
    while True:
        try:
            return verify_runtime(settings)
        except ConfigError:
            if time.monotonic() >= deadline:
                raise ConfigError('Post-bootstrap runtime verification timed out; no pytest or ETL executed; no fallback attempted') from None
            time.sleep(min(interval, max(0, deadline-time.monotonic())))
