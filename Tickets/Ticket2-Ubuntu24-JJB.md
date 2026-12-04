# Update CMWEB Jenkins job (JJB) templates for the Ubuntu 22 → 24 migration

**Ticket:** Update CMWEB Jenkins job jjb templates with label names changes etc., as part of the Ubuntu 22 to Ubuntu 24 migration
**Reference:** `Tickets/Python 3.12 make install failure - Claude.pdf`
**Date:** 2026-12-04

> **Status:** analysis and proposal only. No code or YAML has been changed.

## Summary

The JJB templates themselves need only **two edits**: the Jenkins node labels that pin the jobs to Ubuntu 22 agents. Everything else in `jobs_on_cloud/` is distro-neutral.

The jobs will still fail on Ubuntu 24 agents unless three things outside the YAML are in place first, because every job rebuilds CMWEB with `make install` on the agent:

1. `cmweb-project/etc/requirements-24.txt` must exist. The Makefile picks the requirements file by Ubuntu version.
2. The Python 3.12 fixes from the reference PDF must be committed to the repo, not applied by hand in a venv. This includes the `rpc4django` / `inspect.getargspec` fix, without which every `manage.py` command crashes on import.
3. Ubuntu 24 agents with the new labels must be online, with the system packages and `somc-virtualenv3` preinstalled.

**Assumption:** "label names" in the ticket means the Jenkins **node labels** (`CMWEB_SLAVE_22`, `CMWEB_RECEPTION_22`), not CMWEB build labels. Confirm this with the ticket owner.

## 1. Required JJB changes (`cmweb-scripts/jobs_on_cloud/`)

A search for `node:`, `_22`, `22.04`, `jammy`, `SLAVE` and `RECEPTION` across `jobs_on_cloud/` found exactly two node labels:

| File | Line | Current | Proposed | Affects |
| --- | --- | --- | --- | --- |
| `jobs_on_cloud/defaults.yaml` | 8 | `node: 'CMWEB_SLAVE_22'` | `node: 'CMWEB_SLAVE_24'` | Every job that doesn't set its own `node`, which is all of them except the one below |
| `jobs_on_cloud/post_build_trigger_cmweb_index.yaml` | 29 | `node: 'CMWEB_RECEPTION_22'` | `node: 'CMWEB_RECEPTION_24'` | `post_build_trigger_cmweb_index` only |

The `_24` names are a guess that follows the existing pattern. **Use whatever labels the new Ubuntu 24 agents are actually given in Jenkins.** A job whose label matches no online agent waits in the queue forever and never fails.

```diff
 # jobs_on_cloud/defaults.yaml
-    node: 'CMWEB_SLAVE_22'
+    node: 'CMWEB_SLAVE_24'
```

```diff
 # jobs_on_cloud/post_build_trigger_cmweb_index.yaml
-    node: 'CMWEB_RECEPTION_22'
+    node: 'CMWEB_RECEPTION_24'
```

## 2. Checked in `jobs_on_cloud/`: no change needed

| Item | Where | Why it can stay |
| --- | --- | --- |
| `make install VIRTUALENV_DIR=../.virtualenv NO_APT_INSTALL=1` | `macros.yaml:195`, `:248`; `create_cmweb_testdata.yaml:52`; `bin/run_commands.sh:92` | Not tied to a version. The Makefile picks the requirements file from the agent's Ubuntu version (see section 3) |
| `ln -s /mnt/nfs/repo-mirror_20/ …` | `macros.yaml:115` | `_20` is part of the EFS directory name, not the agent OS. The git mirror is shared data. Change it only if a new mirror directory is created |
| `somc-virtualenv3 --system-site-packages .virtualenv` | `macros.yaml:221` (JJB deploy), `verify_ansible_playbook.yaml:40` | No YAML change, but the tool must be installed on the Ubuntu 24 agents (section 4) |
| `repo init … -b cloudj2` / `repo sync` | `macros.yaml` `cmweb-prepare-site` | Not tied to a version. The earlier logs show an old `repo` launcher warning, which is harmless |
| `bin/run_commands.sh` | used by `index_jenkins_job.yaml` and `run_commands.yaml` | Same `make install` call; it runs on whatever node the job is pinned to |

