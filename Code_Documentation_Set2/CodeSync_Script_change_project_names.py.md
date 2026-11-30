## CodeSync Script Documentation
#### Script: [change_project_names.py](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py)
#### Purpose:
`Rename the project names in a manifest or project list so they match AOSP names and do not clash on review.ptc.sony.co.jp`

The renames depend on the manifest type. The type comes from the environment variables JOB_NAME, AU_TAG and TREE_TYPE.

| Manifest type | When | Renames |
| :---: | :---: | :---: |
| OTHER | AU_TAG is not set | Remove `.git` at the end, remove `revision-history/` and `clo/la/` |
| QCOM_QSSI | TREE_TYPE starts with `la_qssi` or `LA.QSSI.` | Same as OTHER, plus remove `_repo` at the end and change `_group/` to `/` |
| QCOM_VENDOR | TREE_TYPE starts with `vendor_`, `la_vendor_`, `techpack_` or `LA.VENDOR.` | Same as QCOM_QSSI |
| QCOM_KERNEL | TREE_TYPE starts with `kernel_platform` or `KERNEL.PLATFORM.` | Same as QCOM_QSSI, plus `platform/external/dtc` -> `dtc-kernel` and `device/google/cuttlefish_vmm` -> `cuttlefish_vmm-kernel` (CM-4851) |

---
**Location**<br>

`Gerrit Repository` -> [code-sync](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master)<br>
`Gerrit` -> [change_project_names.py](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master/change_project_names.py)<br>

---
**Called By:**<br>

- `Jenkins Job`: not called directly. It runs through the `change_project_names` function in `common.sh`.
  - all `sync_manifest_*` jobs, through `ohd.sh` -> `ensure-projects-exist.sh`
  - all `import_qcom_{distro}_{tree-type-name}_{target-project}` jobs, defined in [template-qcom.yaml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/jenkins-jobs/template-qcom.yaml#1-271)

- `Parent Scripts(s)` :
  - [common.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/common.sh#5-24): runs it with `python3 -I`
  - [ensure-projects-exist.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/ensure-projects-exist.sh#47): renames the project list before creating gits
  - [qcom-ref.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-ref.sh#185-186): renames the projects in the reference manifest
  - [qcom-import.sh](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/qcom-import.sh#986): renames one project name inside `repo forall`

**Calls Internal Scripts:**<br>

- No Internal Calls to other scripts

**External Tools/Python packages dependencies**<br>

- python3 (standard library only: re, argparse, xml.etree)

---
**Usage**<br>
##### Jenkins<br>
`Job Name`: N/A. Example call from a parent script:

```bash
source $CODE_SYNC_DIR/common.sh
change_project_names project.list > project.list.tmp$$ && mv project.list.tmp$$ project.list
```

**Manual Execution**<br>
```bash
export JOB_NAME="manual_test"
```
> eg; JOB_NAME must be set, or the script stops. If it contains `qcom`, AU_TAG and TREE_TYPE must also be set.
```bash
export AU_TAG="AU_LINUX_ANDROID_LA.QSSI.17.0.R1.11.00.00.1421.047"
export TREE_TYPE="la_qssi"
```
> eg; leave AU_TAG empty for AOSP or partner-android manifests
```bash
python3 code-sync/change_project_names.py manifest.xml -o manifest_renamed.xml
```
```bash
echo "platform/external/dtc.git" | python3 code-sync/change_project_names.py
```
Unit tests:
```bash
cd code-sync
python3 -m unittest tests.unit.test_change_project_names -v
```
---
**Parameters**<br>
| Parameter | Required (Y/N) | Description |
| :---: | :---: | :---: |
| path | N | File to change. Reads stdin if not given. |
| --xml | N | `--xml` or `--xml=yes`: XML mode, only `<project name>` is changed. `--xml=no`: text mode. Default: XML mode for files ending in `.xml`. |
| -o, --output FILE | N | Write to FILE instead of stdout |
| -i, --in-place | N | Change the input file. Needs `path`. Cannot be used with `-o`. |

---
**Input**<br>

- `Input file(s)`: a manifest XML, or a text file with one project name per line
- `Environment Variables`:

| Variable | Description |
| :---: | :---: |
| JOB_NAME | Required. The Jenkins job name. |
| AU_TAG | Qualcomm AU tag. If set, the Qualcomm renames are used. Required when JOB_NAME contains `qcom`. |
| TREE_TYPE | Qualcomm tree type, eg; `la_qssi`, `LA.VENDOR.`, `kernel_platform`. Required when JOB_NAME contains `qcom`. |

---
**Output**<br>

- `Log files`: each changed name is printed to stderr as `Updated: 'old' -> 'new'` (XML mode only)
- `Reports`: N/A
- `Generated artifacts`: the changed manifest or list, on stdout, in the `-o` file, or in the input file with `-i`

---
**Key Functions / Logic**
| Function | Purpose |
| :---: | :---: |
| [apply_text_replacements](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py#39-53) | Apply the renames for the manifest type |
| [get_manifest_type](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py#55-78) | Check JOB_NAME, AU_TAG and TREE_TYPE and pick the manifest type |
| [update_xml_projects](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py#80-90) | Change the `name` of every `<project>` |
| [process_xml](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py#92-99) | Read and write the manifest in XML mode |
| [process_text](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py#101-112) | Read and write the file in text mode |
| [main](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/change_project_names.py#114-174) | Read the options and pick XML or text mode |

---
**Notes**<br>
- In Jenkins a failure here ends the shell straight away, and nothing gets pushed.
- New Qualcomm tree type? The script exits with "Unknown tree type". Add the prefix in `get_manifest_type` and in the unit tests.
- `_repo` is only stripped at the end of a name, so `platform/prebuilts/maven_repo/bumptech` stays as it is.
- Two gits clashing on the review server usually means a rename rule here is missing.
