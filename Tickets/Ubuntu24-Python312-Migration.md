# CMWEB on Ubuntu 24.04 (Python 3.12): migration notes

**Source:** `Tickets/Python 3.12 make install failure - Claude.pdf` (a troubleshooting session that set up CMWEB locally on Ubuntu 24.04)
**Date:** 2026-12-04

> **Status:** notes only. No code has been changed. The fixes below were applied by hand in a local checkout and are not yet committed.
>
> **Package list re-verified 2026-12-06** in a from-scratch run on a clean Ubuntu 24.04 machine
> (Python 3.12.3). That run found three more broken packages (`Babel`, `paramiko`, `pygraphviz`) and
> confirmed that all 15 changes in section 1 are needed and sufficient: every pinned package imports
> and `pip check` is clean. Details are in `Tickets/Ubuntu24-Verification-Log.md`.

## Summary

Ubuntu 22.04 ships Python 3.10; Ubuntu 24.04 ships Python 3.12. CMWEB's pinned packages predate 3.12, so `make install` and Django startup fail on 24.04. Getting a working local site took four kinds of fix:

1. **A new `etc/requirements-24.txt`**, with 15 packages bumped. The Makefile picks this file automatically on 24.04.
2. **A code fix for `rpc4django`**, which calls `inspect.getargspec`, removed in Python 3.11.
3. **Local configuration**: `cmweb/secure.py` and the site object.
4. **A one-off `migrate --skip-checks`**, because the URL config queries the database at import time.

The failures appeared one at a time, in this order:

| # | Symptom | Cause | Fix |
| --- | --- | --- | --- |
| 1 | `make install` fails compiling `lxml` and `pyodbc` | Old C extensions use CPython APIs removed in 3.11/3.12 | `lxml==5.2.2`, `pyodbc==5.1.0` (prebuilt cp312 wheels) |
| 2 | `ImportError` from `six.moves` | `six==1.15.0` uses `find_module`/`load_module`, removed in 3.12 | `six==1.17.0` |
| 3 | `cannot import name 'Celery'` | Misleading message. Underneath: `kombu==5.2.4` calls `entry_points().get()`, which no longer exists in 3.12 | Upgrade the Celery stack together (see below) |
| 4 | pip conflict: `celery[sqs] 5.3.6` vs `urllib3==1.26.15` | `celery[sqs]` needs `urllib3>=1.26.16` | `urllib3==1.26.20` (last 1.26.x; botocore 1.34 rejects 2.x) |
| 5 | `module 'inspect' has no attribute 'getargspec'` | `rpc4django==0.6.0` uses a function removed in 3.11 | Shim in `cmweb/__init__.py` (section 3) |
| 6 | `Could not import 'rest_framework.pagination.LimitOffsetPagination'` | Misleading message. Underneath: `Markdown==3.3.4` calls `entry_points().get()` | `Markdown==3.6` |
| 7 | `No module named 'cmweb.secure'`, then `NameError` on `OPENSEARCH_HOST` | `secure.py` is untracked and missing in a fresh checkout | Create `secure.py` (section 4) |
| 8 | `no such table: django_site` during `migrate` | `cmweb/urls.py` builds feeds that query `django_site` at import time | `./manage.py migrate --skip-checks` once (section 5) |
| 9 | `'Settings' object has no attribute 'SITE_ID'` in the shell | `SITE_ID` isn't set; the feeds use `FEED_SITE_ID = 1` instead | Use site id `1` (section 5) |
| 10 | No symptom at startup. An import check of every pinned package (section 1) shows `Babel` and `pygraphviz` failing with `cannot import name 'MutableMapping' from 'collections'`, and `paramiko` failing with `SyntaxError: invalid decimal literal` | Pre-3.10 releases; CMWEB code doesn't import them, so `check` and `runserver` never load them | `Babel==2.16.0`, `paramiko==3.4.1`, `pygraphviz==1.13` |

Only #1 stops `make install`. #2, #3, #5 and #6 appear at the first `manage.py` command. #10 only shows
up in the import check.

## 1. Package changes: `cmweb-project/etc/requirements-24.txt`

Start from `requirements-22.txt` and change these lines:

