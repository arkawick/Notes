# Ubuntu 24.04 / Python 3.12: from-scratch verification log

**Purpose:** verify `Tickets/Ubuntu24-Python312-Migration.md` by setting CMWEB up again on a clean
Ubuntu 24.04 machine, recording every error and every change made along the way.
**Started:** 2026-12-06
**Status:** in progress

> The run happens on a separate Ubuntu 24.04 machine. Output is pasted in from there; this Windows
> workspace only holds the log and the reference code. Paths and file states in this log refer to
> that machine, not to this one.

## How this log works

- Each error goes in the **Error log** with the exact message, the command that produced it, and what
  fixed it.
- Each error is matched against the doc's expected failure list (E1–E9 below). A match confirms the
  doc; anything else is a **new finding** that the doc is missing.
- Every change to a file (repo or venv) goes in the **Change register**, marked as *commit* (must go
  into the repo for Jenkins and the web servers) or *local only*.
- At the end, **Doc corrections** lists what to change in the migration doc.

## Original setup instructions (upstream, as given)

The official CMWEB getting-started guide, recorded as the baseline this run follows. It was written
for older Ubuntu releases; the notes after it list where it differs from what 24.04 needs.

**Source code and prerequisites**

```bash
repo init -u git://review-plus.ptc.sony.co.jp/cmweb-manifest -b cloudj2
repo sync
cd site
make install
```

**Local environment setup.** Activate the virtual environment, then run the initial migration on the
SQLite database:

```bash
./manage.py migrate
```

CMWEB uses Django's Site framework. To access it locally on `localhost:8000`, create a site object
from the Django shell:

```bash
./manage.py shell
```
```python
from django.contrib.sites.models import Site
Site.objects.create(domain='localhost:8000', name='localhost')
exit()
```

**Getting started.** Locally, Django's default login is used instead of LDAP. In `site/cmweb/urls.py`
replace

```python
re_path(r'^accounts/login/?$', RedirectToUrl.as_view()),
```
with
```python
re_path(r'^accounts/login/?$', auth_views.LoginView.as_view()),
```

**Test data setup.** The source comes with pre-indexed data to initialise the local SQLite database:

```bash
make install-testdata
```

To update the database with the latest information from C2D and other sources:

```bash
make index-testdata
```

**Running the test server**

```bash
./manage.py runserver          # listens on 127.0.0.1:8000
./manage.py runserver 0:8000   # listens on all interfaces, so others can reach it
```

Many features require login. In production this is automatic; on the test server, log in manually at
http://localhost:8000/admin/ with the default dev admin account: username `admin`, password `s3cr17`.

**Code kwalitee.** Follow PEP 8, and analyse code with pyflakes:

```bash
make kwalitee
```

### Where the original guide differs from what 24.04 needs

| # | Original step | Expected issue on 24.04 | Per migration doc |
| --- | --- | --- | --- |
| O1 | `make install` | Fails: no `requirements-24.txt` / `apt-get-24.list`, and the 3.12 package failures (E1–E6, E10) | Create both files first; add the `rpc4django` shim |
| O2 | (not mentioned) | `secure.py` missing → `NameError: OPENSEARCH_HOST` (E7) | Create `secure.py` with placeholder OpenSearch values |
| O3 | `./manage.py migrate` | `no such table: django_site` (E8) | `migrate --skip-checks` the first time |
| O4 | `Site.objects.create(...)` | Creates a **second** site (id 2). The feeds read `FEED_SITE_ID = 1`, which still says `example.com` | Update site id 1 with `update_or_create(id=1, ...)` |
| O5 | Login URL change | `auth_views` is already imported in `urls.py:4`; only line 44 changes | Same; local only, never commit |
| O6 | `make index-testdata` | Needs C2D and other internal sources; may not work from the test machine | Optional for this run |
| O7 | `make kwalitee` | Not yet run on 24.04 | Step 15 |

## Environment

| Item | Value |
| --- | --- |
| Machine / host | `LXJ00010724`, user `lt9004099841` |
| `lsb_release -a` | Ubuntu 24.04 (`noble`, from the apt sources) |
| `python3 --version` | 3.12.3 (`python --version` inside the venv) |
| Checkout path (`site`) | `/mnt/ssd/LT9004099841/Test/site` |
| `cmweb-app` at `site/apps` (clone or symlink?) | |
| Virtualenv path | `/mnt/ssd/LT9004099841/Test/ENV` (the Makefile default `../ENV`) |
| Branch / `repo manifest -r` revision | `cloudj2` (assumed from the original guide) |
| `make install` variant (with or without `NO_APT_INSTALL=1`) | Plain `make install` (runs `sudo apt-get`) |
| pip index | `ptcrepo.jfrog.io/artifactory/api/pypi/pypi` (internal Artifactory mirror) |

**Approach chosen:** the run starts from **unchanged copies of the 22 files**
(`cp apt-get-22.list apt-get-24.list`, `cp requirements-22.txt requirements-24.txt`) and applies fixes
one error at a time. This reproduces the failure chain, so each fix in the migration doc is checked
against the error it claims to solve.

## Pre-check (done before the run, against the code on 2026-12-06)

All file and line references in the migration doc match the current code:

| Doc claim | Checked | Result |
| --- | --- | --- |
| Makefile picks `etc/requirements-$(OS_VERSION).txt` and `etc/apt-get-$(OS_VERSION).list` | `Makefile:29,142-146,159-164` | ✅ |
| `requirements-24.txt` and `apt-get-24.list` don't exist yet | `etc/` holds only the 20 and 22 files | ✅ |
| The doc's full `requirements-24.txt` differs from `requirements-22.txt` in exactly the 12 listed packages | diff | ✅ |
| `secure.py` import inside `try` at `settings.py:563`; `OPENSEARCH_*` read unguarded at 585-587 | grep | ✅ |
| `FEED_SITE_ID = 1` at `settings.py:219`; no `SITE_ID` | grep | ✅ |
| `RedirectToUrl` login at `cmweb/urls.py:44`; `auth_views` already imported (line 4) | grep | ✅ (no new import needed) |
| `rpc4django` imported at `cmweb-app/explorer/__init__.py:11` | grep | ✅ |
| Feeds query `Site` at import time, `blog/feeds.py:35,72,117` | grep | ✅ |
| `cmweb/secure.py` absent from the checkout | `ls cmweb/` | ✅ |

**Note for the `rpc4django` shim:** `cmweb/__init__.py` starts with a docstring, then imports
`six.moves` and `cmweb.celery`. Put the shim **after the docstring** (pydocstyle needs the docstring
first) and **before** `from cmweb.celery import ...`.

## Expected failures (from the migration doc)

| ID | Expected symptom | Expected fix | Seen? | Log # |
| --- | --- | --- | --- | --- |
| E1 | `make install` fails compiling `lxml` / `pyodbc` | `lxml==5.2.2`, `pyodbc==5.1.0` | ✅ Yes | #1 |
| E2 | `ImportError` from `six.moves` | `six==1.17.0` | ✅ Yes, as `ModuleNotFoundError: No module named 'six.moves'` at `cmweb/__init__.py:5` | #2 |
| E3 | `cannot import name 'Celery'` (kombu `entry_points().get`) | Celery stack upgrade | ✅ Yes, symptom and underlying cause both confirmed (`kombu/utils/compat.py:82`, `'EntryPoints' object has no attribute 'get'`) | #3 |
| E4 | pip conflict `celery[sqs] 5.3.6` vs `urllib3==1.26.15` | `urllib3==1.26.20` | ✅ Yes, exact match (`ResolutionImpossible`) | #4 |
| E5 | `module 'inspect' has no attribute 'getargspec'` | shim in `cmweb/__init__.py` | ✅ Yes, exact match, at `rpc4django/rpcdispatcher.py:109` via `apps/explorer/__init__.py:11`. Appeared **after** E7, not before | #6 |
| E6 | `Could not import 'rest_framework.pagination.LimitOffsetPagination'` (Markdown) | `Markdown==3.6` | ✅ Yes, but surfaced **directly** as `AttributeError: 'EntryPoints' object has no attribute 'get'` at `markdown/util.py:87`, via `api/urls.py:3` → DRF `compat.py:72`. The doc's misleading message did not appear | #8 |
| E7 | `No module named 'cmweb.secure'`, then `NameError: OPENSEARCH_HOST` | create `secure.py` | ✅ Yes, exact match, at `settings.py:585`. Came **before** E5 (confirms D6) | #5 |
| E8 | `no such table: django_site` during `migrate` | `migrate --skip-checks` once | ✅ Yes, at `blog/feeds.py:117` via `cmweb/urls.py:23`. Hit on `check` (before any `migrate`), not only on `migrate` | #7 |
| E9 | `'Settings' object has no attribute 'SITE_ID'` | use site id `1` | | |
| E10 | `apt-get-24.list` missing (plain `make install` only) | create from `apt-get-22.list` | Avoided: the file was copied before the first `make install`; the apt step then passed unchanged (see C1) | — |

