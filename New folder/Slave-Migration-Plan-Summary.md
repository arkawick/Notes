# CMWEB Jenkins agent migration: summary

**Deadline:** 31 Jan 2027. On that date the Jenkins team removes the `CMWEB_SLAVE_*` labels.
**Full plan:** `Slave-Migration-Plan.md`

## What's happening

- **Our main label is going away.** The Jenkins team will stop providing `CMWEB_SLAVE_*`. CMWEB must run its own EC2 instance and connect it to `ci-tools` Jenkins as a TEAM agent.
- **The reception label stays for now.** `CMWEB_RECEPTION_*` remains with the Jenkins team (only the `post_build_trigger_cmweb_index` job uses it).
- **Almost every CMWEB job is affected.** They all run on `CMWEB_SLAVE_22`, set in one place: `cmweb-scripts/jobs_on_cloud/defaults.yaml:8`.

## Steps

1. **Finish the Ubuntu 24 migration.** Commit `requirements-24.txt`, `apt-get-24.list` and the `rpc4django` fix.
2. **Build the agent image** (`cmweb-ansible`, using `agent24.pkrvars.hcl`).
   - Add any missing packages to `noble.yml`. These may be missing: `python3-dev`, `python3-pip`, `python3-ldap`, `somc-virtualenv3`, `somc-c2d-repository`.
   - Add Java 21.
3. **Launch a test instance** and check that `make install` and `manage.py check` work on it.
4. **Register it as a TEAM agent:**
   1. Install Java 21.
   2. Run `jenkinsify.sh`.
   3. Raise a DEVENVT ticket (component `jenkins`).
   4. Set HOST, NODE and SECRET.
   5. Run `somc-agentctl start`.
5. **Set these variables on the new node**, copied from `CMWEB_SLAVE_22`: `AWS_ENV`, `REPO_MIRROR`, `REPO_MANIFEST`, `REPO_BRANCH`.
6. **Update `cmweb-scripts`:**
   - Fix the EFS mount step so it doesn't fail when EFS is already mounted.
   - Change the label in `defaults.yaml` to the new one, e.g. `CMWEB_TEAM_24`.
7. **Test:** move one job first, then all jobs. Watch a full day of scheduled runs.
8. **Tell the Jenkins team** they can remove `CMWEB_SLAVE_*`, by 24 Jan 2027.

## Changes needed

| Repo | File | Change |
| --- | --- | --- |
| `cmweb-ansible` | `roles/packages/vars/noble.yml` | Add missing packages and Java 21 |
| `cmweb-ansible` | `agent24.pkrvars.hcl` | Add `kms_key_id = "alias/amibuild"`; consider a bigger disk than 20 GB |
| `cmweb-scripts` | `jobs_on_cloud/defaults.yaml:8` | New node label |
| `cmweb-scripts` | `jobs_on_cloud/macros.yaml` (`cmweb-mount-efs`) | Skip the mount if `/mnt/nfs` is already mounted |
| `cmweb-scripts` | `agent/` | Remove the out-of-date copy |

## Timeline

| When | What |
| --- | --- |
| Dec 2026 | Ubuntu 24 migration done |
| Early Jan 2027 | Image built, agent requested |
| Mid Jan 2027 | Jobs switched and tested |
| 24 Jan 2027 | Jenkins team informed |
| 31 Jan 2027 | Old labels removed |

**Fallback:** if Ubuntu 24 is late, build an Ubuntu 22 agent the same way (`agent22.pkrvars.hcl`).

## Open questions

- How many agents and executors does `CMWEB_SLAVE_22` have today? The new agent should match.
- What are the `AWS_ENV` and `REPO_*` values on the current nodes?
- Will the Jenkins team keep publishing the `jenkins-slave-noble_base` AMI?
- Where is the Packer template, and how do we start a build?
- Final label name.