| Package | 22.04 pin | 24.04 pin | Reason |
| --- | --- | --- | --- |
| lxml | 4.8.0 | 5.2.2 | Does not compile on Python 3.12 |
| pyodbc | 4.0.32 | 5.1.0 | Does not compile on Python 3.12 (`PyUnicode_FromUnicode` removed) |
| six | 1.15.0 | 1.17.0 | `six.moves` import fails on 3.12 |
| Markdown | 3.3.4 | 3.6 | `entry_points().get` error on 3.12; breaks DRF import |
| celery[sqs] | 5.2.7 | 5.3.6 | First Celery release with 3.12 support |
| kombu | 5.2.4 | 5.3.7 | `entry_points().get` error on 3.12 |
| billiard | 3.6.4.0 | 4.2.0 | Required by Celery 5.3 |
| vine | 5.0.0 | 5.1.0 | Required by Celery 5.3 |
| amqp | 5.0.9 | 5.2.0 | Matches kombu 5.3 |
| boto3 | 1.26.93 | 1.34.162 | Needed by kombu[sqs] 5.3 |
| django-celery-results | 2.3.0 | 2.5.1 | Django 5.2 support |
| urllib3 | 1.26.15 | 1.26.20 | celery[sqs] 5.3.6 needs ≥ 1.26.16. Stays on 1.26.x to change as little as possible (botocore 1.34 caps urllib3 below 1.27 only on Python < 3.10) |
| Babel | 2.4.0 | 2.16.0 | `collections.MutableMapping` import fails (removed in 3.10). Required by `flower`, which still imports fine |
| paramiko | 1.15.2 | 3.4.1 | Python 2-era source: `SyntaxError` on import. Pulls in `bcrypt` and `pynacl` (unpinned); drops `pycrypto` |
| pygraphviz | 1.3.1 | 1.13 | `collections.MutableMapping` import fails. No cp312 wheel: builds from source against `libgraphviz-dev` (already in the apt list) |

The Celery packages (`celery`, `kombu`, `billiard`, `vine`, `amqp`, `boto3`, `django-celery-results`) have to move together, because Celery 5.3 requires the newer versions of the others.

### Full file

This is the full `requirements-24.txt` with all 15 changes applied. The PDF's final printed copy still showed `Markdown==3.3.4`, because the Markdown fix came after it, and predates the `Babel`, `paramiko` and `pygraphviz` fixes. Both are corrected here.

```
amqp==5.2.0
asn1crypto==0.22.0
Babel==2.16.0
beautifulsoup4==4.9.0
billiard==4.2.0
boto3==1.34.162
c2dclient==0.1.2
celery[sqs]==5.3.6
certifi==2022.12.07
cffi==1.15.0
chardet==3.0.4
cmwebclient==0.1.8
commit-message==0.1.1
commit-message-checker==0.2.0
cryptography==37.0.2
defusedxml==0.6.0
Django==5.2.8
django-appconf==1.0.4
django-auth-ldap==2.2.0
django-compressor==4.6.0
django-contrib-comments==2.1.0
django-crispy-forms==1.12.0
django-extensions==3.2.3
django-filter==2.4.0
django-fsm==2.7.1
django-grappelli==4.0.2
django-opensearch-dsl==0.6.2
django-pagination-bootstrap==2.4.6
django-reversion==5.0.5
django-tagging==0.5.0
django-session-timeout==0.1.0
django-sitetree==1.17.3
djangorestframework==3.14.0
djangorestframework-jsonp==1.0.2
djangorestframework-xml==2.0.0
django-rest-swagger==2.1.1
dulwich==0.11.0
ecdsa==0.11
envoy==0.0.2a0
flower==0.9.0
futures==3.1.1
generic-pages==0.1.1
idna==2.5
ipaddress==1.0.18
isoweek==1.2.0
jenkinsclient==0.1.1
jiraapi==0.4.0
kombu==5.3.7
ldap3==2.5.1
lxml==5.2.2
Markdown==3.6
markdown2==2.1.0
mplusclient==0.1.4
ndg-httpsclient==0.4.2
nvlayer==0.1.0
nvmerge==0.1.0
objectgenerator==0.1.0
paramiko==3.4.1
Paste==3.10.0
pydocstyle==3.0.0
pycodestyle==2.4.0
psycopg2-binary==2.9.9
pyasn1==0.4.8
pycparser==2.18
pyflakes==2.3.1
pygerrit2==2.0.15
pygraphviz==1.13
pyodbc==5.1.0
pyOpenSSL==22.0.0
pyproject-toml==0.0.10
pysolr==3.2.0
python-dateutil==2.9.0
python-debian==0.1.48
python-json-logger==0.1.11
python-ldap==3.3.1
pymemcache==4.0.0
pytz==2021.3
django-celery-results==2.5.1
rcssmin==1.2.1
repo-manifest==0.2.5
requests==2.32.0
rjsmin==1.2.4
rpc4django==0.6.0
runcmd==0.0.4
simplejson==3.13.2
six==1.17.0
somc-decorators==0.1.0
somc-django-inlines==1.1.1
somc-dmsclient==0.1.0
somcutil==0.1.0
tornado==4.2
unittest-xml-reporting==3.2.0
urllib3==1.26.20
vendorrelease==0.1.3
vine==5.1.0
xlrd==1.0.0
```

### Verifying the package list

