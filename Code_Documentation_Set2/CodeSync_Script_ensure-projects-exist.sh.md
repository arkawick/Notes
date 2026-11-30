## CodeSync Script Documentation
#### Script: [ensure-projects-exist.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ensure-projects-exist.sh)
#### Purpose:
`Create on review.ptc.sony.co.jp every git of the synced repo workspace that does not exist yet, before the push`

The names are changed with `change_project_names` first, so the gits are created under the same names that are pushed.

---
**Location**<br>

`Gerrit Repository` -> [code-sync](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master)<br>
`Gerrit` -> [ensure-projects-exist.sh](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master/ensure-projects-exist.sh)<br>

---
**Called By:**<br>

- `Jenkins Job`: not called directly
  - all `sync_manifest_*` and `sync_manifest_and_gits_*` jobs, through `ohd.sh`, eg; [sync_manifest_oss_tag](https://codesync.ptc.sony.co.jp/job/sync_manifest_oss_tag/)
  - all `import_qcom_{distro}_{tree-type-name}_{target-project}` jobs, through `qcom-import.sh` and `qcom-hy11.sh`

- `Parent Scripts(s)` :
  - [ohd.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ohd.sh#77)
  - [qcom-import.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-import.sh#915-949): once per tree, with a different ignore list
  - [qcom-import-sdph2021.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-import-sdph2021.sh#149-168), [qcom-hy11-sdph2021.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-hy11-sdph2021.sh#26-30)

**Calls Internal Scripts:**<br>

- [common.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/common.sh): `change_project_names`, which runs [change_project_names.py](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py)

**External Tools/Python packages dependencies**<br>

- repo
- git
- ssh to Gerrit port 29418 (`gerrit ls-projects`, `gerrit create-project`)
- python3

---
**Usage**<br>
##### Jenkins<br>
`Job Name`: N/A. Example call from `ohd.sh`:

```bash
$CODE_SYNC_DIR/ensure-projects-exist.sh admin/meta/android-standard
```
Example call from `qcom-import.sh`, leaving out the prebuilt gits:
```bash
$CODE_SYNC_DIR/ensure-projects-exist.sh admin/meta/android-standard kernel_prebuilt_dir
```

**Manual Execution**<br>
> eg; there is no dry run. Every missing git in the list is really created.
```bash
export CODE_SYNC_DIR=$(pwd)/code-sync
export JOB_NAME="manual_test"
export GERRIT_USER="<your_gerrit_user>"
```
> eg; JOB_NAME is needed by `change_project_names`. For a Qualcomm tree also set AU_TAG and TREE_TYPE.
```bash
cd <synced_repo_workspace>
bash $CODE_SYNC_DIR/ensure-projects-exist.sh admin/meta/android-standard
```
Without a repo workspace, put the names in `project.list` (one per line) in the current folder and run the same command.

---
**Parameters**<br>
| Parameter | Required (Y/N) | Description |
| :---: | :---: | :---: |
| $1 parent | N | Parent project for new gits. Default `admin/meta/android-standard`. |
| $2 ignore_project | N | Projects to leave out, comma separated. Passed to `repo forall -i`, so each entry is a regex. |
| GERRIT_USER | N | Gerrit user for ssh. Default: `git config review.review.ptc.sony.co.jp.username`. |

---
**Input**<br>

- `Input file(s)`: `project.list`, only used when the current folder has no `.repo`
- `Environment Variables`:

| Variable | Description |
| :---: | :---: |
| CODE_SYNC_DIR | Folder of the code-sync scripts. Set by `config.sh` or `qcom-prepare.sh`. |
| GERRIT_USER | See Parameters. If the user is `codesync`, the script connects as `xscm02`. |
| JOB_NAME, AU_TAG, TREE_TYPE | Used by `change_project_names` |

---
**Output**<br>

- `Log files`: Jenkins console only. Each new git is printed as `Creating <project>`.
- `Reports`: N/A
- `Generated artifacts`:
  - `project-existing.list`: all projects on the review server
  - `project.list.org`: project names before the rename
  - `project.list`: project names after the rename
- On the review server: new gits under the parent project

---
**Key Functions / Logic**
| Function | Purpose |
| :---: | :---: |
| [Read arguments](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ensure-projects-exist.sh#16-22) | Set the parent project and the ignore list |
| [Gerrit user](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ensure-projects-exist.sh#24-35) | Pick the ssh user and set the `gerrit` alias |
| [List projects](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ensure-projects-exist.sh#37-45) | Get the projects on the server and in the repo workspace |
| [Rename](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ensure-projects-exist.sh#46-47) | Run `change_project_names` on the list |
| [Create](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ensure-projects-exist.sh#48-53) | Create each project that is not on the server |

---
**Notes**<br>
- Safe to rerun. Existing gits are left alone.
- Push fails with "project not found"? Make sure this script ran and `project.list` has the same names as the push.
- ssh to port 29418 failing stops the script. Usually it's the Gerrit user or its key on the node.
- Watch the `Creating` lines in the console. A wrong ignore list can create gits for prebuilt folders.
