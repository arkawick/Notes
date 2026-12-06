### Ubuntu 24.04 / Python 3.12: Python package migration verified

**Result:** ✅ CMWEB's Python dependencies now install and import cleanly on Ubuntu 24.04 (Python 3.12). This needs a new requirements file, `etc/requirements-24.txt`, with **15 version changes** from the 22.04 file, plus **one small code shim**. Every pinned package imports, and `pip check` reports no conflicts.

---

#### 1. Background

- **Different Python versions.** Ubuntu 22.04 ships Python 3.10; Ubuntu 24.04 ships Python 3.12. Many of CMWEB's pinned packages were released before 3.12.
- **What 3.11 and 3.12 removed.** They dropped several long-deprecated APIs that those old packages still use: parts of the C API, `inspect.getargspec`, `entry_points().get()`, and the old `find_module`/`load_module` import hooks. `collections.MutableMapping` had already gone in 3.10.
- **The result.** `make install` and Django startup both fail on 24.04 with the current `requirements-22.txt` pins.
- **Picking the file.** The Makefile picks the requirements file by Ubuntu major version (`etc/requirements-$(OS_VERSION).txt`). Adding `requirements-24.txt` and `apt-get-24.list` is enough; no Makefile change is needed.

#### 2. Test environment and approach

| Item | Value |
| --- | --- |
| OS | Ubuntu 24.04 LTS (noble), clean machine |
| Python | 3.12.3 (system), fresh virtualenv at `../ENV` |
| Django | 5.2.8 (same pin as 22.04) |
| Install | plain `make install`, including apt packages |
| Branch | `cloudj2` |
| apt list | `apt-get-24.list` = unchanged copy of `apt-get-22.list`; all packages installed fine |

- **Start point:** I began with unchanged copies of the 22.04 files.
- **One error at a time:** I fixed each error, re-ran, and recorded every error and fix.
- **Why a separate import check:** `manage.py check` only loads the packages Django happens to import at startup. So after the site started, I also imported every pinned package on its own (step 4) to find failures that startup does not reveal.

#### 3. Failures found and how each was fixed

| # | Where it failed | Error seen | Root cause | Fix |
| --- | --- | --- | --- | --- |
| 1 | `make install` | `Failed building wheel for lxml` / `pyodbc` (`'PyLongObject' has no member named 'ob_digit'`, `'PyUnicode_FromUnicode' was not declared`) | Old C extensions compiled against CPython internals that changed in 3.11/3.12; no cp312 wheels exist | `lxml` 5.2.2, `pyodbc` 5.1.0 (prebuilt cp312 wheels) |
| 2 | `manage.py check` | `ModuleNotFoundError: No module named 'six.moves'` | `six` 1.15.0 uses import hooks that 3.12 no longer calls | `six` 1.17.0 |
| 3 | `manage.py check` | `ImportError: cannot import name 'Celery' from 'celery'` (misleading) | Real error underneath: `kombu` 5.2.4 calls `entry_points().get()`, removed in 3.12 | Upgrade the Celery stack together (see table below) |
| 4 | `make install` | pip `ResolutionImpossible`: `celery[sqs] 5.3.6` vs `urllib3==1.26.15` | `celery[sqs]` 5.3.6 requires `urllib3>=1.26.16` | `urllib3` 1.26.20 |
| 5 | `manage.py check` | `AttributeError: module 'inspect' has no attribute 'getargspec'` | `rpc4django` 0.6.0 (unmaintained) calls a function removed in 3.11 | Code shim in `cmweb/__init__.py` (section 5) |
| 6 | `manage.py check` | `AttributeError: 'EntryPoints' object has no attribute 'get'` in `markdown/util.py` | `Markdown` 3.3.4 has the same `entry_points().get()` bug; DRF imports it, so every API import fails | `Markdown` 3.6 |
| 7 | Import check only | `ImportError: cannot import name 'MutableMapping' from 'collections'` | `Babel` 2.4.0 and `pygraphviz` 1.3.1 predate Python 3.10 | `Babel` 2.16.0, `pygraphviz` 1.13 |
| 8 | Import check only | `SyntaxError: invalid decimal literal` | `paramiko` 1.15.2 still contains Python 2 syntax | `paramiko` 3.4.1 |

- **Rows 1 and 4** stop `make install`.
- **Rows 2, 3, 5 and 6** appear at the first `manage.py` command.
- **Rows 7 and 8** don't show up at startup at all, because CMWEB code doesn't import those packages directly. Without the full import check they would have failed later, at run time.

#### 4. Package changes: `requirements-22.txt` → `requirements-24.txt`