`manage.py check` only proves the packages it happens to import. To test every pin, run
`Tickets/check_imports_py312.py` from the `site` directory after `make install`. It imports each
package's modules in a separate process after `django.setup()` and reports `OK`, `WARN`, `FAIL`,
`HANG`, `MISSING` or `VERSION`:

```bash
../ENV/bin/python /path/to/check_imports_py312.py etc/requirements-24.txt 2>&1 | tee /tmp/import-check.txt
grep -vE '^OK ' /tmp/import-check.txt        # problems + summary
../ENV/bin/pip check                         # dependency conflicts
```

Result with this file (2026-12-06): `SUMMARY: NOMOD=1, OK=97, WARN=3`, and `pip check` reports
`No broken requirements found.` The leftovers are harmless:

- `futures==3.1.1` (`NOMOD`) is a Python 2 backport that installs nothing on Python 3. It's yanked for
  Python 3 and can be removed.
- `python-debian` warns about the old `deb822` / `debian_bundle` module names.
  `explorer/management/c2d.py` imports `debian` first and only falls back to `debian_bundle`.
- `pytz==2021.3` warns that `datetime.utcfromtimestamp()` is deprecated.

### Old pins that still work

The earlier version of this doc guessed which old pins would break next. The import check settled
it. These all **import fine** on 3.12 and were left alone:

| Package | Pin | Verified | Still worth upgrading later? |
| --- | --- | --- | --- |
| tornado / flower | 4.2 / 0.9.0 | ✅ import OK | Only if Flower is actually run (it isn't deployed) |
| ecdsa | 0.11 | ✅ | Very old; no known use |
| cryptography / pyOpenSSL | 37.0.2 / 22.0.0 | ✅ | Run-time OpenSSL behaviour not yet exercised |
| djangorestframework | 3.14.0 | ✅ | Predates Django 5.2; `3.16.0` declares support |
| rpc4django | 0.6.0 | ✅ with the shim (section 3) | Unmaintained |
| django-rest-swagger | 2.1.1 | ✅ | Unmaintained |
| requests | 2.32.0 | ✅ | Yanked (CVE fix conflict); `2.32.4` or newer |
| ipaddress | 1.0.18 | ✅ | Pointless on Python 3; shadowed by the standard library |

An import check only proves that a package loads. Run-time paths (SSH through `paramiko`, Celery tasks,
the RPC endpoint) still need `make test` (section 7).

Keep the Makefile's `setuptools<82` pin: `coreapi` (pulled in by `django-rest-swagger`) still imports `pkg_resources`, which setuptools 82 removes.

## 2. How the Makefile picks the file

`cmweb-project/Makefile` chooses the file by Ubuntu major version, so nothing else needs changing for it to be used:

```make
OS_VERSION := $(shell lsb_release --release | cut -f2 | cut -d. -f1)    # 24 on Ubuntu 24.04
$(call pip3-install,-r $(LOCAL_PATH)/etc/requirements-$(OS_VERSION).txt)
```

Editing `requirements-24.txt` makes the next `make install` re-run the pip step, because the file is a dependency of that step.

Running `make install` without `NO_APT_INSTALL=1` (web servers, local machines) also reads `etc/apt-get-24.list`. That file doesn't exist yet. Create it from `apt-get-22.list` and check the package names against 24.04.

## 3. Code fix: `rpc4django` and `inspect.getargspec`

`rpc4django==0.6.0` calls `inspect.getargspec`, which was removed in Python 3.11. `cmweb-app/explorer/__init__.py:11` imports `rpc4django`, so every `manage.py` command fails at startup.

**Fix to commit:** add this at the very top of `cmweb-project/cmweb/__init__.py`, above all other imports. `cmweb` is imported before `apps.explorer`, so the shim is in place before `rpc4django` loads:

```python
import inspect
if not hasattr(inspect, "getargspec"):
    inspect.getargspec = lambda f: inspect.getfullargspec(f)[:4]
```

`getfullargspec` returns 7 fields and `rpc4django` unpacks 4, so the slice keeps `args`, `varargs`, `varkw`, `defaults`.

**Local-only alternative:** patch the installed package. This is lost whenever the virtualenv is rebuilt, so it doesn't work for Jenkins, which builds a fresh virtualenv on every run:

```bash
sed -i 's/inspect.getargspec(method)/inspect.getfullargspec(method)[:4]/' \
  ../ENV/lib/python3.12/site-packages/rpc4django/rpcdispatcher.py
```

## 4. Local configuration: `cmweb/secure.py`

`settings.py` imports `cmweb/secure.py` inside a `try/except` (line 563), so a missing file only prints `ModuleNotFoundError("No module named 'cmweb.secure'")`. The database then falls back to SQLite, which is fine for local work.

**Correction to the PDF:** it said `secure.py` isn't needed locally. That's not quite right. `settings.py` line 585 reads `OPENSEARCH_HOST`, `OPENSEARCH_AUTH_USERNAME` and `OPENSEARCH_AUTH_PASSWORD` outside the `try`, so without them settings fails with `NameError`. In the session, this was worked around by commenting those lines out of `settings.py`.

Copying `cmweb/dev_template.py` to `secure.py` is **not enough** on its own: the template defines `DEBUG`, `CACHES` and media paths, but not the OpenSearch names. For local development, create `secure.py` with placeholder OpenSearch values (`OPENSEARCH_DSL_AUTOSYNC = False`, so nothing connects on save):

```python
# cmweb-project/cmweb/secure.py  (untracked, local only)
from .dev_template import *  # noqa

OPENSEARCH_HOST = 'https://localhost:9200'
OPENSEARCH_AUTH_USERNAME = 'local'
OPENSEARCH_AUTH_PASSWORD = 'local'
```

Then undo any lines commented out of `settings.py`.

## 5. First-time local setup on Ubuntu 24.04

Run everything from the `site` directory (the `cmweb-project` checkout), with `cmweb-app` checked out at `site/apps/`.

1. **Install packages**, after section 1 and section 3 are in place:

   ```bash
   make install
   source ../ENV/bin/activate
   python --version          # 3.12.x
   ./manage.py check
   ```

2. **Create the tables once without system checks.** A plain `migrate` fails with `no such table: django_site`: the checks import `cmweb/urls.py`, whose feed classes (`blog/feeds.py:117`) query `django_site` when they are built:

   ```bash
   ./manage.py migrate --skip-checks
   ```

   After this, `migrate`, `check` and `runserver` work normally.

3. **Point the site object at localhost.** The feeds look up the site by `FEED_SITE_ID = 1` (`cmweb/settings.py:219`); `SITE_ID` is not set. `migrate` already creates site `1` (`example.com`), so update it rather than creating a second one:

   ```bash
   ./manage.py shell
   ```
   ```python
   from django.contrib.sites.models import Site
   Site.objects.update_or_create(id=1, defaults={"domain": "localhost:8000", "name": "localhost"})
   Site.objects.all().values()
   exit()
   ```

4. **Use Django's login page instead of the LDAP redirect** (local only, don't commit). In `cmweb/urls.py` line 44, replace:

   ```python
   re_path(r'^accounts/login/?$', RedirectToUrl.as_view()),
   ```
   with:
   ```python
   re_path(r'^accounts/login/?$', auth_views.LoginView.as_view()),
   ```
   and add `from django.contrib.auth import views as auth_views` at the top if it isn't there.

