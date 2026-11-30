## CodeSync Script Documentation
#### Script: [purge-stale-mirror.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh)
#### Purpose:
`Delete mirror gits that have not been in the mirror manifest since a given date`

It reads the whole git history of the mirror manifest. A project is stale when the last commit that had it is older than `--missing-since`. The script then removes `<mirror>/<project>.git`.

---
**Location**<br>

`Gerrit Repository` -> [code-sync](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master)<br>
`Gerrit` -> [purge-stale-mirror.sh](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master/purge-stale-mirror.sh)<br>

---
**Called By:**<br>

- `Jenkins Job`: all `delete_stale_repository_mirror_*` jobs, defined in [template-mirroring.yaml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/jenkins-jobs/template-mirroring.yaml#203-267), values in [project-mirrors.yaml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/jenkins-jobs/codesync.ptc.sony.co.jp/project-mirrors.yaml)
  - [delete_stale_repository_mirror_partner-android.googlesource.com_prod-codesync](https://codesync.ptc.sony.co.jp/job/delete_stale_repository_mirror_partner-android.googlesource.com_prod-codesync/): Sundays 07:xx, `4 months ago`, branch `partner-google`
  - `delete_stale_repository_mirror_review-plus.ptc.sony.co.jp_prod-codesync`: disabled in the code

- `Parent Scripts(s)` : None

**Calls Internal Scripts:**<br>

- No Internal Calls to other scripts

**External Tools/Python packages dependencies**<br>

- git
- xmlstarlet
- GNU getopt, date, find, xargs

---
**Usage**<br>
##### Jenkins<br>
`Job Name`: [delete_stale_repository_mirror_partner-android.googlesource.com_prod-codesync](https://codesync.ptc.sony.co.jp/job/delete_stale_repository_mirror_partner-android.googlesource.com_prod-codesync/)

```bash
# MANIFEST, SOURCE_URL and BRANCH are set by the job
mkdir -p result-dir
opts='-C /mnt/ebs2/gitmirror/partner-android.googlesource.com --show-untracked --write-log=result-dir/deletelog.txt'
[ "${DRY_RUN,,}" = true ] && opts+=' -n'
[ -n "$MISSING_SINCE" ] && opts+=' --missing-since="$MISSING_SINCE"'
eval code-sync/purge-stale-mirror.sh $opts
```

**Manual Execution**<br>
```bash
export BRANCH="partner-google"
export MANIFEST="default.xml"
export SOURCE_URL="git://review.ptc.sony.co.jp/mirror/manifest"
```
```bash
bash code-sync/purge-stale-mirror.sh -n -u -C /mnt/ebs2/gitmirror/partner-android.googlesource.com --write-log=p.log --missing-since="4 months ago"
```
> eg; -n is a dry run. Remove it only after checking `p.log`.
---
**Parameters**<br>
| Parameter | Required (Y/N) | Description |
| :---: | :---: | :---: |
| -n, --dry-run | N | Remove nothing, only print |
| -C, --directory DIR | N | Mirror folder to clean. Default: current folder. |
| -s, --missing-since STRING | N | Date or period for `date`, eg; `4 months ago`. Default: UNIX epoch, so nothing is removed. |
| -u, --show-untracked | N | Also print gits and files that were never in the manifest |
| -w, --write-log FILE | N | Write the stale projects and removed folders to FILE |
| -q, --quiet | N | Print only errors and warnings |
| -h, --help | N | Show help |
| SOURCE_URL | Y | Mirror manifest git, eg; `git://review.ptc.sony.co.jp/mirror/manifest` |
| BRANCH | Y | Branch of the manifest git, eg; `partner-google` |
| MANIFEST | Y | Manifest file in the git, eg; `default.xml` |

---
**Input**<br>

- `Input file(s)`: N/A. The manifest git is cloned into `tmp.manifest` and removed at the end.
- `Environment Variables`: SOURCE_URL, BRANCH, MANIFEST (see Parameters)

---
**Output**<br>

- `Log files`: Jenkins console, and the `--write-log` file (`result-dir/deletelog.txt` in the job)
- `Reports`: number of stale projects and removed folders, and the untracked list with `-u`
- `Generated artifacts`: N/A
- On the mirror: stale `<project>.git` folders are deleted

---
**Key Functions / Logic**
| Function | Purpose |
| :---: | :---: |
| [Read options](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#11-36) | Read the options with getopt |
| [Check variables](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#73-79) | Stop if SOURCE_URL, BRANCH or MANIFEST is missing |
| [tee_file, log_file, log_always, log](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#81-97) | Print messages and write them to the log file |
| [Stale date](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#104-130) | Turn `--missing-since` into a time, clone the manifest, and check the latest commit is newer |
| [Walk history](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#137-146) | Read every manifest commit, oldest first, and save the last time each project was seen |
| [Find stale](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#148-157) | Projects last seen before the stale date |
| [Remove](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#159-203) | Delete `<project>.git` in the mirror folder |
| [Show untracked](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/purge-stale-mirror.sh#209-222) | Print gits and files that were never in the manifest |

---
**Notes**<br>
- There is no undo for a deleted mirror git. Do a DRY_RUN first whenever MISSING_SINCE changes.
- A project that returns to the manifest is cloned again by the next mirror update.
- Nothing gets removed when the newest manifest commit is already older than the stale date.
- `publishers:` appears twice in the template, which may drop the archive step for `deletelog.txt`. Confirm on the live job.
