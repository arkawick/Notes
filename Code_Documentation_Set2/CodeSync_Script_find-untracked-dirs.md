## CodeSync Script Documentation
#### Script: [find-untracked-dirs](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/find-untracked-dirs)
#### Purpose:
`Print the top folders of a repo workspace that are not inside any git, eg; files Qualcomm ships outside the gits`

Example for a workspace `qssi_st`:

| Folder | Result |
| :---: | :---: |
| `qssi_st/.repo/` | Not searched |
| `qssi_st/managed/` (has `.git`) | Skipped |
| `qssi_st/symlinks-only/` (only symlinks) | Printed. Skipped with `-s`. |
| `qssi_st/untracked/` (real files) | Printed. Its subfolders are not printed again. |

---
**Location**<br>

`Gerrit Repository` -> [code-sync](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master)<br>
`Gerrit` -> [find-untracked-dirs](https://review-plus.ptc.sony.co.jp/plugins/gitiles/code-sync/+/refs/heads/master/find-untracked-dirs)<br>

---
**Called By:**<br>

- `Jenkins Job`: None. No job or script on `master` calls it. It is a manual helper.

- `Parent Scripts(s)` : None

**Calls Internal Scripts:**<br>

- No Internal Calls to other scripts

**External Tools/Python packages dependencies**<br>

- python3 3.9 or later (uses `list[str]` type hints)
- ls (only with `-l`)

---
**Usage**<br>
##### Jenkins<br>
`Job Name`: N/A

**Manual Execution**<br>
```bash
python3 code-sync/find-untracked-dirs <repo_workspace>
```
> eg; python3 code-sync/find-untracked-dirs qssi_st
```bash
python3 code-sync/find-untracked-dirs -s -l qssi_st vendor_st
```
> eg; -s skips folders that only have symlinks, -l shows the folder contents
---
**Parameters**<br>
| Parameter | Required (Y/N) | Description |
| :---: | :---: | :---: |
| paths | Y | One or more workspace folders |
| -L, --follow | N | Follow symlinks to folders |
| -l, --ls | N | Run `ls -FlAg` on each printed folder |
| -s, --no-symlink-only | N | Skip folders that have only symlinks and subfolders |

---
**Input**<br>

- `Input file(s)`: N/A. It reads the folder tree.
- `Environment Variables`: N/A

---
**Output**<br>

- `Log files`: N/A
- `Reports`: list of untracked folders on stdout
- `Generated artifacts`: N/A

---
**Key Functions / Logic**
| Function | Purpose |
| :---: | :---: |
| [build_dir_list](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/find-untracked-dirs#44-65) | List all folders, skip `.repo`, `.repo_bak` and the inside of `.git`, then sort them |
| [remove_git_siblings](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/find-untracked-dirs#67-89) | Remove folders that are inside a git |
| [dir_has_real_files](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/find-untracked-dirs#91-105) | Check if a folder has a file that is not a symlink |
| [print_selected](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/find-untracked-dirs#107-145) | Print each top folder that has no git inside |
| [main](https://www.unifys.sony.co.jp/opengrok/mc/CM/xref/master/code-sync/find-untracked-dirs#147-167) | Read the options and run for each path |

---
**Notes**<br>
- Nothing is changed, it only prints.
- Exit code 1 means one of the paths is not a folder.
- Folders it cannot read still get printed.
