## CodeSync Script Documentation
#### Script: [list-gits-mirrors.py](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py)
#### Purpose:
`List every git of a repo workspace with its size and the mirror it uses, as CSV and HTML`

Handy for seeing which gits really use the local mirror (via `objects/info/alternates`). Anything over 64 MiB is highlighted in the HTML.

---
**Location**<br>

`Gerrit Repository` -> [code-sync](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master)<br>
`Gerrit` -> [list-gits-mirrors.py](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master/list-gits-mirrors.py)<br>

---
**Called By:**<br>

- `Jenkins Job`: not called directly
  - all `import_qcom_{distro}_{tree-type-name}_{target-project}` jobs, stage `syncsnap-list`
  - all `import_qcom_simple_{distro}_{tree-type-name}_{target-project}` jobs, stage `make-repo-list`
  - both defined in [template-qcom.yaml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/jenkins-jobs/template-qcom.yaml)

- `Parent Scripts(s)` :
  - [qcom-import.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-import.sh#858-866)
  - [qcom-simple-import.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-simple-import.sh#110-119)

**Calls Internal Scripts:**<br>

- No Internal Calls to other scripts

**External Tools/Python packages dependencies**<br>

- python3 (standard library only)
- df

---
**Usage**<br>
##### Jenkins<br>
`Job Name`: N/A. Example call from `qcom-import.sh`:

```bash
cd $ANDROID_WKSP/.repo
d=$sync_snap_list_dir
mkdir -p $d
repo manifest > $d/manifest.xml
$CODE_SYNC_DIR/list-gits-mirrors.py $d/manifest.xml $d/gits.txt $d/gits.html
```

**Manual Execution**<br>
```bash
cd <repo_workspace>/.repo
```
> eg; the script must run inside `.repo`, it needs `manifests.git` and `project-objects`
```bash
repo manifest > /tmp/manifest.xml
python3 <code-sync>/list-gits-mirrors.py /tmp/manifest.xml /tmp/gits.csv /tmp/gits.html
```
---
**Parameters**<br>
| Parameter | Required (Y/N) | Description |
| :---: | :---: | :---: |
| $1 INPUT_MANIFEST_XML | Y | Manifest of the workspace, from `repo manifest` |
| $2 OUTPUT_CSV | Y | CSV file to write |
| $3 OUTPUT_HTML | Y | HTML file to write |

---
**Input**<br>

- `Input file(s)`:
  - the manifest file
  - `manifests.git/.repo_config.json`, for remotes with a relative `fetch`
  - `project-objects/<name>.git/objects/info/alternates`
- `Environment Variables`:

| Variable | Description |
| :---: | :---: |
| REPO_MIRROR_LOCATION | Shown in the HTML heading |
| JOB_NAME, BUILD_DISPLAY_NAME | Shown in the HTML heading |

---
**Output**<br>

- `Log files`: number of gits and time taken, on stdout
- `Reports`: the CSV and HTML files. Columns: project name, remote, remote URL, git size, mirror size, mirror location. The HTML also has subtotals and sortable columns.
- `Generated artifacts`: in the Jenkins archive under `result-dir/syncsnap/` (import) or `result-dir/repo-list/` (simple import)

---
**Key Functions / Logic**
| Function | Purpose |
| :---: | :---: |
| [Check arguments](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py#17-27) | Need three arguments and must run inside `.repo` |
| [Find NFS mounts](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py#31-33) | Find the NFS mount points with `df` |
| [Read manifest](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py#37-82) | Read remotes and projects, and the mirror path of each git |
| [getDirectorySize, fillSize](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py#86-100) | Count the size of a git and its mirror |
| [Count sizes](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py#116-138) | 64 processes for gits with the mirror on NFS, 8 for the rest |
| [Write CSV](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py#144-151) | Write the CSV file |
| [Write HTML](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/list-gits-mirrors.py#283-326) | Write the HTML table and totals |

---
**Notes**<br>
- Only reads. Nothing in the workspace is touched.
- The archived HTML looks plain in Jenkins because CSS is blocked. Download it to see the full table.
- Empty mirror size = the git does not use the mirror. Lots of big gits like that points to REPO_MIRROR or the mirror job.
- Taking too long? Skip the stage with SKIP_STAGES_BEFORE.