## 3. Blocking dependency: `requirements-24.txt` (`cmweb-project`)

`cmweb-project/Makefile` works out the Ubuntu major version and uses it to choose the requirements file:

```make
OS_VERSION := $(shell lsb_release --release | cut -f2 | cut -d. -f1)     # line 29
$(call pip3-install,-r $(LOCAL_PATH)/etc/requirements-$(OS_VERSION).txt) # line 164
```

On an Ubuntu 24 agent this resolves to `etc/requirements-24.txt`. In this checkout, `cmweb-project/etc/` has only `requirements-20.txt`, `requirements-22.txt`, `apt-get-20.list` and `apt-get-22.list`. **Without `requirements-24.txt` in the branch that Jenkins `repo sync`s (`cloudj2`), `make install` fails on every job.**

The reference PDF works out `requirements-24.txt` for Python 3.12 (Ubuntu 24.04's Python), starting from `requirements-22.txt`:

| Package | 22.04 pin | 24.04 pin | Reason |
| --- | --- | --- | --- |
| lxml | 4.8.0 | 5.2.2 | Does not compile on Python 3.12 |
| pyodbc | 4.0.32 | 5.1.0 | Does not compile on Python 3.12 |
| six | 1.15.0 | 1.17.0 | `six.moves` import fails on 3.12 |
| Markdown | 3.3.4 | 3.6 | `entry_points().get` removed in 3.12; breaks DRF import |
| celery[sqs] | 5.2.7 | 5.3.6 | First Celery release with 3.12 support |
| kombu | 5.2.4 | 5.3.7 | `entry_points().get` error on 3.12 |
| billiard | 3.6.4.0 | 4.2.0 | Required by Celery 5.3 |
| vine | 5.0.0 | 5.1.0 | Required by Celery 5.3 |
| amqp | 5.0.9 | 5.2.0 | Matches kombu 5.3 |
| boto3 | 1.26.93 | 1.34.162 | Needed by kombu[sqs] 5.3 |
| django-celery-results | 2.3.0 | 2.5.1 | Django 5.2 support |
| urllib3 | 1.26.15 | 1.26.20 | celery[sqs] 5.3.6 needs ≥ 1.26.16; botocore 1.34 needs < 1.27 |

These pins were confirmed by running locally, not yet on a Jenkins agent. The PDF lists packages that may break next and were left unchanged: `paramiko==1.15.2`/`pycrypto`, `tornado==4.2`/`flower==0.9.0`, `ecdsa==0.11`, `cryptography==37.0.2`/`pyOpenSSL==22.0.0`, `djangorestframework==3.14.0`, `rpc4django==0.6.0`, `django-rest-swagger==2.1.1`.

`etc/apt-get-24.list` is only read when `NO_APT_INSTALL` is unset, as on the web servers (`Makefile`, lines 140-150). Jenkins always passes `NO_APT_INSTALL=1`, so the jobs don't need it. The web-server migration will.

## 4. Other blockers outside the YAML

### 4a. `rpc4django` crashes on Python 3.12: affects every job

`rpc4django==0.6.0` calls `inspect.getargspec`, which was removed in Python 3.11. `cmweb-app/explorer/__init__.py:11` imports `rpc4django`, so **every `manage.py` command fails at startup**, including `index_labels`, `sync_commits` and the others.

The PDF offers two fixes. **Jenkins can only use the repo fix**: each job builds a fresh virtualenv (`WS-CLEANUP` wipes the workspace), so a patch to the installed package would be lost on every run.

```python
# top of cmweb-project/cmweb/__init__.py, before any other import
import inspect
if not hasattr(inspect, "getargspec"):
    inspect.getargspec = lambda f: inspect.getfullargspec(f)[:4]
```

This is a `cmweb-project` change and goes through review separately from the JJB change.

### 4b. `setuptools<82` must stay pinned

The Jenkins logs show `make install` installing `setuptools_scm<=10.2.3` and `setuptools<82`. The local `cmweb-project/Makefile` (lines 159-164) installs `setuptools_scm` and `pbr` unpinned and has no `setuptools` line. So the branch Jenkins syncs is newer than this checkout. Keep the `setuptools<82` pin on Ubuntu 24: `coreapi` (pulled in by `django-rest-swagger`) still imports `pkg_resources`, and setuptools 82 drops it.

### 4c. The `deploy_jenkins_jobs` toolchain on Python 3.12

`deploy_jenkins_jobs` and `verify_jenkins_jobs` build their own virtualenv from `cmweb-scripts/etc/requirements_deploy_jenkins_jobs.txt`:

```
pbr==5.11.1
python-jenkins==1.3.0
PyYAML==6.0.2
jenkins-job-builder>=3.10.0
stevedore==1.17.1
...
```

`stevedore==1.17.1` dates from 2016 and loads plugins through `pkg_resources`. It may fail on Python 3.12 unless the system `setuptools` provides `pkg_resources` (the venv uses `--system-site-packages`). **Run `verify_jenkins_jobs` on an Ubuntu 24 agent before moving `deploy_jenkins_jobs`.** If it fails, relax the pin, for example `stevedore>=5`.

### 4d. Ubuntu 24 agents

- `cmweb-scripts/agent/` holds Packer variables only for Ubuntu 18 (`agent18.pkrvars.hcl`) and 20 (`agent20.pkrvars.hcl`). There is no 22 file either, so the current agent image seems to be built elsewhere. Confirm who builds the Ubuntu 24 agent image and that it carries the new labels.
- The Makefile comment (lines 132-136) says Jenkins can't run `sudo apt-get`, so the agent image must already contain the packages that `apt-get-22.list` provides today, plus `somc-virtualenv3`, `repo`, `amazon-efs-utils` (for `mount -t efs`) and `lsb_release`.

### 4e. Related, outside this ticket: the web-server Ansible role

`ansible/roles/certificate/templates/swerepo.list` hardcodes the `jammy` (22.04) apt suites. This affects the web-server AMI, not Jenkins jobs, but it belongs to the same migration (`noble` for 24.04).

## 5. Rollout order

1. Merge `requirements-24.txt` and the `rpc4django` fix to `cloudj2` (`cmweb-project`). They don't affect Ubuntu 22 agents, which keep using `requirements-22.txt`.
2. Bring the Ubuntu 24 agents online with the new labels **while the Ubuntu 22 agents stay up**.
3. Test one job on Ubuntu 24 before switching everything. For example, temporarily restrict `run_commands` to the new label in the Jenkins UI and run a harmless command such as `check`, then a real one such as `index_labels --days 1`.
4. Run `verify_jenkins_jobs` on an Ubuntu 24 agent to test the JJB toolchain (4c).
5. Merge the two label changes in `cmweb-scripts`. `deploy_jenkins_jobs` triggers on the merge and still runs on the **old** label, because its current configuration is the old one. It then rewrites every job, itself included, to the new labels. **Keep the Ubuntu 22 agents until this run finishes.**
6. Watch one full day of scheduled indexing (`index_labels` runs hourly 08–20), then retire the Ubuntu 22 agents.

**Rollback:** revert the two label lines and redeploy. `requirements-22.txt` and the Ubuntu 22 agents are unaffected by the rest.

## 6. Verification checklist

- [ ] Each job's console shows `Building remotely on … CMWEB_SLAVE_24` (or the real new label).
- [ ] `make install` logs `requirements-24.txt` and finishes.
- [ ] `./manage.py check` runs in a job with no `getargspec`, `entry_points` or `six.moves` errors.
- [ ] One indexing job (`index_labels`) and `update_search_index` complete and write data.
- [ ] `post_build_trigger_cmweb_index` runs on the new reception label.
- [ ] `deploy_jenkins_jobs` and `verify_jenkins_jobs` succeed on Ubuntu 24.
- [ ] No job is left queued with "There are no nodes with the label …".

## 7. Open questions

1. What are the exact Jenkins labels of the new Ubuntu 24 agents?
2. Does "label names changes etc." cover anything beyond node labels, such as job names or the `repo-mirror_20` path?
3. Who builds the Ubuntu 24 agent image, and does it include `somc-virtualenv3` and the packages from `apt-get-22.list`?
4. Is `requirements-24.txt` already in `cloudj2`? It's missing from this checkout, and this checkout's Makefile is older than the one Jenkins runs.