5. **Load the sample data:**

   ```bash
   make install-testdata
   ```

   If it fails, delete the dev database (`rm ../cm_web_db`) and repeat steps 2 and 3.

6. **Run the server:**

   ```bash
   ./manage.py runserver        # or 0:8000 to listen on all interfaces
   ```

   Open http://localhost:8000/admin/ and log in with the dev admin account from the project's development docs.

## 6. What carries over to Jenkins and the web servers

| Fix | Local | Jenkins jobs | Web servers |
| --- | --- | --- | --- |
| `requirements-24.txt` | Needed | Needed: every job runs `make install` | Needed |
| `apt-get-24.list` | Needed for plain `make install` | Not used (`NO_APT_INSTALL=1`); agent image must have the packages | Needed |
| `rpc4django` shim in `cmweb/__init__.py` | Needed | Needed: must be in the repo, not a venv patch | Needed |
| `secure.py` with OpenSearch values | Placeholder values | Written by the job (`cmweb-generate-settings` macro) | Rendered by Ansible from the vault |
| `migrate --skip-checks`, site object, login URL change | Local setup only | No | No |

The Jenkins side (node labels, rollout) is covered in `Tickets/Ticket2-Ubuntu24-JJB.md`.

## 7. Open points

- [ ] Commit `requirements-24.txt` and the `rpc4django` shim to `cloudj2`.
- [ ] Create `apt-get-24.list` and check its package names on 24.04.
- [ ] Run `make test` on 24.04. So far only `check`, `migrate` and `runserver` have been exercised.
- [x] Import-check every pinned package on 3.12: done 2026-12-06, which led to the three extra fixes (`Babel`, `paramiko`, `pygraphviz`).
- [ ] Decide whether to remove `futures` and `ipaddress`, and upgrade `requests` (yanked 2.32.0).
- [ ] `bcrypt` and `pynacl` (new `paramiko` dependencies) are unpinned; pin them if reproducible builds matter.
- [ ] The venv path changed between `/mnt/sdd3/LT/Kashif/Arkajyoti/ENV` and `/mnt/sdd2/LT/Arka/CMWEB/ENV` during the session. Make sure every hand-applied fix is in the checkout that will be committed.