| Package | 22.04 pin | 24.04 pin | Reason |
| --- | --- | --- | --- |
| lxml | 4.8.0 | **5.2.2** | Does not compile on 3.12 |
| pyodbc | 4.0.32 | **5.1.0** | Does not compile on 3.12 |
| six | 1.15.0 | **1.17.0** | `six.moves` import fails on 3.12 |
| Markdown | 3.3.4 | **3.6** | `entry_points().get()` removed; breaks DRF |
| celery[sqs] | 5.2.7 | **5.3.6** | First Celery release supporting 3.12 |
| kombu | 5.2.4 | **5.3.7** | `entry_points().get()` removed |
| billiard | 3.6.4.0 | **4.2.0** | Required by Celery 5.3 |
| vine | 5.0.0 | **5.1.0** | Required by Celery 5.3 |
| amqp | 5.0.9 | **5.2.0** | Matches kombu 5.3 |
| boto3 | 1.26.93 | **1.34.162** | Needed by kombu[sqs] 5.3 |
| django-celery-results | 2.3.0 | **2.5.1** | Matches Celery 5.3 / Django 5.2 |
| urllib3 | 1.26.15 | **1.26.20** | celery[sqs] 5.3.6 needs >= 1.26.16; kept on 1.26.x to change as little as possible |
| Babel | 2.4.0 | **2.16.0** | `collections.MutableMapping` removed in 3.10 (required by flower) |
| paramiko | 1.15.2 | **3.4.1** | Python 2 syntax; also drops the abandoned `pycrypto` dependency |
| pygraphviz | 1.3.1 | **1.13** | `collections.MutableMapping` removed; builds from source against `libgraphviz-dev` (already in the apt list) |

- **Celery packages move together.** celery, kombu, billiard, vine, amqp, boto3 and django-celery-results must be upgraded as a group: Celery 5.3 requires the newer versions of the others.
- **Everything else is unchanged.** All other pins, including Django 5.2.8 and djangorestframework 3.14.0, stay the same as on 22.04.

#### 5. Code change needed alongside

`rpc4django` 0.6.0 is unmaintained and calls `inspect.getargspec` while Django is starting up. A four-line compatibility shim in `cmweb/__init__.py`, placed right after the `from __future__` import, restores that function using `inspect.getfullargspec`:

```python
import inspect
if not hasattr(inspect, "getargspec"):
    # rpc4django 0.6.0 calls getargspec, removed in Python 3.11.
    inspect.getargspec = lambda f: inspect.getfullargspec(f)[:4]
```

The shim does nothing on Python 3.10, so it is safe to commit for 22.04 as well.

#### 6. Verification results

| Check | Command | Result |
| --- | --- | --- |
| Install | `make install` | ✅ Success, with all wheels installed (pygraphviz built from source) |
| Django startup | `./manage.py check` | ✅ *System check identified no issues (0 silenced).* |
| Every pinned package | import check script, each package imported in its own process after `django.setup()` | ✅ **97 OK, 0 failed**, 3 warnings, 1 no-module |
| Dependency consistency | `pip check` | ✅ *No broken requirements found.* |

What's left in the import check is harmless:
- `futures==3.1.1`: a Python 2 backport that installs nothing on Python 3. It's yanked for Python 3 and can be removed.
- `python-debian`: deprecation warnings for the old `deb822` / `debian_bundle` module names. CMWEB imports the new `debian` name first.
- `pytz` 2021.3: a deprecation warning about `datetime.utcfromtimestamp()`.

These old pins were expected to break but **import fine**, so they were left alone: tornado 4.2, flower 0.9.0, ecdsa 0.11, cryptography 37.0.2, pyOpenSSL 22.0.0, django-rest-swagger 2.1.1, requests 2.32.0 and ipaddress 1.0.18.

#### 7. Impact on Jenkins and the web servers

| Change | Local dev | Jenkins jobs | Web servers (AMI) |
| --- | --- | --- | --- |
| `requirements-24.txt` | Needed | Needed: every job runs `make install` | Needed |
| `apt-get-24.list` | Needed for plain `make install` | Not used (`NO_APT_INSTALL=1`); the 24.04 agent image must already have the packages, including `libgraphviz-dev` | Needed |
| `rpc4django` shim | Needed | Needed (must be committed, not patched in a venv) | Needed |

22.04 hosts are not affected: they keep using `requirements-22.txt`.

#### 8. Risks and open items

- **Run-time behaviour is not yet tested.** This verifies install and import only. Code paths such as SSH through paramiko 3.x (a major version jump from 1.15), Celery tasks and the RPC endpoint still need `make test` and a functional check.
- **Two new dependencies are unpinned.** `bcrypt` (5.1.0) and `pynacl` (1.6.0) come in through `paramiko` 3.4.1. Pin them if builds must be reproducible.
- **Optional cleanup:** remove `futures` and `ipaddress`, and move `requests` off the yanked 2.32.0 to 2.32.4 or later.
- **Not 24.04-specific (separate follow-ups):**
  - `make install-testdata` hangs without network access to JIRA, because the Issue save handler calls JIRA while fixtures load.
  - With Django 5.2.8, 18 apps report model changes that have no migration. This needs investigating before anyone runs `makemigrations`.

#### 9. Next steps

- [ ] Commit `etc/requirements-24.txt`, `etc/apt-get-24.list` and the `rpc4django` shim to `cloudj2`.
- [ ] Run `make test` on 24.04.
- [ ] Finish the local site check: load the test data, browse with `runserver`, run `make static` and `make kwalitee`.
- [ ] Build or confirm a 24.04 Jenkins agent with the required apt packages, then run one indexing job on it.

Detailed step-by-step log: `Tickets/Ubuntu24-Verification-Log.md`. Setup guide: `Tickets/Ubuntu24-Python312-Migration.md`.
