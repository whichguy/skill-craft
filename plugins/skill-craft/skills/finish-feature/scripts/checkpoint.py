#!/usr/bin/env python3
"""Reserve one external submission at a time in a trusted local Git clone.

Never submits anything or certifies review, remote state, authority or CI.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile


def label(value):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,159}', value):
        raise argparse.ArgumentTypeError('expected a short nonsecret identifier')
    return value


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', required=True)
    p.add_argument('--thread', required=True, type=label)
    p.add_argument('--created', required=True, type=int)
    commands = p.add_subparsers(dest='command', required=True)
    commands.add_parser('init')
    commands.add_parser('show')
    reserve = commands.add_parser('reserve')
    settle = commands.add_parser('settle')
    for cmd in (reserve, settle):
        cmd.add_argument('generation', type=int)
        cmd.add_argument('operation', type=label)
        cmd.add_argument('target', type=label)
    reserve.add_argument('sha')
    settle.add_argument('outcome', choices=['confirmed', 'not-submitted', 'failed'])
    settle.add_argument('evidence', type=label)
    settle.add_argument('--reconciled', action='store_true',
                        help='attest that all partial effects of a failure were accounted for')
    settle.add_argument('--expect-reservation', type=Path, metavar='FILE',
                        help='require the original private reserve output before settlement')
    return p.parse_args()


def verify_reservation(snapshot, path, state, git):
    # Compare the independent pre-dispatch receipt under the same lock as settlement.
    with os.fdopen(os.open(snapshot, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as src:
        info = os.fstat(src.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and not info.st_mode & 0o077 and info.st_nlink == 1
                and not os.path.samestat(info, path.stat()),
                'expected a separate private reservation file')
        expected = json.load(src)
    require(json.dumps(expected, sort_keys=True) == json.dumps(state, sort_keys=True),
            'reservation changed, inspect history and reconcile without resubmitting')
    pending = state['pending']
    sha = pending['sha']
    require(re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', sha)
            and git('rev-parse', '--verify', sha + '^{commit}') == sha
            and git('rev-parse', '--verify', sha + '^{tree}') == pending['tree'],
            'cannot verify reserved commit and tree, hold submission')


def persist(path, state):
    # Readers and writers share a separate, stable lock inode across replacement.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            out.write(json.dumps(state, sort_keys=True).encode())
            out.flush()
            os.fsync(out.fileno())
            os.replace(tmp, path)
            fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            if tmp.exists():
                tmp.unlink()


def main():
    a = parse()
    require(a.created > 0, 'use native Goal creation time')
    require(not any(os.getenv(x) for x in ('GIT_DIR','GIT_WORK_TREE','GIT_COMMON_DIR','GIT_INDEX_FILE')),
            'clear ambient Git overrides')
    def git(*args):
        return subprocess.check_output(['git', '-C', a.repo, *args], text=True).strip()

    os.umask(0o077)
    common = Path(git('rev-parse','--path-format=absolute','--git-common-dir')).resolve(strict=True)
    root = common / 'finish-feature'
    if a.command == 'init':
        root.mkdir(mode=0o700, exist_ok=True)
    info = root.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077,
            'unsafe run directory')
    identity = dict(version=1, thread=a.thread, created=a.created, common=str(common))
    key = hashlib.sha256(f'{a.thread}:{a.created}'.encode()).hexdigest()
    path = root / (key + '.json')
    with os.fdopen(os.open(root / (key+'.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600), 'r+') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        require(not path.is_symlink(), 'unsafe record')
        if a.command == 'init':
            require(not path.exists(), 'record exists, use show')
            state = dict(identity=identity, generation=0, pending=None, history=[])
        else:
            require(path.is_file(), 'missing record, reconcile before proceeding')
            state = json.loads(path.read_text())
            require(state['identity'] == identity, 'incompatible or moved record')
            pending = state['pending']
            history = state['history']
            require(isinstance(history, list) and (pending is None or isinstance(pending, dict))
                    and state['generation'] == 2*len(history) + int(pending is not None),
                    'inconsistent record')
            if a.command == 'show':
                print(json.dumps(state))
                return
            require(state['generation'] == a.generation, 'stale writer, reload')
            if a.command == 'reserve':
                require(pending is None, 'unresolved submission, reconcile first')
                require(all(row['operation'] != a.operation for row in history), 'operation already used')
                require(git('rev-parse','HEAD') == a.sha and not git('status','--porcelain=v1','-uall','--ignore-submodules=none'),
                        'expected clean tested HEAD')
                tree = git('rev-parse', a.sha + '^{tree}')
                require(git('rev-parse','HEAD') == a.sha, 'HEAD changed during reservation')
                state['pending'] = dict(operation=a.operation, target=a.target, sha=a.sha,
                                        tree=tree)
            else:
                require(pending and (pending['operation'],pending['target']) == (a.operation,a.target),
                        'wrong pending operation or target')
                if a.expect_reservation is not None:
                    verify_reservation(a.expect_reservation, path, state, git)
                require(a.outcome != 'failed' or a.reconciled,
                        'reconcile partial effects before recording failure')
                history.append(dict(pending, outcome=a.outcome, evidence=a.evidence))
                state['pending'] = None
            state['generation'] += 1
        persist(path, state)
        print(json.dumps(state))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as err:
        raise SystemExit('Stop and reconcile. Record or checkout unavailable: '+type(err).__name__)