If you apply the doc's full `requirements-24.txt` up front, E1–E4 and E6 should **not** appear. That's
the main thing this run verifies.

## Steps checklist

| # | Step | Result | Notes |
| --- | --- | --- | --- |
| 1 | Fresh checkout, `cmweb-app` at `site/apps` | ✅ | `/mnt/ssd/LT9004099841/Test/site` |
| 2 | Create `etc/requirements-24.txt` (doc section 1) | 🔄 In progress | Copied from 22 unchanged; pins are being fixed one error at a time |
| 3 | Create `etc/apt-get-24.list` (if not using `NO_APT_INSTALL=1`) | ✅ | Copied from 22 unchanged; the apt step passed on 24.04 with no edits |
| 4 | Add `rpc4django` shim to `cmweb/__init__.py` (doc section 3) | ✅ | Placed after the `__future__` import (D8); `check` now gets past `django.setup()` |
| 5 | Create `cmweb/secure.py` (doc section 4) | ⏭️ Skipped (decision) | Not created on this machine. The local `settings.py` edit (C7) is kept instead. `No module named 'cmweb.secure'` is printed on every command and can be ignored. **`settings.py` must not be committed from this checkout** |
| 6 | `make install` | ✅ Attempt 5 passed (after C6) | Attempt 1 failed (#1). Attempts 2–3 passed. Attempt 4 failed (#4). Attempt 5 swapped in the Celery stack + `urllib3 1.26.20` cleanly |
| 7b | Import-check all 96 pinned packages (Phase 1b) | ✅ Run 3: all OK after #10 fix | `check_imports_py312.py` + `pip check` |
| 7 | `./manage.py check` | ✅ Attempt 7 passed | `System check identified no issues (0 silenced).` Earlier: 1 `six.moves` (#2), 2 `Celery` (#3), 3 `OPENSEARCH_HOST` (#5), 4 `getargspec` (#6), 5 `django_site` (#7), 6 `Markdown` (#8). Warnings W1, W2 remain |
| 8 | `./manage.py migrate --skip-checks` | ✅ (inferred) | Output not pasted; `check` attempt 6 got past the feed queries, so the tables exist |
| 9 | Plain `./manage.py migrate` and `check` afterwards | ✅ with a warning (N2) | `check`: no issues. `migrate`: "No migrations to apply", **but** 18 apps have model changes with no migration (N2) |
| 10 | Site object → `localhost:8000` | ✅ | Before: `[{'id': 1, 'domain': 'example.com', 'name': 'example.com'}]`. After `update_or_create(id=1, ...)`: `[{'id': 1, 'domain': 'localhost:8000', 'name': 'localhost'}]`. Confirms O4: site 1 already exists, so the original guide's `create()` would add a second site the feeds never use |
| 11 | Local login URL change (`urls.py:44`, do not commit) | ✅ (applied) | `sed` run; verification output (`sed -n 44p cmweb/urls.py`) not pasted. Local only (C12) |
| 12 | `make install-testdata` | ❌ Attempt 1 hung (#9) | Stopped at `Processed 10098 object(s)` of 21,929; Ctrl+C traceback confirms a live JIRA call through a proxy |
| 13 | `./manage.py runserver`, browse home, a branch, a label, admin | | |
| 14 | `make test` (never run on 24.04 before) | | |
| 15 | `make kwalitee` on the committed changes | | |
| 16 | `make static` (collectstatic + compress, needed on web servers) | | |
| 17 | One indexing command, e.g. `./manage.py index_labels --help` and a real run if a mirror is available | | |

## Error log

| # | Step | Command | Error (exact, first meaningful line) | Matches | Cause | Fix applied | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 6 | `make install` | `Failed to build installable wheels for some pyproject.toml based projects ╰─> lxml, pyodbc` (`make: *** [Makefile:165: ../ENV/.cmweb-pip-freeze.list] Error 1`) | **E1** ✅ | Both packages build C extensions from source against CPython internals that changed in 3.11/3.12; neither old version has a cp312 wheel | Change `lxml==4.8.0` → `5.2.2` and `pyodbc==4.0.32` → `5.1.0` in `requirements-24.txt` (C3) | ✅ Fixed: attempt 2 of `make install` installed both from cp312 wheels |
| 2 | 7 | `./manage.py check` | `ModuleNotFoundError: No module named 'six.moves'` at `cmweb/__init__.py:5` (`from six.moves import reload_module`) | **E2** ✅ | `six 1.15.0` provides `six.moves` through a meta-path importer using `find_module`/`load_module`, which Python 3.12 no longer calls | `six==1.15.0` → `1.17.0` in `requirements-24.txt` (C4) | ✅ Fixed: pip swapped 1.15.0 → 1.17.0; `check` now gets past line 5 |
| 3 | 7 | `./manage.py check` | `ImportError: cannot import name 'Celery' from 'celery' (.../site-packages/celery/__init__.py)` at `cmweb/celery.py:7`, via `cmweb/__init__.py:8` | **E3** ✅ | Celery 5.2.7 exposes `Celery` lazily; the real import error inside it is swallowed. Doc says: `kombu 5.2.4` calls `entry_points().get()`, gone in 3.12. Diagnostic requested to confirm | Upgrade the Celery stack together: `celery[sqs]` 5.3.6, `kombu` 5.3.7, `billiard` 4.2.0, `vine` 5.1.0, `amqp` 5.2.0, `boto3` 1.34.162, `django-celery-results` 2.5.1 (C5). `urllib3` deliberately left at 1.26.15 to check E4 | ✅ Cause confirmed by diagnostic; pins applied (grep showed all 7). Install blocked by #4 |
| 4 | 6 | `make install` | `ERROR: Cannot install -r ./etc/requirements-24.txt (line 81), celery[sqs]==5.3.6 and urllib3==1.26.15 because these package versions have conflicting dependencies.` | **E4** ✅ | `celery[sqs] 5.3.6` requires `urllib3>=1.26.16` for the `sqs` extra; the pin is 1.26.15. `boto3 1.34.162` → `botocore 1.34.x` requires `urllib3<1.27` on Python < 3.10 only, but stays compatible with 1.26.x | `urllib3==1.26.15` → `1.26.20` (C6) | ✅ Fixed: installed `urllib3-1.26.20`, `celery-5.3.6`, `kombu-5.3.7`, `billiard-4.2.0`, `vine-5.1.0`, `amqp-5.2.0`, `boto3/botocore-1.34.162`, `s3transfer-0.10.4`, `django-celery-results-2.5.1`, new dep `tzdata-2026.6`; `check` got past Celery |
| 5 | 7 | `./manage.py check` | `ModuleNotFoundError("No module named 'cmweb.secure'").` (printed), then `NameError: name 'OPENSEARCH_HOST' is not defined` at `cmweb/settings.py:585` | **E7** ✅ | `secure.py` is untracked and absent in a fresh checkout. `settings.py:562-565` swallows the import error, but `settings.py:585-587` reads `OPENSEARCH_HOST` / `OPENSEARCH_AUTH_*` unguarded | **Workaround used:** quoted the three names in `settings.py` (C7, must be reverted). **Proper fix:** revert `settings.py`, create a minimal `cmweb/secure.py` (C8) | 🔄 Workaround got past it; proper fix given |
| 6 | 7 | `./manage.py check` | `AttributeError: module 'inspect' has no attribute 'getargspec'. Did you mean: 'getargs'?` at `rpc4django/rpcdispatcher.py:109`, via `apps/explorer/__init__.py:11` during `django.setup()` | **E5** ✅ | `rpc4django 0.6.0` calls `inspect.getargspec`, removed in Python 3.11. It runs at import time, when `RPCDispatcher` registers `system.multicall` | Shim in `cmweb/__init__.py`, inserted after the `__future__` import (C9) | ✅ Fixed: `check` got through `django.setup()` and into the URL checks |
| 7 | 7 | `./manage.py check` | `django.db.utils.OperationalError: no such table: django_site` at `apps/blog/feeds.py:117` (`CommentsFeed._site = Site.objects.get(id=site_id)`), via `cmweb/urls.py:23` | **E8** ✅ | The SQLite DB has no tables yet. `check` runs the URL checks, which import `cmweb/urls.py`, which instantiates `CommentsFeed()`, which queries `django_site` in `__init__`. Plain `migrate` runs the same checks first, so it fails the same way | `./manage.py migrate --skip-checks` once | ✅ Fixed: `check` got past `cmweb/urls.py:23` (feeds) |
| 8 | 7 | `./manage.py check` | `AttributeError: 'EntryPoints' object has no attribute 'get'` at `markdown/util.py:87` (`INSTALLED_EXTENSIONS = metadata.entry_points().get('markdown.extensions', ())`), via `cmweb/urls.py:30` → `api/urls.py:3` → `rest_framework/compat.py:72` (`import markdown`) | **E6** ✅ | `Markdown 3.3.4` uses `entry_points().get()`, removed in Python 3.12, the same bug as `kombu` in #3. DRF imports `markdown` optionally in `compat.py`, so any DRF import fails | `Markdown==3.3.4` → `3.6` (C10) | ✅ Fixed: `check` passes with no issues |
| 9 | 12 | `make install-testdata` | No error: hangs indefinitely after `Processed 10098 objects.` | **New (N1)**, not in the doc, not specific to 24.04 | Object 10,099 is the first of 405 `issues.issue` rows. The `issue_post_save` handler (`issues/models.py:228-251`) ignores `raw=True` (fixture loading). For every JIRA-style issue whose project has no `IssueCollection` yet, it calls the JIRA REST API (`get_jira_project` → `https://sony-elp-mc.atlassian.net`). The test machine can't complete that request, and the call has no timeout | Ctrl+C (`loaddata` is atomic, so nothing is half-loaded). Add a `raw` guard to the handler (C11), then re-run | 🔄 Cause confirmed by the Ctrl+C traceback; fix given, re-run pending |
| 10 | 7b | `check_imports_py312.py` | `FAIL` ×3: `Babel 2.4.0` and `pygraphviz 1.3.1` → `ImportError: cannot import name 'MutableMapping' from 'collections'`; `paramiko 1.15.2` → `SyntaxError: invalid decimal literal` | **New**, not in the doc | All three are pre-3.10 releases. CMWEB code imports none of them, so `check` and `runserver` never load them | Upgrade the pins (C13–C15), `make install`, re-run the import check | ✅ Fixed: run 3 has 97 OK, 0 FAIL; `pip check` clean |
| — | 9 | `./manage.py migrate` | Not an error: `Your models in app(s): 'backend', 'base', 'blog', 'cmjenkins', 'dashboards', 'django_comments', 'generic_pages', 'harvest', 'historian', 'issues', 'packages', 'product_packages', 'rebase', 'request', 'sitetree', 'tagging', 'type_approval', 'vendorsync' have changes that are not yet reflected in a migration` | **New (N2)**, not in the doc | Not yet known. Probably not 24.04-specific: the same `Django==5.2.8` is pinned for 22.04. Needs a dry run to see what Django wants to change | Diagnose only (`makemigrations --dry-run`); **don't** create migrations in this run | 🔍 Diagnostic given |

> **Decision (2026-12-06):** `secure.py` is not needed for this local run. E7 is handled by the local
> `settings.py` edit (C7). Before committing anything from this checkout, run
> `git checkout -- cmweb/settings.py` or stage files individually, so C7 never reaches the repo.

Full tracebacks go under the matching heading below.

### Tracebacks

### #1: `lxml` and `pyodbc` fail to compile

The apt step ran with no errors. pip then resolved all of `requirements-24.txt` (a copy of 22) and
failed at the wheel-build stage:

```
Building wheels for collected packages: lxml, pyodbc, pycurl
  Building wheel for lxml (pyproject.toml) ... error
      Building lxml version 4.8.0.
      Building without Cython.
      Building against libxml2 2.9.14 and libxslt 1.1.39
      src/lxml/etree.c:262237:34: error: 'PyThreadState' {aka 'struct _ts'} has no member named 'curexc_traceback'
      src/lxml/etree.c:263183:51: error: 'PyLongObject' {aka 'struct _longobject'} has no member named 'ob_digit'
      src/lxml/etree.c:265439:14: error: invalid use of incomplete typedef 'PyFrameObject' {aka 'struct _frame'}
      src/lxml/etree.c:267370:53: error: 'PyGenObject' has no member named 'gi_code'
      ... (same two errors repeated for every __Pyx_PyInt_As_* helper)
  ERROR: Failed building wheel for lxml
  Building wheel for pyodbc (pyproject.toml) ... error
      x86_64-linux-gnu-g++ ... -DPYODBC_VERSION=4.0.32 ... -c src/buffer.cpp
      src/pyodbccompat.h:75:12: error: 'PyUnicode_FromUnicode' was not declared in this scope
      src/pyodbccompat.h:86:12: error: 'PyUnicode_AS_UNICODE' was not declared in this scope
      src/pyodbccompat.h:126:40: error: 'PyUnicode_GET_SIZE' was not declared in this scope
  ERROR: Failed building wheel for pyodbc
  Building wheel for pycurl (pyproject.toml) ... done
Failed to build lxml pyodbc
make: *** [Makefile:165: ../ENV/.cmweb-pip-freeze.list] Error 1
```

**Why:**
- `lxml 4.8.0`'s shipped `etree.c` was generated by an old Cython that reaches into CPython structs
  (`curexc_traceback`, `ob_digit`, `PyFrameObject.f_back`, `gi_code`) that 3.11/3.12 made private
  or removed. "Building without Cython" means it can't regenerate the C file.
- `pyodbc 4.0.32` uses the legacy `Py_UNICODE` API (`PyUnicode_FromUnicode`, `PyUnicode_AS_UNICODE`,
  `PyUnicode_GET_SIZE`), removed in Python 3.12 (PEP 623).
- Both newer pins ship prebuilt `cp312` manylinux wheels, so pip downloads instead of compiling.

**Fix (run on the Ubuntu machine, in `site/`):**

```bash
sed -i -e 's/^lxml==4.8.0$/lxml==5.2.2/' \
       -e 's/^pyodbc==4.0.32$/pyodbc==5.1.0/' etc/requirements-24.txt
grep -E '^(lxml|pyodbc)==' etc/requirements-24.txt   # expect lxml==5.2.2, pyodbc==5.1.0
make install
```

**Side observations from the same run (not errors):**
- `pycurl 7.44.1` built from source successfully. It comes in through `celery[sqs]` / `kombu[sqs]`
  and needs `libcurl4-openssl-dev` / `libssl-dev`, which the copied apt list already provides.
- pip warned about two **yanked** pins: `futures==3.1.1` ("Does not declare incompatibility with
  Python 3") and `requests==2.32.0` ("conflicts with CVE-2024-35195 mitigation"). Both install; both
  are already in the doc's "may break next" table. Not blocking.

**Result of the fix:** `make install` attempt 2 downloaded `lxml-5.2.2-cp312-...manylinux_2_28` and
`pyodbc-5.1.0-cp312-...manylinux2014` wheels and installed every package. ✅

### #2: `six.moves` not found

```
(ENV) $ python --version
Python 3.12.3
(ENV) $ ./manage.py check
Traceback (most recent call last):
  File ".../site/./manage.py", line 10, in <module>
    execute_from_command_line(sys.argv)
  ...
  File ".../django/core/management/commands/check.py", line 47, in add_arguments
    choices=tuple(connections),
  ...
  File ".../django/conf/__init__.py", line 166, in __init__
    mod = importlib.import_module(self.SETTINGS_MODULE)
  ...
  File "/mnt/ssd/LT9004099841/Test/site/cmweb/__init__.py", line 5, in <module>
    from six.moves import reload_module
ModuleNotFoundError: No module named 'six.moves'
```

**Why:** `six.moves` is not a real package; `six` registers a custom importer that builds it on
demand. `six 1.15.0`'s importer only implements the old `find_module`/`load_module` protocol, which
Python 3.12 stopped calling (it uses `find_spec`/`exec_module`). `six 1.16.0` added the new protocol.
It fails here first because `cmweb/__init__.py` is imported to load `cmweb.settings`, before Django
does anything else.

**Fix (on the Ubuntu machine, in `site/`, venv active):**

```bash
sed -i 's/^six==1.15.0$/six==1.17.0/' etc/requirements-24.txt
grep '^six==' etc/requirements-24.txt     # expect six==1.17.0
make install                              # re-runs pip because requirements-24.txt changed
./manage.py check
```

**Side observations from `make install` attempt 2 (not errors):**
- `pycrypto 2.6.1`, `tornado 4.2`, `dulwich 0.11.0`, `pygraphviz 1.3.1`, `python-ldap 3.3.1` and
  `simplejson 3.13.2` all installed from locally built cp312 wheels (`Using cached ...-cp312-...linux_x86_64.whl`).
  They build on 3.12; whether they *import* cleanly is still unknown (`pycrypto` and `tornado` are on
  the "may break next" list).
- pip **backtracked `opensearch-py`** from 3.2.0 down to **2.3.2** (unpinned, pulled in by
  `django-opensearch-dsl`). Newer `opensearch-py` releases need a newer `urllib3` than the pinned
  `1.26.15`. Not an error, but the installed version depends on the `urllib3` pin, so expect it to
  change when `urllib3` moves to `1.26.20` (E4). Worth pinning explicitly in `requirements-24.txt` so
  Jenkins and the web servers get the same version.

**Result of the fix:** `make install` swapped `six-1.15.0` for `six-1.17.0`, and `check` got past
`cmweb/__init__.py:5`. ✅

### #3: `cannot import name 'Celery'`

```
(ENV) $ ./manage.py check
Traceback (most recent call last):
  ...
  File "/mnt/ssd/LT9004099841/Test/site/cmweb/__init__.py", line 8, in <module>
    from cmweb.celery import app as celery_app
  File "/mnt/ssd/LT9004099841/Test/site/cmweb/celery.py", line 7, in <module>
    from celery import Celery
ImportError: cannot import name 'Celery' from 'celery' (/mnt/ssd/LT9004099841/Test/ENV/lib/python3.12/site-packages/celery/__init__.py)
```

**Why the message is misleading:** `celery/__init__.py` doesn't define `Celery` directly. It replaces
itself with a lazy module (`celery.local.recreate_module`) that imports `celery.app.base` on first
attribute access. If that inner import raises, Python reports only "cannot import name 'Celery'", and
the real error is lost. The migration doc says the real error is `kombu 5.2.4` calling
`importlib.metadata.entry_points().get(...)`: Python 3.12 returns an `EntryPoints` object with no
`.get()` method (deprecated in 3.10, removed in 3.12).

**Diagnostic (to confirm the real cause, before fixing):**

```bash
python -c "import celery.app.base"
```

Expected: a traceback ending in `kombu/...` with `AttributeError: 'EntryPoints' object has no attribute 'get'`.

**Fix (on the Ubuntu machine, in `site/`, venv active):** the Celery packages pin each other, so they
move together. `urllib3` is left at 1.26.15 on purpose, to check that E4 appears as the doc predicts.

```bash
sed -i -e 's/^celery\[sqs\]==5.2.7$/celery[sqs]==5.3.6/' \
       -e 's/^kombu==5.2.4$/kombu==5.3.7/' \
       -e 's/^billiard==3.6.4.0$/billiard==4.2.0/' \
       -e 's/^vine==5.0.0$/vine==5.1.0/' \
       -e 's/^amqp==5.0.9$/amqp==5.2.0/' \
       -e 's/^boto3==1.26.93$/boto3==1.34.162/' \
       -e 's/^django-celery-results==2.3.0$/django-celery-results==2.5.1/' \
       etc/requirements-24.txt
grep -E '^(celery\[sqs\]|kombu|billiard|vine|amqp|boto3|django-celery-results)==' etc/requirements-24.txt
make install
```

**Diagnostic result: the doc's root cause is confirmed exactly.**

```
(ENV) $ python -c "import celery.app.base"
Traceback (most recent call last):
  File ".../celery/app/__init__.py", line 2, in <module>
    from celery import _state
  File ".../celery/_state.py", line 15, in <module>
    from celery.utils.threads import LocalStack
  File ".../celery/utils/__init__.py", line 16, in <module>
    from .nodenames import nodename, nodesplit, worker_direct
  File ".../celery/utils/nodenames.py", line 6, in <module>
    from kombu.entity import Exchange, Queue
  File ".../kombu/entity.py", line 7, in <module>
    from .serialization import prepare_accept_content
  File ".../kombu/serialization.py", line 440, in <module>
    for ep, args in entrypoints('kombu.serializers'):  # pragma: no cover
  File ".../kombu/utils/compat.py", line 82, in entrypoints
    for ep in importlib_metadata.entry_points().get(namespace, [])
AttributeError: 'EntryPoints' object has no attribute 'get'
```

The pin edit applied cleanly; `grep` showed all seven new versions.

### #4: pip conflict on `urllib3`

```
ERROR: Cannot install -r ./etc/requirements-24.txt (line 81), celery[sqs]==5.3.6 and urllib3==1.26.15 because these package versions have conflicting dependencies.

The conflict is caused by:
    The user requested urllib3==1.26.15
    requests 2.32.0 depends on urllib3<3 and >=1.21.1
    celery[sqs] 5.3.6 depends on urllib3>=1.26.16; extra == "sqs"

ERROR: ResolutionImpossible
make: *** [Makefile:165: ../ENV/.cmweb-pip-freeze.list] Error 1
```

Before failing, pip spent a while backtracking (`pip is looking at multiple versions of celery[sqs]`,
`This is taking longer than usual`). That's a sign of the conflict, not a separate problem.

**Why:** the `sqs` extra of Celery 5.3.6 requires `urllib3>=1.26.16`. 1.26.20 is the last 1.26.x
release. Staying on 1.26.x (not 2.x) is deliberate: it keeps compatibility with the old `requests`,
`botocore` and other packages pinned here.

**Fix (on the Ubuntu machine, in `site/`, venv active):**

```bash
sed -i 's/^urllib3==1.26.15$/urllib3==1.26.20/' etc/requirements-24.txt
grep '^urllib3==' etc/requirements-24.txt   # expect urllib3==1.26.20
make install
pip show celery kombu urllib3 opensearch-py | grep -E '^(Name|Version)'
./manage.py check
```

**Result of the fix:** pip installed `urllib3-1.26.20` and the whole Celery stack (plus a new
dependency, `tzdata-2026.6`). `opensearch-py` stayed at 2.3.2: pip doesn't upgrade an already
satisfied unpinned dependency, so a fresh venv may resolve differently (D4). ✅

### #5: `NameError: OPENSEARCH_HOST` (no `secure.py`)

```
(ENV) $ ./manage.py check
ModuleNotFoundError("No module named 'cmweb.secure'").
Traceback (most recent call last):
  ...
  File ".../django/core/management/__init__.py", line 382, in execute
    settings.INSTALLED_APPS
  ...
  File "/mnt/ssd/LT9004099841/Test/site/cmweb/__init__.py", line 9, in <module>
    from cmweb.settings import __version__, __author__, __email__, __url__
  File "/mnt/ssd/LT9004099841/Test/site/cmweb/settings.py", line 585, in <module>
    'hosts': OPENSEARCH_HOST,
NameError: name 'OPENSEARCH_HOST' is not defined
```

**Why:** `settings.py:562-565` does `try: from .secure import * / except Exception as e: sys.stderr.write(...)`,
so the missing file only prints the first line. Twenty lines later, `settings.py:583-589` builds
`OPENSEARCH_DSL` from `OPENSEARCH_HOST`, `OPENSEARCH_AUTH_USERNAME` and `OPENSEARCH_AUTH_PASSWORD`,
which only `secure.py` defines.

**Order confirmed (D6):** this came before E5. Settings load before any app, so `rpc4django` is
never reached until `settings.py` imports cleanly.

**Workaround applied on the test machine (C7, do not keep):** the three names were quoted in
`settings.py`, so they became literal strings:

```python
OPENSEARCH_DSL = {
    'default': {
         'hosts': "OPENSEARCH_HOST",
         'port': 443,
         'http_auth': ("OPENSEARCH_AUTH_USERNAME", "OPENSEARCH_AUTH_PASSWORD"),
    }
}
```

This gets past the error, but it changes a tracked file that is shared with every environment.
In production, `secure.py` supplies the real values, and quoted names would point OpenSearch at the
host literally called `OPENSEARCH_HOST`. Revert it and use `secure.py`, which is what the code expects.

**Proper fix (C8):** a minimal `secure.py` with only the three names. **Don't** use the doc's
`from .dev_template import *` (D9): `dev_template.py` switches `DATABASES['default']` to PostgreSQL
(`cmweb___username__`) and `CACHES` to `django.core.cache.backends.memcached.MemcachedCache`, a backend
Django removed in 4.1. Locally that would break the SQLite setup and fail the cache config.

```bash
git diff cmweb/settings.py                                                 # see the workaround edit
git checkout -- cmweb/settings.py                                          # revert it
cat > cmweb/secure.py <<'EOF'
"""Local-only secrets for a dev checkout. Never commit this file."""
OPENSEARCH_HOST = 'https://localhost:9200'
OPENSEARCH_AUTH_USERNAME = 'local'
OPENSEARCH_AUTH_PASSWORD = 'local'
EOF
git status --short cmweb/      # settings.py must not be listed; secure.py should be untracked (??) or ignored
```

`OPENSEARCH_DSL_AUTOSYNC = False` (`settings.py:590`), so nothing connects to OpenSearch on save.

### #6: `inspect.getargspec` (`rpc4django`)

```
(ENV) $ ./manage.py check
ModuleNotFoundError("No module named 'cmweb.secure'").
Traceback (most recent call last):
  ...
  File ".../django/__init__.py", line 24, in setup
    apps.populate(settings.INSTALLED_APPS)
  ...
  File "/mnt/ssd/LT9004099841/Test/site/apps/explorer/__init__.py", line 11, in <module>
    from rpc4django import rpcmethod
  File ".../rpc4django/__init__.py", line 1, in <module>
    from .rpcdispatcher import RPCDispatcher, rpcmethod   # noqa
  File ".../rpc4django/rpcdispatcher.py", line 455, in <module>
    dispatcher = RPCDispatcher(RESTRICT_INTROSPECTION,
  File ".../rpc4django/rpcdispatcher.py", line 242, in __init__
    self.register_method(self.system_multicall, 'system.multicall', ['array', 'array'])
  File ".../rpc4django/rpcdispatcher.py", line 423, in register_method
    meth = RPCMethod(method, name, signature, helpmsg)
  File ".../rpc4django/rpcdispatcher.py", line 109, in __init__
    args, varargs, keywords, defaults = inspect.getargspec(method)
AttributeError: module 'inspect' has no attribute 'getargspec'. Did you mean: 'getargs'?
```

**Why:** `inspect.getargspec` was deprecated in 3.0 and removed in 3.11. `rpc4django` builds a
module-level `RPCDispatcher` at import time, so merely importing it fails. `apps/explorer/__init__.py:11`
imports it, so every `manage.py` command and the web server fail.

**Where the shim goes (D8):** the doc says "the very top of `cmweb/__init__.py`, above all other
imports". That would break the file: line 2 is `from __future__ import absolute_import`, and a
`__future__` import must come before any other statement (otherwise `SyntaxError: from __future__
imports must occur at the beginning of the file`). The docstring must also stay first for pydocstyle.
Put it right after line 2. It only has to run before `django.setup()` imports the apps, and
`cmweb/__init__.py` is imported long before that (when settings load).

**Fix (C9, on the Ubuntu machine, in `site/`):**

```bash
sed -i '/^from __future__ import absolute_import$/a\
\
import inspect\
if not hasattr(inspect, "getargspec"):\
    # rpc4django 0.6.0 calls getargspec, removed in Python 3.11.\
    inspect.getargspec = lambda f: inspect.getfullargspec(f)[:4]' cmweb/__init__.py
head -14 cmweb/__init__.py
python -c "import ast,sys; ast.parse(open('cmweb/__init__.py').read())" && echo syntax-ok
./manage.py check
```

Expected `head` output:

```python
"""The CM Web Django project."""
from __future__ import absolute_import

import inspect
if not hasattr(inspect, "getargspec"):
    # rpc4django 0.6.0 calls getargspec, removed in Python 3.11.
    inspect.getargspec = lambda f: inspect.getfullargspec(f)[:4]

import os
from six.moves import reload_module
...
```

`getfullargspec` returns 7 fields; `rpc4django` unpacks 4 (`args, varargs, keywords, defaults`), and
the first four fields line up (`varkw` takes the place of `keywords`).

**Result of the fix:** `check` got through `django.setup()` (all apps imported, including
`explorer` → `rpc4django`) and reached the URL checks. ✅

### #7: `no such table: django_site`

```
(ENV) $ ./manage.py check
ModuleNotFoundError("No module named 'cmweb.secure'").
.../coreapi/utils.py:5: UserWarning: pkg_resources is deprecated as an API. ... Refrain from using this package or pin to Setuptools<81.
  import pkg_resources
.../django/db/backends/utils.py:98: RuntimeWarning: Accessing the database during app initialization is discouraged. To fix this warning, avoid executing queries in AppConfig.ready() or when your app modules are imported.
Traceback (most recent call last):
  File ".../django/db/backends/sqlite3/base.py", line 360, in execute
    return super().execute(query, params)
sqlite3.OperationalError: no such table: django_site

The above exception was the direct cause of the following exception:

Traceback (most recent call last):
  ...
  File ".../django/core/checks/urls.py", line 136, in check_custom_error_handlers
    handler = resolver.resolve_error_handler(status_code)
  ...
  File "/mnt/ssd/LT9004099841/Test/site/cmweb/urls.py", line 23, in <module>
    re_path(r'^comments/rss/$', CommentsFeed()),
  File "/mnt/ssd/LT9004099841/Test/site/apps/blog/feeds.py", line 117, in __init__
    CommentsFeed._site = Site.objects.get(id=site_id)
  ...
django.db.utils.OperationalError: no such table: django_site
```

**Why:** no `migrate` has been run yet, so the SQLite database is empty. `check` runs the URL system
checks, which import `cmweb/urls.py`. Building the URL list instantiates the feed classes, and
`CommentsFeed.__init__` queries `django_site` (`blog/feeds.py:117`; the other feeds do the same at
lines 35 and 72). A plain `migrate` runs the system checks before migrating, so it fails the same way.
That's why the first `migrate` has to skip the checks.

**Fix (on the Ubuntu machine, in `site/`, venv active):**

```bash
./manage.py migrate --skip-checks
./manage.py check
```

**Still open from #5:** this run printed `No module named 'cmweb.secure'` again but raised no
`NameError`. So `secure.py` is not being picked up and the `settings.py` workaround is still in place.
Check before migrating:

```bash
ls -l cmweb/secure.py
git status --short cmweb/
git diff cmweb/settings.py
```

**Warnings in this run (not errors):**
- **W1, `pkg_resources` deprecation from `coreapi/utils.py:5`.** `coreapi` (pulled in by
  `django-rest-swagger`) imports `pkg_resources`. The venv has `setuptools 81.0.0`, which warns;
  setuptools 82 removes `pkg_resources` entirely. This is exactly why the Makefile pins `setuptools<82`.
  The warning suggests `<81` to silence it. Leave the pin as it is; long-term, drop `django-rest-swagger`.
- **W2, "Accessing the database during app initialization is discouraged".** New in recent Django
  releases. Some app queries the database while being imported or in `AppConfig.ready()`, before
  the URL checks run (the feed queries come later). It's a warning only, but it means that code also
  fails on an empty database. Worth identifying later: `python -W error::RuntimeWarning manage.py check`
  turns it into a traceback that names the code.
- **E6 (`Markdown`) has not appeared yet.** DRF hadn't been imported when this run stopped (at
  `cmweb/urls.py:23`). Expect it once the URL config loads fully.

**Result of the fix:** `migrate --skip-checks` was run (output not captured), and `check` got past
the feed queries at `cmweb/urls.py:23`. ✅

### #8: `Markdown` `entry_points().get`

```
(ENV) $ ./manage.py check
ModuleNotFoundError("No module named 'cmweb.secure'").
.../coreapi/utils.py:5: UserWarning: pkg_resources is deprecated as an API. ...
.../django/db/backends/utils.py:98: RuntimeWarning: Accessing the database during app initialization is discouraged. ...
Traceback (most recent call last):
  ...
  File ".../django/core/checks/urls.py", line 136, in check_custom_error_handlers
  ...
  File "/mnt/ssd/LT9004099841/Test/site/cmweb/urls.py", line 30, in <module>
    path(r'api/', include('api.urls')),
  ...
  File "/mnt/ssd/LT9004099841/Test/site/apps/api/urls.py", line 3, in <module>
    from rest_framework import routers
  File ".../rest_framework/routers.py", line 22, in <module>
    from rest_framework import views
  File ".../rest_framework/views.py", line 15, in <module>
    from rest_framework.request import Request
  File ".../rest_framework/request.py", line 21, in <module>
    from rest_framework.compat import parse_header_parameters
  File ".../rest_framework/compat.py", line 72, in <module>
    import markdown
  File ".../markdown/__init__.py", line 29, in <module>
    from .core import Markdown, markdown, markdownFromFile  # noqa: E402
  File ".../markdown/core.py", line 26, in <module>
    from . import util
  File ".../markdown/util.py", line 87, in <module>
    INSTALLED_EXTENSIONS = metadata.entry_points().get('markdown.extensions', ())
AttributeError: 'EntryPoints' object has no attribute 'get'
```

**Why:** the same Python 3.12 change as #3. `importlib.metadata.entry_points()` now returns an
`EntryPoints` object without `.get()`; `Markdown 3.3.4` still calls it at import time. DRF's
`compat.py` does `try: import markdown / except ImportError: markdown = None`. An `AttributeError`
is not an `ImportError`, so it isn't caught and the whole DRF import fails.

**Why the message differs from the doc:** in the PDF session, DRF was first imported by Django's
`REST_FRAMEWORK` settings loader, which wraps any failure in
`ImportError: Could not import 'rest_framework.pagination.LimitOffsetPagination'`. Here, DRF was first
imported by `api/urls.py`, so the real error shows. Same cause, different entry point.

**Fix (on the Ubuntu machine, in `site/`, venv active):**

```bash
sed -i 's/^Markdown==3.3.4$/Markdown==3.6/' etc/requirements-24.txt
grep '^Markdown==' etc/requirements-24.txt     # expect Markdown==3.6
make install
./manage.py check
```

**Result of the fix:** ✅

```
(ENV) $ ./manage.py check
ModuleNotFoundError("No module named 'cmweb.secure'").
.../coreapi/utils.py:5: UserWarning: pkg_resources is deprecated as an API. ...
.../django/db/backends/utils.py:98: RuntimeWarning: Accessing the database during app initialization is discouraged. ...
System check identified no issues (0 silenced).
```

**Milestone:** all the install and import failures from the doc (E1–E8) are reproduced and fixed.
The full set of `requirements-24.txt` changes needed was exactly the doc's 12 packages (C3–C6, C10).
No extra package was needed to reach a passing `check`.

## Phase 1b: every pinned package on Python 3.12 (priority)

**Why:** a passing `check` only proves the packages that `check` happens to import. Many pins have
not been loaded yet, including the whole "may break next" list (`tornado 4.2`, `flower 0.9.0`,
`paramiko 1.15.2` / `pycrypto 2.6.1`, `ecdsa 0.11`, `cryptography 37.0.2` / `pyOpenSSL 22.0.0`,
`django-rest-swagger 2.1.1`, `futures`, `ipaddress`). This phase tests all 96 requirements before the
site setup continues.

**Tool:** `Tickets/check_imports_py312.py`. For each line of `requirements-24.txt`, it:
1. checks the distribution is installed at the pinned version (`MISSING` / `VERSION`),
2. finds its top-level modules (`top_level.txt`, else the installed file list),
3. imports each module in a fresh subprocess after `django.setup()`, with a 120 s timeout, and
   reports `OK`, `WARN` (new warning at import), `FAIL` (exception, last line shown), `HANG` or
   `SETUP`.

It filters out the three known noise lines (`cmweb.secure`, W1, W2). The exit code is non-zero if
anything is `MISSING`, `VERSION`, `FAIL`, `HANG` or `SETUP`.

**Commands (on the Ubuntu machine, in `site/`, venv active):**

```bash
# copy Tickets/check_imports_py312.py to /tmp/check_imports_py312.py first
../ENV/bin/python /tmp/check_imports_py312.py etc/requirements-24.txt 2>&1 | tee /tmp/import-check.txt
grep -vE '^OK ' /tmp/import-check.txt        # only the problems + summary
../ENV/bin/pip check                         # dependency consistency of the whole venv
```

**Run 1 (2026-12-06):** started from `Test/tmp` instead of `site/`, so every row was `SETUP`
(`No module named 'cmweb'`). Not a package problem. The script now refuses to start outside `site/`.

**Run 2 (2026-12-06), from `site/`:** `SUMMARY: FAIL=3, NOMOD=1, OK=94, WARN=3`.
`pip check`: `No broken requirements found.`

Every package on the doc's "may break next" list imports cleanly: `tornado 4.2`, `flower 0.9.0`,
`ecdsa 0.11`, `cryptography 37.0.2`, `pyOpenSSL 22.0.0`, `django-rest-swagger 2.1.1` and
`ipaddress`. Three packages that were **not** on that list fail instead.

| Status | Requirement | Module | Detail | Used by CMWEB code? | Action |
| --- | --- | --- | --- | --- | --- |
| FAIL | `Babel==2.4.0` | `babel` | `ImportError: cannot import name 'MutableMapping' from 'collections'` | No import in `cmweb-project` / `cmweb-app` | → `2.16.0` (C13) |
| FAIL | `paramiko==1.15.2` | `paramiko` | `SyntaxError: invalid decimal literal` (Python 2-era source) | No import | → `3.4.1` (C14); drops the `pycrypto` dependency |
| FAIL | `pygraphviz==1.3.1` | `pygraphviz` | `ImportError: cannot import name 'MutableMapping' from 'collections'` | No import (optional, for `django-extensions` `graph_models`) | → `1.13` (C15); builds from source against `libgraphviz-dev`, which is already in the apt list |
| NOMOD | `futures==3.1.1` | – | No importable module: Python 2 backport of `concurrent.futures`, yanked for Python 3 | No | Harmless. Candidate for removal (D19) |
| WARN | `python-debian==0.1.48` | `deb822`, `debian_bundle` | `DeprecationWarning` for the old module names | `explorer/management/c2d.py` imports `debian` first and only falls back to `debian_bundle` | None |
| WARN | `pytz==2021.3` | `pytz` | `DeprecationWarning: datetime.datetime.utcfromtimestamp() is deprecated` | Indirect | None (warning only) |

**Run 3 (2026-12-06), after C13–C15 + `make install`:** `SUMMARY: NOMOD=1, OK=97, WARN=3`.
`pip check`: `No broken requirements found.` ✅ **Every pinned package imports on Python 3.12.**

- pip installed `Babel-2.16.0`, `paramiko-3.4.1`, and `pygraphviz-1.13`, which was built from source
  without problems. It also pulled in two new unpinned dependencies of `paramiko`: `bcrypt-5.1.0` and
  `pynacl-1.6.0`. pip tried `pynacl` 1.6.2 and 1.6.1 first, then settled on 1.6.0.
- `Babel` is required by `flower 0.9.0`, and `flower` still imports fine with `Babel 2.16.0`.
- This venv still holds `pycrypto 2.6.1`, left over from `paramiko 1.15.2`. A fresh venv won't
  install it; nothing imports it.

`collections.MutableMapping` and friends were removed in Python 3.10, so these two `FAIL`s would also
happen on any Python ≥ 3.10. Nobody noticed because nothing imports them at startup.

## Phase 2: site setup (steps 9–13)

Facts checked in the code before this phase:
- The dev database is SQLite at `<PATH_ROOT>/cm_web_db` (`settings.py:195-196`), i.e.
  `/mnt/ssd/LT9004099841/Test/cm_web_db` on the test machine.
- `make install-testdata` depends on `make db` (a plain `migrate`), then runs
  `loaddata apps/explorer/fixtures/testdata.json` (`Makefile:238-243`).
- The fixture (5.8 MB) holds 18 labels, 1,272 commits, 1,087 projects, 492 users and more, but
  **no `sites.site` rows**, so the site object set in step 10 survives the fixture load.
- The fixture includes the superuser **`admin`**. The guide's dev login (`admin` / `s3cr17`) only
  exists after step 12; before that there is no user to log in with.

### #9: `make install-testdata` hangs at "Processed 10098 objects"

**Symptom:** `loaddata` printed its progress counter up to `Processed 10098 objects.` and then
nothing more, with no error.

**Where it stops (from the fixture's own order):**

```
 10074- 10098 dashboards.notification (25)
 10099- 10503 issues.issue (405)          ← object 10,099: {"model": "issues.issue", "pk": "APFGLOBAL-155", ...}
 10504- 10505 issues.issuetype (2)
 10506- 10506 issues.issuecollection (1)
 ...
 16654- 21929 packages.packagerevisiondelivery (5276)   ← total 21,929
```

**Cause:** `cmweb-app/issues/models.py:228-251`:

```python
@receiver(models.signals.post_save, sender=Issue)
def issue_post_save(sender, instance, **kwargs):
    """Post save handler for Issue."""
    if not instance.is_jira():
        return
    project = instance.id.split('-')[0]
    jira_type, _created = IssueType.objects.get_or_create(name='jira')
    ...
    try:
        collection = IssueCollection.objects.get(type=jira_type, name=project)
    except IssueCollection.DoesNotExist:
        result = get_jira_project(project)          # ← live HTTP call to JIRA
```

- Django sends `post_save` during `loaddata` too, with `raw=True`. This handler doesn't check
  `raw`, so loading a fixture makes live JIRA calls.
- `get_jira_project` (`issues/indexing.py:65-73`) calls `https://sony-elp-mc.atlassian.net`
  (`settings.py:136`) through the `jiraapi` client, using the proxy list and credentials from
  `base.Parameter`. Its `except Exception: pass` hides failures but doesn't limit how long a call waits.
- The fixture has 385 JIRA-style issues across 30 projects (JIML 250, NWTOOLS 26, FATOSPRJ 14, …).
  When the call fails, no collection is created, so **every** issue of that project calls JIRA again:
  up to 385 calls. If the network drops the packets instead of refusing them, each call waits for the
  TCP timeout (minutes), so the load effectively never finishes.
- The fixture's 1 `issuecollection` is `swproject-test-project`, not a JIRA one, and it comes after
  the issues anyway, so nothing in the fixture prevents the calls.

This is **not a 24.04 problem**: it happens on any machine that can't reach the JIRA cloud
instance. The handler has done this since it was written. (The PDF session likely had JIRA access,
or the requests failed fast.)

**Optional confirmation (another terminal, while it's still hung):**

```bash
ss -tnp | grep python        # expect a connection to port 443 in SYN-SENT or ESTAB state
```

**Fix (C11):** skip the handler during fixture loading. This is the standard Django pattern for signal
handlers, and correct in every environment: fixture data shouldn't trigger external calls.

```bash
# 1. Stop the hung load: press Ctrl+C. loaddata runs in one transaction, so it rolls back fully.

# 2. Add the raw guard (cmweb-app is checked out at site/apps)
grep -n '"""Post save handler for Issue."""' apps/issues/models.py     # expect line 230
sed -i '/"""Post save handler for Issue."""/a\
    if kwargs.get("raw"):\
        # Fixture loading (loaddata): no JIRA lookups.\
        return' apps/issues/models.py
sed -n 228,236p apps/issues/models.py

# 3. Re-run
make install-testdata
```

Expected after step 2:

```python
@receiver(models.signals.post_save, sender=Issue)
def issue_post_save(sender, instance, **kwargs):
    """Post save handler for Issue."""
    if kwargs.get("raw"):
        # Fixture loading (loaddata): no JIRA lookups.
        return
    if not instance.is_jira():
        return
```

**Confirmation: Ctrl+C traceback from attempt 1.** It matches the diagnosis exactly, and shows the
call goes through an HTTP proxy:

```
Processed 10098 object(s).^CTraceback (most recent call last):
  File ".../site/apps/issues/models.py", line 238, in issue_post_save
    collection = IssueCollection.objects.get(type=jira_type, name=project)
issues.models.IssueCollection.DoesNotExist: IssueCollection matching query does not exist.

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  ...
  File ".../django/core/management/commands/loaddata.py", line 210, in save_obj
    obj.save(using=self.using)
  File ".../django/core/serializers/base.py", line 265, in save
    models.Model.save_base(self.object, using=using, raw=True, **kwargs)     ← raw=True
  File ".../django/db/models/base.py", line 1023, in save_base
    post_save.send(
  ...
  File ".../site/apps/issues/models.py", line 240, in issue_post_save
    result = get_jira_project(project)
  File ".../site/apps/issues/indexing.py", line 70, in get_jira_project
    return client.get(GET_JIRA_PROJECT % name)
  File ".../jiraapi/__init__.py", line 120, in get
    response = requests.get(self.make_url(endpoint),
  ...
  File ".../urllib3/connectionpool.py", line 713, in urlopen
    self._prepare_proxy(conn)                                                ← via a proxy
  File ".../urllib3/connectionpool.py", line 1015, in _prepare_proxy
    conn.connect()
  ...
  File ".../urllib3/util/connection.py", line 85, in create_connection
    sock.connect(sa)                                                         ← blocked here
KeyboardInterrupt
make: *** [Makefile:241: install-testdata] Interrupt
```

- `raw=True` in `save_base` proves this is the fixture-loading path the guard will skip.
- `_prepare_proxy` → `sock.connect` means `requests` is opening a TCP connection to a **proxy**, and
  that connection never completes (packets dropped, no refusal). The proxy comes from
  `get_proxy_list()` (`base.Parameter` rows, 17 of which the fixture had just loaded) or the
  `HTTPS_PROXY` environment variable. No timeout is passed, so it waits on the OS TCP timeout.

**Side effect of the fix:** the 385 issues load without `IssueCollectionMembership` rows linking them
to JIRA projects. The issue pages work; only the "JIRA project" grouping is empty for test data.
That's acceptable locally. The real data gets its collections from the `sync_issues` job, which saves
normally (`raw=False`), so production is unaffected.

### N2: "models have changes that are not yet reflected in a migration"

Seen on the plain `migrate` (step 9) and again inside `make install-testdata` (which runs `make db`):

```
Running migrations:
  No migrations to apply.
  Your models in app(s): 'backend', 'base', 'blog', 'cmjenkins', 'dashboards', 'django_comments',
  'generic_pages', 'harvest', 'historian', 'issues', 'packages', 'product_packages', 'rebase',
  'request', 'sitetree', 'tagging', 'type_approval', 'vendorsync' have changes that are not yet
  reflected in a migration, and so won't be applied.
  Run 'manage.py makemigrations' to make new migrations, and then re-run 'manage.py migrate' to apply them.
```

**Not blocking:** all existing migrations applied and the tables exist. But the models and the
migration history disagree, which matters for anyone who later runs `makemigrations`: it would
generate a large, unrelated migration in 18 apps.

**Likely cause (to confirm):** third-party apps are on the list too (`django_comments`, `sitetree`,
`tagging`), so it's probably a project-wide setting rather than CMWEB model edits. Candidates:
- `DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'` (`settings.py:577`) while older migrations
  created `AutoField` ids: Django then wants to `AlterField` every `id` to `BigAutoField`.
- Django 5.x changes in how migrations record things (for example `index_together` → `indexes`).

This is very likely **not 24.04-specific**: `requirements-22.txt` pins the same `Django==5.2.8`, so
22.04 should show the same warning. Worth checking on a 22.04 checkout.

**Diagnostic (read-only, creates no files):**

```bash
./manage.py makemigrations --dry-run 2>/dev/null | grep -E '^Migrations for|^  [a-z_]+/|    [-~+]' | head -80
./manage.py makemigrations --dry-run 2>/dev/null | grep -c 'Alter field id on'
```

Expected if the `DEFAULT_AUTO_FIELD` theory is right: mostly `~ Alter field id on <model>` lines.
**Don't** run `makemigrations` without `--dry-run` in this checkout.

## Change register

| # | File | Change | Commit or local only | Reason (error #) |
| --- | --- | --- | --- | --- |
| C1 | `etc/apt-get-24.list` | New file, `cp apt-get-22.list`, no edits | **Commit** | The Makefile needs it on 24.04; 22's package names all installed on noble |
| C2 | `etc/requirements-24.txt` | New file, `cp requirements-22.txt` | **Commit** | The Makefile needs it on 24.04; pins edited below |
| C3 | `etc/requirements-24.txt` | `lxml==4.8.0` → `5.2.2`, `pyodbc==4.0.32` → `5.1.0` | **Commit** | #1 ✅ verified |
| C4 | `etc/requirements-24.txt` | `six==1.15.0` → `1.17.0` | **Commit** | #2 ✅ verified |
| C5 | `etc/requirements-24.txt` | `celery[sqs]` 5.2.7 → 5.3.6, `kombu` 5.2.4 → 5.3.7, `billiard` 3.6.4.0 → 4.2.0, `vine` 5.0.0 → 5.1.0, `amqp` 5.0.9 → 5.2.0, `boto3` 1.26.93 → 1.34.162, `django-celery-results` 2.3.0 → 2.5.1 | **Commit** | #3 (cause confirmed) |
| C6 | `etc/requirements-24.txt` | `urllib3==1.26.15` → `1.26.20` | **Commit** | #4 ✅ verified |
| C7 | `cmweb/settings.py:585-587` | Quoted `OPENSEARCH_HOST` / `OPENSEARCH_AUTH_*` as string literals | **Local only, never commit.** Kept on this machine by decision instead of C8 | #5 workaround |
| C8 | `cmweb/secure.py` | ~~New, untracked: the three `OPENSEARCH_*` names only~~ | Not applied (decision: not needed locally) | #5 |
| C9 | `cmweb/__init__.py` | `inspect.getargspec` shim after the `__future__` import | **Commit** | #6 ✅ verified |
| C10 | `etc/requirements-24.txt` | `Markdown==3.3.4` → `3.6` | **Commit** | #8 ✅ verified |
| C11 | `cmweb-app/issues/models.py` (`issue_post_save`) | Return early when `kwargs.get("raw")` (fixture loading) | **Commit** (separate change, in `cmweb-app`; not 24.04-specific) | #9 |
| C13 | `etc/requirements-24.txt` | `Babel==2.4.0` → `2.16.0` | **Commit** | #10 ✅ verified |
| C14 | `etc/requirements-24.txt` | `paramiko==1.15.2` → `3.4.1` | **Commit** | #10 ✅ verified (adds `bcrypt`, `pynacl`) |
| C15 | `etc/requirements-24.txt` | `pygraphviz==1.3.1` → `1.13` | **Commit** | #10 ✅ verified (source build OK) |
| C12 | `cmweb/urls.py:44` | `RedirectToUrl.as_view()` → `auth_views.LoginView.as_view()` | **Local only, never commit** | Step 11 |
| — | SQLite `../cm_web_db`, table `django_site` | Site 1 → `localhost:8000` / `localhost` | Local data only | Step 10 |

## Doc corrections

> **Applied to the migration doc 2026-12-06 (package parts):** D3, D7, D18, D19. The doc now lists 15
> package changes, has failure row #10 and the full `requirements-24.txt` with the new pins, and
> replaces "may break next" with a verified table plus a "Verifying the package list" section. The
> other corrections (setup steps, `secure.py`, the JIRA hang, N2) are not applied yet.

Things in `Ubuntu24-Python312-Migration.md` that turned out wrong, missing or unnecessary:

| # | Doc section | Correction |
| --- | --- | --- |
| D1 | §2, §7 (`apt-get-24.list`) | Confirmed: an unchanged copy of `apt-get-22.list` installs cleanly on 24.04. The open point "check its package names" can be closed as "no changes needed". |
| D2 | Summary table, row 2 | The exact message is `ModuleNotFoundError: No module named 'six.moves'` (raised from `cmweb/__init__.py:5`), not a generic `ImportError`. Quote it exactly so people can search for it. |
| D3 | Summary table, row 1 | `make install` succeeds once only `lxml` and `pyodbc` are fixed. The `six`, Celery, `Markdown` and `urllib3` problems appear later, at `manage.py` time, not during `make install`. Say so, to set expectations. |
| D4 | §1, "Packages that may break next" | Add `opensearch-py`: unpinned, and pip picks 2.3.2 when `urllib3==1.26.15`. Pin it so all environments match. |
| D5 | Summary table, row 3 | Add the one-line diagnostic `python -c "import celery.app.base"`, which shows the real `kombu` error that the "cannot import name 'Celery'" message hides. |
| D7 | §1, `urllib3` row ("botocore 1.34 rejects 2.x") | Likely inaccurate on 3.12: `botocore` caps `urllib3<1.27` only for Python < 3.10, and allows 2.x on 3.10+. Staying on 1.26.20 is still the safe choice (old `requests`, `pysolr` and others), but reword the reason. To check: `pip show botocore` then look at `Requires-Dist: urllib3` in `ENV/lib/python3.12/site-packages/botocore-*.dist-info/METADATA`. |
| D6 | Summary table, order | ✅ Confirmed: on a clean checkout E7 (`secure.py`) comes **before** E5 (`getargspec`), because settings load before any app. Swap rows 5 and 7. |
| D8 | §3, shim placement | "At the very top of `cmweb/__init__.py`, above all other imports" is wrong: it must go **after** `from __future__ import absolute_import` (line 2), or Python raises `SyntaxError`. Also keep the docstring first. |
| D9 | §4, `secure.py` | `from .dev_template import *` is harmful for local work: `dev_template.py` sets `DATABASES['default']` to PostgreSQL and `CACHES` to `MemcachedCache`, which was removed in Django 4.1. Replace with a `secure.py` holding only the three `OPENSEARCH_*` names. |
| D11 | Summary table row 8, §5 step 1 | E8 isn't specific to `migrate`: **any** `manage.py` command that runs system checks (`check`, `migrate`, `runserver`) fails on an empty database. §5 step 1 tells you to run `./manage.py check` right after `make install`, which will hit E8. Move `check` after `migrate --skip-checks`. |
| D12 | §1, "Packages that may break next" | Add the two warnings seen: `coreapi`'s `pkg_resources` warning (why `setuptools<82` matters) and Django's "Accessing the database during app initialization" warning. |
| D13 | Summary table, row 6 | E6 can show up two ways, depending on what imports DRF first: as `AttributeError: 'EntryPoints' object has no attribute 'get'` in `markdown/util.py:87` (seen here, via `api/urls.py`), or wrapped as `Could not import 'rest_framework.pagination.LimitOffsetPagination'` (seen in the PDF, via the `REST_FRAMEWORK` settings). List both. |
| D14 | §5 step 6 | Say where the admin login comes from: the `admin` superuser is in `testdata.json`. Without step 5 (`make install-testdata`), there is no user; create one with `./manage.py createsuperuser`. |
| D15 | §5 step 5 (`make install-testdata`) | **New:** without network access to JIRA, `install-testdata` hangs at "Processed 10098 objects" because `issue_post_save` calls JIRA during `loaddata`. Its advice "if it fails, delete the dev database" doesn't help, since it hangs rather than fails. Point to the C11 fix. |
| D16 | §5 step 3 | ✅ Confirmed: `migrate` creates site 1 as `example.com`, and `update_or_create(id=1, ...)` is the right call. The original guide's `Site.objects.create(...)` would make a second site (id 2) that the feeds ignore. |
| D17 | §7 open points | **New:** add N2: 18 apps have model changes with no migration on Django 5.2.8. Not 24.04-specific, but it should be understood before anyone runs `makemigrations`. |
| D18 | §1, "Packages that may break next" | **New (Phase 1b):** the list guessed wrong. `tornado`, `flower`, `ecdsa`, `cryptography`/`pyOpenSSL` and `django-rest-swagger` all import fine. The real breakages are `Babel 2.4.0`, `paramiko 1.15.2` and `pygraphviz 1.3.1`; add them to the required changes (C13–C15). Also add the import-check script and `pip check` as a verification step. |
| D19 | §1 | `futures==3.1.1` installs nothing on Python 3 and is yanked for it. Mention it as safe to remove (optional; it does no harm). |
| D10 | §4 | Offer both local options for E7: (a) a minimal `secure.py`, or (b) a local edit to `settings.py:585-587` (quoting or commenting the names), which is what this run and the PDF session used. Mark (b) clearly as **never commit**: `settings.py` is tracked and shared with Jenkins and the web servers. |
