## CodeSync Script Documentation
#### Script: [combine-mirror-manifest.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh)
#### Purpose:
`Combine the projects of several upstream manifests into one mirror manifest and push it to the mirror/manifest git`

Each source is given as one MANIFEST_SPEC string, `group|url|branch|pattern`:

| Field | Required (Y/N) | Example |
| :---: | :---: | :---: |
| group | Y | `aml`, `pdk`, `clo`. Written to the `groups` of each project. |
| url | Y | `https://partner-android.googlesource.com/platform/manifest`. Must be a URL, not a file path. |
| branch | Y | `v-aml-prebuilt-release` |
| pattern | N | Manifest file name pattern, eg; `default.xml`. Default `*.xml`. |

---
**Location**<br>

`Gerrit Repository` -> [code-sync](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master)<br>
`Gerrit` -> [combine-mirror-manifest.sh](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master/combine-mirror-manifest.sh)<br>

---
**Called By:**<br>

- `Jenkins Job`: all `update_combined_mirror_manifest_*` jobs, defined in [template-mirroring.yaml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/jenkins-jobs/template-mirroring.yaml#135-201), values in [project-mirrors.yaml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/jenkins-jobs/codesync.ptc.sony.co.jp/project-mirrors.yaml)
  - [update_combined_mirror_manifest_partner-android.googlesource.com](https://codesync.ptc.sony.co.jp/job/update_combined_mirror_manifest_partner-android.googlesource.com/): hourly, branch `partner-google`, aml and pdk manifests
  - [update_combined_mirror_manifest_review-plus.ptc.sony.co.jp](https://codesync.ptc.sony.co.jp/job/update_combined_mirror_manifest_review-plus.ptc.sony.co.jp/): weekdays 06:xx, branch `review-plus`, S-Link-Spica manifests
  - Both start `update_mirror_<name>_prod-codesync` when they finish

- `Parent Scripts(s)` : None

**Calls Internal Scripts:**<br>

- No Internal Calls to other scripts

**External Tools/Python packages dependencies**<br>

- git
- xmlstarlet
- realpath, sort, uniq
- `.netrc` for the upstream servers (the job uses credential `cm-account-netrc-credentials`)

---
**Usage**<br>
##### Jenkins<br>
`Job Name`: [update_combined_mirror_manifest_partner-android.googlesource.com](https://codesync.ptc.sony.co.jp/job/update_combined_mirror_manifest_partner-android.googlesource.com/)

```bash
# MANIFEST, SOURCE_URL and BRANCH are set by the job
export FILE_COMMIT_REV=commit_rev
code-sync/combine-mirror-manifest.sh --update-branch \
  'aml|https://partner-android.googlesource.com/platform/manifest|v-aml-prebuilt-release' \
  'pdk|https://partner-android.googlesource.com/platform/vendor/pdk/generic/fs/manifest|26Q1-fs-release|default.xml'
```

**Manual Execution**<br>
Build the manifest only, no push:
```bash
bash code-sync/combine-mirror-manifest.sh \
  'aml|https://partner-android.googlesource.com/platform/manifest|v-aml-prebuilt-release'
```
> eg; writes `default.xml` and `default.xml.pre-edit` in the current folder

Build and test the push with `git push -n`:
```bash
export GIT_PUSH_ARGS="-n"
export BRANCH="volatile-partner-google"
export MANIFEST="default.xml"
export SOURCE_URL="git://review.ptc.sony.co.jp/mirror/manifest"
```
```bash
bash code-sync/combine-mirror-manifest.sh --update-branch '<spec1>' '<spec2>'
```
---
**Parameters**<br>
| Parameter | Required (Y/N) | Description |
| :---: | :---: | :---: |
| --update-branch | N | Commit and push the result to the manifest git. Must be the first argument. |
| MANIFEST_SPEC... | Y | One or more `group\|url\|branch\|pattern` strings |
| SOURCE_URL | Y with --update-branch | Manifest git to push to, eg; `git://review.ptc.sony.co.jp/mirror/manifest` |
| BRANCH | Y with --update-branch | Branch of the manifest git, eg; `partner-google` |
| MANIFEST | Y with --update-branch | Output file name, eg; `default.xml`. Default `default.xml` without the option. |
| GIT_PUSH_ARGS | N | Extra `git push` options, eg; `-n` |
| FILE_COMMIT_REV | N | File to write the new commit SHA-1 to. Left empty if nothing changed. |

---
**Input**<br>

- `Input file(s)`: N/A. The upstream manifests are fetched with `git fetch --depth=1`.
- `Environment Variables`: see Parameters

---
**Output**<br>

- `Log files`: Jenkins console only
- `Reports`: N/A
- `Generated artifacts`:
  - `<MANIFEST>`: the combined manifest, one `<project>` per name
  - `<MANIFEST>.pre-edit`: the same before duplicates are removed
  - `sources.md`: list of the MANIFEST_SPECs (with --update-branch only)
  - `commit_rev`: SHA-1 of the pushed commit, or empty
- On the review server: a new commit on `<BRANCH>` of the manifest git, pushed to `refs/for/<BRANCH>` and then straight to `refs/heads/<BRANCH>`

---
**Key Functions / Logic**
| Function | Purpose |
| :---: | :---: |
| [Read options](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh#61-75) | Check the environment variables for `--update-branch` |
| [store_manifests](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh#79-96) | Fetch one manifest branch and keep the files that match the pattern |
| [is_url, parse_url](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh#98-112) | Split a URL into scheme, host and path |
| [Read specs](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh#119-125) | Split each MANIFEST_SPEC into group, url, branch and pattern |
| [Collect remotes and projects](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh#136-192) | Add the remote path to each project name and write one line per project |
| [Write manifest](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh#194-205) | Sort, save `.pre-edit`, remove duplicate projects |
| [Update branch](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/combine-mirror-manifest.sh#207-242) | Clone the manifest git, commit, push, write `commit_rev` |

---
**Notes**<br>
- Same-name projects are merged silently and the first one wins. Diff `.pre-edit` against the output to find them.
- One remote name with two hosts gives `FATAL: Remote <name>: different hosts` and the job fails.
- No change upstream means no commit, and the job is still green.
- The mirror update job is triggered every time. The 60 s wait happens only after a new commit.
- New source: add it under `index_manifests` in `project-mirrors.yaml`, then deploy the jobs.
