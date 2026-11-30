## CodeSync Script Documentation
#### Script: [join_manifests.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/join_manifests.sh)
#### Purpose:
`Merge two repo manifest files into one and keep Qualcomm's own tags, which repo manifest removes`

Originally taken from Qualcomm's grease_utilities. The Qualcomm import runs it to fold `.repo/local_manifests/` into the main manifest.

| Same remote name in both files | Result |
| :---: | :---: |
| Same `fetch` | The copy from the first file is removed |
| Different `fetch` | Renamed to `<name>1` and `<name>2`, only if ALLOW_REMOTE_RENAMING=true. Otherwise the script stops. |

---
**Location**<br>

`Gerrit Repository` -> [code-sync](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master)<br>
`Gerrit` -> [join_manifests.sh](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master/join_manifests.sh)<br>

---
**Called By:**<br>

- `Jenkins Job`: not called directly. Used in the ref stage of all `import_qcom_{distro}_{tree-type-name}_{target-project}` jobs, defined in [template-qcom.yaml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/jenkins-jobs/template-qcom.yaml#1-271)

- `Parent Scripts(s)` :
  - [qcom-ref.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-ref.sh#53-56)
  - [qcom-ref-sdph2021.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-ref-sdph2021.sh#29)

**Calls Internal Scripts:**<br>

- No Internal Calls to other scripts

**External Tools/Python packages dependencies**<br>

- xmlstarlet

---
**Usage**<br>
##### Jenkins<br>
`Job Name`: N/A. Example call from `qcom-ref.sh`:

```bash
for f in $(realpath -eq .repo/local_manifests/*.xml || true); do
    $CODE_SYNC_DIR/join_manifests.sh $AU_TAG.xml $f >$AU_TAG.xml.tmp
    mv $AU_TAG.xml.tmp $AU_TAG.xml
done
```

**Manual Execution**<br>
```bash
export ALLOW_REMOTE_RENAMING="false"
```
> eg; optional. Set true only if you checked that renaming the remotes is fine.
```bash
bash code-sync/join_manifests.sh main.xml local.xml > joined.xml
```
---
**Parameters**<br>
| Parameter | Required (Y/N) | Description |
| :---: | :---: | :---: |
| $1 manifest 1 | Y | First manifest file |
| $2 manifest 2 | Y | Second manifest file |
| ALLOW_REMOTE_RENAMING | N | true: rename remotes with the same name and a different fetch. Default: stop. |

---
**Input**<br>

- `Input file(s)`: the two manifest files
- `Environment Variables`:

| Variable | Description |
| :---: | :---: |
| ALLOW_REMOTE_RENAMING | See Parameters |

---
**Output**<br>

- `Log files`: remote conflicts are printed to stderr
- `Reports`: N/A
- `Generated artifacts`: the merged manifest on stdout. Non-project tags of file 1, then of file 2, then the projects of file 1, then of file 2.

---
**Key Functions / Logic**
| Function | Purpose |
| :---: | :---: |
| [Check arguments](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/join_manifests.sh#10-13) | Need exactly two files |
| [remove_default, remove_defaults](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/join_manifests.sh#17-37) | Move default values into each tag. Not used now. |
| [update_remote](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/join_manifests.sh#43-50) | Rename a remote and every tag that uses it |
| [remove_remote](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/join_manifests.sh#53-57) | Remove a remote tag |
| [Check remotes](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/join_manifests.sh#69-99) | Find remotes with the same name and remove or rename them |
| [Write manifest](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/join_manifests.sh#101-112) | Join both files and format with `xmlstarlet fo` |

---
**Notes**<br>
- Wrong number of arguments: it prints ERROR but still exits 0, and the caller ends up with an empty manifest.
- `<default>` from both files stays in the output. Worth a look when they differ.
- Duplicate projects stay too.
- On `FATAL: No remote renaming allowed`, compare the two `fetch` values first. Set ALLOW_REMOTE_RENAMING only when you are sure.
