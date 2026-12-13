# CMWEB Jenkins agent migration: replacing the `CMWEB_SLAVE_*` labels with CMWEB's own TEAM agent

**Source:** `Tickets/Slave_Migration.txt` (the Jenkins team's notice, the reply thread and the reference docs)
**Deadline:** **31 Jan 2027**. On that date the Jenkins team removes the `CMWEB_SLAVE_*` labels.
**Date written:** 2026-12-13

> **Status:** plan only. No agent has been built and no job YAML has been changed yet.
> The Ubuntu 22 → 24 migration is a prerequisite and is in progress (see `Ubuntu24-Python312-Migration.md`).

---

## 1. Background

The Jenkins team currently provides dedicated, preconfigured agents for several teams. To reduce their support work, they are stopping this. Each team must do one of the following:

- stop the builds it doesn't need and delete those jobs, or
- run its own EC2 instance, connect it to `ci-tools` Jenkins as a **TEAM agent**, and move its builds there.

What was agreed in the ticket thread:

| Label | Who maintains it after 31 Jan 2027 | Why |
| --- | --- | --- |
| `CMWEB_SLAVE_*` | **CMWEB team**, on its own TEAM agent | It uses a special AMI with CMWEB-specific packages, which is costly for the Jenkins team to maintain |
| `CMWEB_RECEPTION_*` | Jenkins team (for now) | It uses the same AMI as `TOOL_T` / `TOOL_M`, with only the instance type and disk size changed, so it's cheap to maintain. The Jenkins team would still **prefer** CMWEB to take it over eventually. |

> **Correction to the reply sent:** it gives the due date as "31/01/2026". It should be **31/01/2027**.

## 2. Current state

### 2.1 Where the labels are used

| Label | Defined in | Jobs that use it |
| --- | --- | --- |
| `CMWEB_SLAVE_22` | `cmweb-scripts/jobs_on_cloud/defaults.yaml:8` (`node:` in the `global` defaults) | Every job in `jobs_on_cloud/` that doesn't set its own `node`: all of them except the one below |
| `CMWEB_RECEPTION_22` | `cmweb-scripts/jobs_on_cloud/post_build_trigger_cmweb_index.yaml:29` | `post_build_trigger_cmweb_index` only (out of scope for this ticket) |

No other job sets its own node label. `verify_cmweb_changes.yaml` only sets `max-per-node: 1`.

### 2.2 What a CMWEB job needs from its agent

A CMWEB Jenkins job doesn't call a running service. It rebuilds the whole app on the agent every time (`jobs_on_cloud/macros.yaml`):

| Need | Where in `macros.yaml` | Requirement on the agent |
| --- | --- | --- |
| Fresh `repo sync` of the code | setup builders | `repo` tool, git, network access to Gerrit |
| Mount the EFS git mirror | `cmweb-mount-efs`, lines 102-113 (`sudo mount -t efs fs-...:/ /mnt/nfs`) | `amazon-efs-utils`, `nfs-common`, **passwordless `sudo`** for the job user, network path to EFS |
| Create a virtualenv | line 221 (`somc-virtualenv3 --system-site-packages .virtualenv`) | `somc-virtualenv3` installed |
| `make install ... NO_APT_INSTALL=1` | lines 195, 248 | **Every apt package must already be on the image**, because the jobs skip `apt-get` |
| `pip install` from JFrog PyPI | via `make install` | Proxy `proxy-sen.noc.sony.co.jp:10080`, credentials for JFrog |
| `manage.py <cmd>` against production | job shell steps | Network access to RDS, OpenSearch, Gerrit, JIRA, C2D |

### 2.3 How the agent image is built

The image recipe lives in the **`cmweb-ansible`** repo: Packer plus Ansible, with the package list in `roles/packages/vars/<release>.yml`.

| File | Ubuntu | Base AMI |
| --- | --- | --- |
| `agent22.pkrvars.hcl` | 22.04 (jammy) | `jenkins-slave-jammy_base-*` (owner `976496703063`) |
| `agent24.pkrvars.hcl` | **24.04 (noble)**, already present | `jenkins-slave-noble_base-*` (owner `976496703063`) |

- **SSM parameter:** the Ubuntu 24 build publishes the AMI id to `/ubuntu/noble/cmweb/agent`.
- **Image settings:** encrypted boot, a 20 GB root volume, tag `system=cmweb`.
- **Python for Ansible:** `resources/python/3.12/` pins `ansible-core 2.17.14` for noble.

> `cmweb-scripts/agent/` in this workspace is an **old copy**: it only has `agent18`/`agent20` and `bionic`/`focal`. Use `cmweb-ansible` as the source of truth.

## 3. Gap analysis: agent image vs. what `make install` needs

I compared `noble.yml` (the agent image package list) with `cmweb-project/etc/apt-get-22.list` (the app's own apt list, copied unchanged to `apt-get-24.list`). Five packages are **missing from `noble.yml`**:

| Package | Needed for | Risk if missing |
| --- | --- | --- |
| `python3-dev` | Building C extensions from source, e.g. `pygraphviz` 1.13 (built from source on 24.04), `python-ldap` | `make install` fails with missing `Python.h` |
| `python3-pip` | pip bootstrap | `make install` may fail |
| `python3-ldap` | System LDAP bindings (the venv uses `--system-site-packages`) | Low; `python-ldap` is also pinned in requirements |
| `somc-virtualenv3` | Line 221 of `macros.yaml` | **Every job fails** at venv creation |
| `somc-c2d-repository` | Sony C2D apt repository setup | Depends on what else uses it |

They may already come with the base AMI (`jenkins-slave-noble_base-*`), which is probably how the current `_22` image works. **This must be checked on a real instance before go-live** (Phase 1 step 3 in section 6). Whatever is missing goes into `noble.yml`.

Packages that `noble.yml` already has and the app needs:
- **For `make install`:** `libgraphviz-dev` (required by `pygraphviz` 1.13), `unixodbc-dev`, `libxml2-dev`, `libxslt1-dev`, `libldap2-dev`, `libsasl2-dev`, `libssl-dev`, `libcurl4-openssl-dev` and `libpq-dev`.
- **For the EFS mount:** `amazon-efs-utils` and `nfs-common`.

## 4. `cmweb-ansible` repo changes

This is based on the files quoted in `Slave_Migration.txt`. The repo itself hasn't been checked out here.

### 4.1 Likely needed

| File | Change | Why |
| --- | --- | --- |
| `roles/packages/vars/noble.yml` | Add whatever the base AMI doesn't already have: `python3-dev`, `python3-pip`, `python3-ldap`, `somc-virtualenv3`, `somc-c2d-repository` | Jobs run `make install NO_APT_INSTALL=1`, so nothing gets installed at job time. Without `somc-virtualenv3`, every job fails at the virtualenv step. Without `python3-dev`, `pygraphviz` 1.13 can't build. |
| `roles/packages/vars/noble.yml` + one task in `roles/packages/tasks/main.yml` | Add `openjdk-21-jre`, and point `/usr/lib/jvm/default-java` at `java-21-openjdk-amd64` | The TEAM-agent guide requires Java 21. Putting it in the image saves a manual step and survives a rebuild. |

**How to decide on the first row:** launch one instance from `jenkins-slave-noble_base-*`, run the `dpkg -l` check in Phase 1 step 3, and add only what's missing.

Example of the Java task:

```yaml
- name: Use Java 21 as default-java
  file:
    src: java-21-openjdk-amd64
    dest: /usr/lib/jvm/default-java
    state: link
    force: yes
  when: ansible_distribution_release == 'noble'
```

### 4.2 Worth checking

| File | Point | Suggested action |
| --- | --- | --- |
| `agent24.pkrvars.hcl` | **`kms_key_id` is missing.** `agent22` sets `alias/amibuild`; `agent24` only sets `encrypt_boot = true`, so it falls back to the account's default EBS key. An AMI encrypted with the default key can't be shared with another account, and the build pipeline may expect `amibuild`. | Add `kms_key_id = "alias/amibuild"`, unless the omission was deliberate |
| `agent24.pkrvars.hcl` | **`root_volume_size = 20` may be too small** for a persistent agent. Every job does a `repo sync`, builds a virtualenv and writes logs. `workspace-cleanup` helps, but pip caches and `/tmp` still grow. | Check disk usage on a `CMWEB_SLAVE_22` node and size up, for example to 50 GB |
| `agent24.pkrvars.hcl` | `root_device_name` is commented out here, but set to `/dev/sda1` in `agent22`. The default matches Ubuntu AMIs. | Confirm on the first build |
| `resources/python/3.12/requirements.lock` | `cffi==1.15.1` is older than Python 3.12 support, which arrived in cffi 1.16. This file is for the machine that **runs** Packer/Ansible, not the agent, so it only matters if that machine uses 3.12. `PyYAML` was already bumped to 6.0.3 here, which suggests someone has run it on 3.12 before. | If the build fails installing cffi, bump it to `cffi>=1.16` |
| Base AMI `jenkins-slave-noble_base-*` (owner `976496703063`) | This is the Jenkins team's AMI. Their notice drops the **labels**, not necessarily the base image. | Confirm they keep publishing it (open point O7). If they stop, point `ami_name` and `ami_owners` at stock Ubuntu (Canonical `099720109477`, already in the comments) and move the Jenkins and proxy setup into our playbook. |

### 4.3 No change needed

- **`agent.yml`:** the proxy settings and the `packages` role work as they are.
- **`roles/packages/tasks/main.yml` (package install):** it picks `noble.yml` from `ansible_distribution_release` automatically.
- **The `agent22`, `jammy` and older files:** keep them. Ubuntu 22.04 is the fallback.

### 4.4 Must not go in the repo

These are secrets and belong to one instance, so they stay as manual steps after launch (Phase 2):
- `jenkinsify.sh` and its JFrog `<username>:<TOKEN>`
- the agent's `HOST` / `NODE` / `SECRET` in `/etc/jenkins-agent/instance.d/default`

### 4.5 About the `.pkrvars.hcl` files

`*.pkrvars.hcl` files only hold **values** for Packer variables: OS name, base AMI filter, SSM parameter, volume size. The build template (`*.pkr.hcl`) isn't in `cmweb-ansible`. `playbook = "project/agent.yml"` and `alias/amibuild` suggest the repo is mounted as `project/` inside a shared AMI-build pipeline owned by another team. A build looks like this:

```bash
packer build -var-file=agent24.pkrvars.hcl <template>
```

How that pipeline is triggered is open point O8.

## 5. `cmweb-scripts` repo changes

### 5.1 Needs changing

| # | Where | Change | Why |
| --- | --- | --- | --- |
| S1 | `jobs_on_cloud/defaults.yaml:8` | `node: 'CMWEB_SLAVE_22'` → the new label, e.g. `'CMWEB_TEAM_24'` | Every job except `post_build_trigger_cmweb_index` takes its node from here. **Required.** |
| S2 | `jobs_on_cloud/macros.yaml:102-115` (`cmweb-mount-efs`) | Make the mount idempotent (see below) | See "Why S2 matters" below. **Strongly recommended.** |

**Why S2 matters.** Every job runs `sudo mount -t efs ...` on `/mnt/nfs`, and nothing ever unmounts it. That builder is referenced 41 times across `jobs_on_cloud/`, including in `index_jenkins_job`.

- **On a persistent agent with 3 executors,** the second job finds `/mnt/nfs` already mounted. The builder runs under `bash -ex`, so the job can fail, or it stacks a second mount.
- **This may never have shown up before,** if the old agents were short-lived or ran one job at a time.

Proposed version of the builder:

```yaml
- builder:
    name: cmweb-mount-efs
    builders:
      - shell: |
          #!/bin/bash -ex
          echo "++++++++++ mount efs ++++++++++"
          sudo mkdir -p /mnt/nfs
          if mountpoint -q /mnt/nfs; then
            echo "/mnt/nfs is already mounted, reusing it"
          elif [ "prod" = "${AWS_ENV}" ]; then
            sudo mount -t efs fs-a18f0c81:/ /mnt/nfs
          elif [ "stage" = "${AWS_ENV}" ]; then
            sudo mount -t efs fs-a265d682:/ /mnt/nfs
          else
            echo "AWS_ENV is neither prod nor stage, so dont mount any EFS"
          fi
          ln -s /mnt/nfs/repo-mirror_20/ ${WORKSPACE}/repository
```

**Alternative:** mount EFS once at boot through `/etc/fstab` on the agent, with the `_netdev` option, and keep the builder as it is apart from the `mountpoint` check. This is more robust because the mount survives reboots and isn't raced by concurrent jobs. The `mountpoint` check is still worth adding as a safety net.

> Two jobs can still run the old builder at the same moment on a fresh boot, both see "not mounted", and both mount. The fstab approach avoids that; with S2 alone, the rare failure clears on the next run.

### 5.2 Not a repo change, but the new agent must provide it

`docs/operations/07-anatomy-of-a-backend-run.md:158-159` says these variables come **from the agent itself**, and nothing in `cmweb-scripts` sets them:

| Variable | Read by | If missing on the new agent |
| --- | --- | --- |
| `AWS_ENV` (`prod` / `stage`) | `cmweb-mount-efs` | No EFS is mounted, `repository/` points to nothing, and every indexing job fails |
| `REPO_MIRROR` | `bin/run_commands.sh:45,58`, `bin/mirror_repo.sh`, `bin/repo_sync_projects.sh` | `index_jenkins_job` links `repository` to an empty path and fails |
| `REPO_MANIFEST`, `REPO_BRANCH` | `bin/repo_sync_projects.sh` | The repo-sync scripts skip or fail |

**Action:**
- Read the current values from a `CMWEB_SLAVE_22` node: *Manage Jenkins → Nodes → node → Configure → Environment variables*, or `env` in a test job pinned to that node.
- Set the same values on the new node, either through the DEVENVT ticket or as `Environment=` lines in the agent's systemd override (`/etc/systemd/system/jenkins-agent@.service.d/override.conf`).

`AWS_ENV` and `$JENKINS_URL` are independent: one picks the EFS, the other picks the database. Nothing checks that they agree, so set `AWS_ENV` to match the account the agent runs in.

### 5.3 Worth checking

| Where | Point |
| --- | --- |
| `cloudformation/iam/profile-cmweb-jenkins.yaml` | An instance profile `profile-cmweb-jenkins` already exists (SSM core, S3, CloudFormation). It's probably what the current agents use. Attach it to the new instance, or confirm what the `CMWEB_SLAVE_22` instances have. |
| Security groups | `cloudformation/vpc/sg-cmweb-rds.yaml` allows `10.0.0.0/8` on 5432, so RDS is reachable. The **EFS** security group (NFS, port 2049) isn't in this repo; check that it allows the new instance's subnet or security group. OpenSearch and memcached access need the same check (`sg-cmweb-elasticache.yaml`). |
| `agent/` folder | An old copy of `cmweb-ansible` covering only Ubuntu 18/20 (`agent18`/`agent20`, `bionic`/`focal`). Delete it, or replace it with a README pointing to `cmweb-ansible`, so nobody builds from it by mistake. |

### 5.4 No change needed

- **`post_build_trigger_cmweb_index.yaml`:** it stays on `CMWEB_RECEPTION_22`, which the Jenkins team still maintains.
- **`verify_cmweb_changes.yaml`:** it only sets `max-per-node: 1` and inherits the label from `defaults.yaml`.
- **The `make install ... NO_APT_INSTALL=1` lines** (`macros.yaml:195,248`, `bin/run_commands.sh:92`): they're distro-neutral. The Makefile picks `requirements-24.txt` by itself.
- **`secure.py` / `settings_management.py` generation** (`macros.yaml:160-180`): it uses Jenkins credentials and `$JENKINS_URL`, not the agent.

### 5.5 Out of scope (web servers, not the agent)

- **`ansible/roles/certificate/templates/swerepo.list`** hardcodes `jammy`. This belongs to the **web server** Ubuntu 24 migration and will need `noble` there.

## 6. Plan

### Phase 0: prerequisites (in progress)

- [ ] Finish the Ubuntu 24 / Python 3.12 migration of the app.
- [ ] Commit `etc/requirements-24.txt`, `etc/apt-get-24.list` and the `rpc4django` shim to `cloudj2`. Without these, `make install` on a 24.04 agent fails.
- [ ] Run `make test` on 24.04.

### Phase 1: build the Ubuntu 24 agent image

1. Make the `cmweb-ansible` changes from section 4: the missing packages and Java 21 in `noble.yml`, plus `kms_key_id` and the volume size in `agent24.pkrvars.hcl`.
2. Build the AMI through the AMI-build pipeline, using `agent24.pkrvars.hcl`. The new AMI id is published to the SSM parameter `/ubuntu/noble/cmweb/agent`.
3. Launch a **test instance** from the AMI and check it:
   ```bash
   lsb_release -rs                                  # 24.04
   dpkg -l python3-dev python3-pip python3-ldap somc-virtualenv3 \
           somc-c2d-repository amazon-efs-utils libgraphviz-dev | grep -v '^ii' || true
   which somc-virtualenv3 repo git
   python3 --version                                # 3.12.x
   ```
4. On that instance, as the build user, do a dry run of what a job does:
   ```bash
   repo init -u git://review-plus.ptc.sony.co.jp/cmweb-manifest -b cloudj2 && repo sync
   cd site
   somc-virtualenv3 --system-site-packages ../.virtualenv
   make install VIRTUALENV_DIR=../.virtualenv NO_APT_INSTALL=1
   ../.virtualenv/bin/python manage.py check
   ```

### Phase 2: create and register the TEAM agent

Follow the Jenkins team's reference doc, *"Setup your EC2 instance as persistent Jenkins Agent"*.

| Step | Action |
| --- | --- |
| 0 | Install Java 21: `sudo -E apt-get install openjdk-21-jre`, point `/usr/lib/jvm/default-java` at `java-21-openjdk-amd64`, and check with `/usr/lib/jvm/default-java/bin/java --version` |
| 1 | Run `jenkinsify.sh` from `ptcrepo.jfrog.io/artifactory/globaltools/misc/` with `sudo`. **Re-running it resets the `hudsonslave` ssh keys**, so re-apply any CMWEB keys afterwards. |
| 2 | Raise a **DEVENVT** ticket, component `jenkins`, summary *"Add Jenkins agent to ci-tools.ptc.sony.co.jp (CMWEB)"*, with the details in the table below |
| 3 | When the email arrives, copy `/etc/jenkins-agent/instance.d/sample` to `default` and set `HOST`, `NODE` and `SECRET`, removing the leading `#` |
| 4 | Run `sudo somc-agentctl start`, then check `https://<HOST>/computer/<NODE>/` and `sudo somc-agentctl status` |
| 5 | Set `AWS_ENV`, `REPO_MIRROR`, `REPO_MANIFEST` and `REPO_BRANCH` on the node with the same values as `CMWEB_SLAVE_22` (section 5.2). Optionally add the EFS mount to `/etc/fstab` (section 5.1). |

Details for the DEVENVT ticket (step 2):

| Field | Proposed value |
| --- | --- |
| EC2 instance id | `i-...` (from Phase 1) |
| Node name | e.g. `cmweb-agent-noble-01` |
| Team | CMWEB |
| Owner / contacts | *(CMWEB owner and backup)* |
| Label | **`CMWEB_TEAM_24`** (proposed; must differ from `CMWEB_SLAVE_*` so the old and new agents can run side by side) |
| Executors | 3 (see open point O2) |
| Remote root | default `/home/hudsonslave/root` |

**From then on, CMWEB owns the agent.** The Jenkins team only registers the machine. Build failures, OS patching, disk space and package updates are CMWEB's responsibility.

### Phase 3: switch the jobs

1. Merge the `cmweb-mount-efs` fix (S2, section 5.1) first. It's harmless on the old agents too.
2. In `cmweb-scripts/jobs_on_cloud/defaults.yaml:8`, change:
   ```yaml
   node: 'CMWEB_SLAVE_22'   →   node: 'CMWEB_TEAM_24'
   ```
   Leave `post_build_trigger_cmweb_index.yaml` (`CMWEB_RECEPTION_22`) as it is. That label stays with the Jenkins team.
3. **Before switching everything**, move one low-risk job first. Give it its own `node: 'CMWEB_TEAM_24'` line, deploy with `deploy_jenkins_jobs`, and run it.
4. Switch the defaults, deploy, and watch one full day of scheduled jobs. For example, `index_labels` runs hourly from 08:00 to 20:00.

### Phase 4: verify

- [ ] **Every job runs at least once on the new agent:** the scheduled indexing jobs, `migrate_db`, `update_search_index`, `verify_cmweb_changes` and the deploy jobs.
- [ ] **EFS mounts** on prod and stage (`AWS_ENV`).
- [ ] **Run times are similar** to the old agent. If not, look at the instance type and executor count.
- [ ] **No jobs stuck in the queue:** a label with no online agent waits forever and never fails.
- [ ] **Indexed data in CMWEB looks right.** These jobs write to the production RDS.

### Phase 5: decommission

- [ ] Tell the Jenkins team that `CMWEB_SLAVE_*` can be removed, well before 31 Jan 2027.
- [ ] Update the ticket and the docs (`docs/infrastructure.md`, `CLAUDE.md`, and `Ticket2-Ubuntu24-JJB.md`, which assumed the label would be `CMWEB_SLAVE_24`).
- [ ] Remove the stale `cmweb-scripts/agent/` folder, or replace it with a pointer to `cmweb-ansible` (section 5.3).
- [ ] Keep watching `CMWEB_RECEPTION_*`. If the Jenkins team asks CMWEB to take it over, `post_build_trigger_cmweb_index` can move to the same agent or a second one.

## 7. Timeline (proposed)

| Target date | Milestone |
| --- | --- |
| Dec 2026 | Phase 0: Ubuntu 24 migration complete and committed |
| early Jan 2027 | Phase 1: AMI built and test instance checked |
| early Jan 2027 | Phase 2: DEVENVT ticket raised (allow time for the Jenkins team to process it) |
| mid Jan 2027 | Phase 3 and Phase 4: jobs switched and verified |
| **by 24 Jan 2027** | Phase 5: Jenkins team told; one week of buffer before the deadline |
| 31 Jan 2027 | Jenkins team removes `CMWEB_SLAVE_*` |

> **Fallback if Ubuntu 24 slips:** `agent22.pkrvars.hcl` (jammy) still exists. A 22.04 TEAM agent can be built the same way and the jobs moved to it, so the deadline doesn't depend on the OS migration.

## 8. Open points

| # | Question | Who to ask |
| --- | --- | --- |
| O1 | Do `python3-dev`, `somc-virtualenv3`, `somc-c2d-repository`, `python3-pip` and `python3-ldap` come with the `jenkins-slave-noble_base` AMI? | Check on the test instance |
| O2 | How many agents and executors does `CMWEB_SLAVE_22` have today, and which instance type? Size the new agent to match, or jobs will queue. | Jenkins node page or the Jenkins team |
| O3 | Final label name (`CMWEB_TEAM_24` is proposed) | CMWEB team |
| O4 | Does the instance need an IAM role, security groups or VPC routes for EFS, RDS and OpenSearch? Copy them from the current `CMWEB_SLAVE_22` instance. | Jenkins team / AWS console |
| O5 | Who patches the OS and rebuilds the AMI from now on, and how often? | CMWEB team |
| O6 | Should the agent instance be defined in CloudFormation (`cmweb-scripts/cloudformation/`) instead of launched by hand? | CMWEB team |
| O7 | Will the Jenkins team keep publishing the `jenkins-slave-noble_base-*` base AMI after 31 Jan 2027? | Jenkins team |
| O8 | Where is the Packer template (`*.pkr.hcl`), and how is an `agent24` build triggered (Jenkins job, CodeBuild, …)? Who can run it? | Jenkins / DevEnv team |
| O9 | Current values of `AWS_ENV`, `REPO_MIRROR`, `REPO_MANIFEST` and `REPO_BRANCH` on the `CMWEB_SLAVE_22` nodes, and is EFS mounted there at boot (fstab) or only by the jobs? | Jenkins node config / Jenkins team |

## 9. Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Label points at no online agent | Jobs queue silently, and the indexing data goes stale | Watch the queue after the switch; keep the old label until the new agent is verified |
| Agent-side variables (`AWS_ENV`, `REPO_MIRROR`, …) not set on the new node | No EFS mount; every indexing job fails | Copy them from `CMWEB_SLAVE_22` (O9) and check in the first test job |
| EFS already mounted when a second job starts on the persistent agent | Jobs fail at `cmweb-mount-efs` | S2 `mountpoint` check, or mount once via fstab |
| Missing apt package on the image | `make install` fails on every job | Do the Phase 1 dry run before switching |
| Agent sized too small | Indexing jobs overlap and slow down | Settle O2 first |
| Ubuntu 24 migration not finished in time | Can't use the noble image | Fallback: a jammy TEAM agent |
| Single agent is a single point of failure | All CMWEB jobs stop if it goes down | Consider 2 agents, or document how to rebuild quickly from the AMI |
