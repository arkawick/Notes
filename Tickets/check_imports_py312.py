#!/usr/bin/env python3
"""Import-check every package pinned in a CMWEB requirements file.

Run from the ``site`` directory (the cmweb-project checkout) with the
virtualenv's Python:

    ../ENV/bin/python /tmp/check_imports_py312.py etc/requirements-24.txt

For each requirement it checks that the distribution is installed at the
pinned version, finds its top-level modules, and imports each one in a
fresh subprocess after ``django.setup()``, so a crash in one package can't
hide another. Prints one line per module and a summary.
"""
import os
import re
import subprocess
import sys
from importlib import metadata

try:
    from packaging.version import Version
except ImportError:  # pragma: no cover
    Version = None

REQ = sys.argv[1] if len(sys.argv) > 1 else 'etc/requirements-24.txt'
TIMEOUT = 120
SKIP_TOP = {'tests', 'test', 'testing', 'docs', 'doc', 'examples',
            'benchmarks', 'bin', 'scripts'}

# stderr lines that every command prints in this checkout; not news.
KNOWN_NOISE = (
    "No module named 'cmweb.secure'",
    'pkg_resources is deprecated',
    'import pkg_resources',
    'Accessing the database during app initialization',
    'warnings.warn(self.APPS_NOT_READY_WARNING_MSG',
)

CHILD = r'''
import importlib, os, sys, warnings
sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cmweb.settings")
import django
django.setup()
warnings.simplefilter("default")
sys.stderr.write("---IMPORT---\n")
importlib.import_module(sys.argv[1])
'''


def requirements(path):
    """Yield (line, distribution name, pinned version or None)."""
    with open(path) as fh:
        for raw in fh:
            line = raw.split('#')[0].strip()
            if not line or line.startswith('-'):
                continue
            name = re.split(r'[\[=<>!~; ]', line, maxsplit=1)[0]
            pin = line.split('==', 1)[1].strip() if '==' in line else None
            yield line, name, pin


def top_levels(dist):
    """Return the importable top-level module names of a distribution."""
    names = []
    try:
        txt = dist.read_text('top_level.txt')
    except Exception:
        txt = None
    if txt:
        names = [n.strip() for n in txt.split() if n.strip()]
    else:
        found = set()
        for f in dist.files or []:
            parts = f.parts
            if not parts or parts[0] == '..' or parts[0].endswith(
                    ('.dist-info', '.egg-info', '.data', '.pth')):
                continue
            if len(parts) == 1:
                if parts[0].endswith('.py'):
                    found.add(parts[0][:-3])
                elif parts[0].endswith('.so'):
                    found.add(parts[0].split('.')[0])
            elif parts[0] != '__pycache__':
                found.add(parts[0])
        names = sorted(found)
    good = [n for n in names
            if n.isidentifier() and n not in SKIP_TOP
            and not n.startswith('_')]
    return good or [n for n in names if n.isidentifier()]


def same_version(installed, pin):
    """Compare versions the way pip does (2022.12.07 == 2022.12.7)."""
    if pin is None:
        return True
    if Version is not None:
        try:
            return Version(installed) == Version(pin)
        except Exception:
            pass
    return installed == pin


def import_one(module):
    """Import a module in a subprocess; return (status, detail)."""
    try:
        proc = subprocess.run(
            [sys.executable, '-c', CHILD, module],
            cwd=os.getcwd(), capture_output=True, text=True,
            timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return 'HANG', 'no result after %ss' % TIMEOUT
    err = proc.stderr
    after = err.split('---IMPORT---', 1)
    if len(after) == 1 and proc.returncode:
        lines = [x for x in err.splitlines() if x.strip()]
        return 'SETUP', lines[-1] if lines else 'django.setup() failed'
    tail = after[-1]
    lines = [x for x in tail.splitlines()
             if x.strip() and not any(k in x for k in KNOWN_NOISE)]
    if proc.returncode:
        return 'FAIL', lines[-1] if lines else 'exit %s' % proc.returncode
    warns = [x.strip() for x in lines if 'Warning' in x]
    if warns:
        return 'WARN', warns[0]
    return 'OK', ''


def main():
    """Check every requirement and print a report."""
    if not os.path.isfile(os.path.join('cmweb', 'settings.py')):
        sys.exit('Run this from the site/ directory (cmweb/settings.py '
                 'not found in %s)' % os.getcwd())
    counts = {}
    print('%-6s %-28s %-24s %s' % ('STATUS', 'REQUIREMENT', 'MODULE',
                                   'DETAIL'))
    for line, name, pin in requirements(REQ):
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            counts['MISSING'] = counts.get('MISSING', 0) + 1
            print('%-6s %-28s %-24s %s' % ('MISSING', line, '-',
                                           'not installed'))
            continue
        if not same_version(dist.version, pin):
            counts['VERSION'] = counts.get('VERSION', 0) + 1
            print('%-6s %-28s %-24s installed %s' % (
                'VERSION', line, '-', dist.version))
        modules = top_levels(dist)
        if not modules:
            counts['NOMOD'] = counts.get('NOMOD', 0) + 1
            print('%-6s %-28s %-24s %s' % ('NOMOD', line, '-',
                                           'no importable module found'))
            continue
        for mod in modules:
            status, detail = import_one(mod)
            counts[status] = counts.get(status, 0) + 1
            print('%-6s %-28s %-24s %s' % (status, line, mod, detail[:160]))
            sys.stdout.flush()
    print()
    print('SUMMARY: ' + ', '.join(
        '%s=%d' % kv for kv in sorted(counts.items())))
    bad = sum(v for k, v in counts.items() if k not in ('OK', 'WARN'))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
