# Review: CM-5302 — Remove manifest delta reporter from isobuild

| | |
|---|---|
| **Issue** | CM-5302 |
| **Reason for change** | The ISO build Android manifest job always times out during manifest delta report generation. |
| **Changes reviewed** | **offbuild** `8c79361e` (Change-Id `I89ffa6d9…`) and **cm_tools** `057d7689` (Change-Id `Idaa82a37…`) |
| **Author** | Ashwin Sutar, 2026-11-27 |
| **Checked against** | Snapshots of `semctools/offbuild` and `semctools/cm_tools` `master` taken 2026-11-13. The diff context lines match them. |
| **Verdict** | cm_tools: **+1** (nits). offbuild: **-1** (one functional issue). |

---

## 1. How `delta_report.html` was generated before this change

- `create_delta_report()` in `offbuild/isobuild/scriptutils.source:747`:
  - does nothing unless `CREATE_MANIFEST_DELTA_REPORT=true` (the default was `false`, from `template-isobuild.yaml`);
  - clones each project in `$PATCHED_PROJECTS` into `temp/`, writes an HTML header, and creates a virtualenv;
  - runs `cm_tools/experimental/jpto/manifest_delta_reporter.py` to compare `result-dir/$STATIC_MANIFEST` with `result-dir/patched_static.xml`, writing `result-dir/delta_report.html`;
  - packages the report as `delta-report-<component>…` and uploads it to C2D with `repository addpackage`.
- Called from these cm_tools scripts:

| Script | Line | When the call ran |
|---|---|---|
| `hudson-scripts/isobuild-superlabel-system.sh` | 15 | **On every system build, with no condition** |
| `hudson-scripts/isobuild-superlabel-manifest-init.sh` | 19 | Android builds with `USE_CODE_SYNC_MGR=true` |
| `hudson-scripts/isobuild-superlabel-android-matrix.sh` | 52 | The `common` cell when `USE_CODE_SYNC_MGR=false` |
| `hudson-scripts/isobuild-superlabel-amss-matrix.sh` | 13 | The `common` cell |

- `isobuild-superlabel-android-result.sh:26-28` and the AMSS job template then moved the report from the `HUDSON_PRODUCT=common` cell into `result-dir/`.

---

## 2. offbuild change (`8c79361e`)

### What it does
- Deletes `create_delta_report()` from `isobuild/scriptutils.source`.
- Removes the `CREATE_MANIFEST_DELTA_REPORT` parameter from the amss, android, system and compound job templates.
- Removes `CREATE_MANIFEST_DELTA_REPORT` from where it is written to the job property file and passed to triggered jobs (`scriptutils.source`, `compound.yaml`, `compound-matrix.yaml`).
- Removes `delta_report.html` from what is copied back from the matrix job (`copyartifact`) in the android and amss templates, and removes the AMSS `mv`.
- Removes the `create-manifest-delta-report: 'false'` default from `template-isobuild.yaml`.
- Changes when the `common` product is added (see 2.2).

### 2.1 Verified OK
- Every delta-report reference in offbuild is removed.
- No project YAML (`jenkins-jobs/<host>/project-*.yaml`) sets `create-manifest-delta-report`, so removing the default doesn't leave a broken placeholder.
- `manifest_delta_reporter.py` itself stays in cm_tools. That's correct, because `template-hourlybuild.yaml` and `cm_deltareport.sh` still use it.
- The deleted function also put `sub_label_packages` into the delta-report package. Because the default was `false`, normal builds never did this, so nothing changes for them.

### 2.2 ❌ Issue: AMSS now always gets a `common` matrix cell

```diff
         # For amss the common product only builds the manifest delta report, so
         # there is no point in adding it when no report is wanted.
-        if [ "$USE_CODE_SYNC_MGR" != "true" ] &&
-           { [ "$SYSTEM_COMPONENT" != "amss" ] || [ "$CREATE_MANIFEST_DELTA_REPORT" = "true" ]; }; then
+        if [ "$USE_CODE_SYNC_MGR" != "true" ]; then
             PRODUCTS+=" common"
         fi
```

- **Before:** AMSS got a `common` cell only when a report was requested, which was off by default.
- **After:** AMSS gets a `common` cell whenever codesyncmgr is off.
- With the cm_tools change, that cell runs `get_source_code` (a full source sync) and then does nothing. Every AMSS isobuild would waste a matrix node and a full sync.

**Fix:**
```bash
        # For amss the common product has nothing to build.
        if [ "$USE_CODE_SYNC_MGR" != "true" ] && [ "$SYSTEM_COMPONENT" != "amss" ]; then
            PRODUCTS+=" common"
        fi
```

### 2.3 ❌ Must not merge before the cm_tools change
Without the cm_tools change, the four call sites in section 1 fail under `#!/bin/bash -ex` with `create_delta_report: command not found` (exit 127). In three of them, `trap 'change_label_status_to_remove' EXIT` then also removes the label. Because `isobuild-superlabel-system.sh:15` has no condition, **every system isobuild would fail**.

---

## 3. cm_tools change (`057d7689`)

| File | Change | Verdict |
|---|---|---|
| `isobuild-superlabel-system.sh` | removes the call that ran on every build | ✅ |
| `isobuild-superlabel-manifest-init.sh` | removes the call after the codesyncmgr backup | ✅ |
| `isobuild-superlabel-android-matrix.sh` | removes the call from the `common` branch | ✅ ⚠️ leaves an unused `export REQUESTS_CA_BUNDLE` |
| `isobuild-superlabel-amss-matrix.sh` | removes the call from the `common` branch | ✅ ⚠️ the `common` branch now only contains an `export` |
| `isobuild-superlabel-android-post-manifest.sh` | `common` is now removed whenever `OBSOLETE_COMMON=true` | ✅ ⚠️ the comment at lines 16-17 still mentions the report |
| `isobuild-superlabel-android-result.sh` | removes the `mv delta_report.html` block | ✅ (see 3.1) |

After this change, nothing in cm_tools refers to `create_delta_report` or `CREATE_MANIFEST_DELTA_REPORT`.

### 3.1 The `set -o pipefail` removed with the block in `android-result.sh`
The removed block also ran `set -o pipefail` when `USE_CODE_SYNC_MGR=false`. Removing it is **safe**:
- The pipelines left in the script are `echo | sed` / `echo | tr` inside `$( )`, which can't fail in a way that matters.
- The `mv … sub_label_packages … || true` at line 47 already ignores errors.
- `sub_label_packages` is produced by `patch_delivery_gits` (`scriptutils.source:638-733`), not by the delta report, so that handling is unaffected.

### 3.2 Nits
1. `amss-matrix.sh`: drop the `common` branch entirely. It's dead code once the offbuild fix in 2.2 is in.
2. `android-matrix.sh`: remove the leftover `export REQUESTS_CA_BUNDLE=…` in the `common` branch.
3. `android-post-manifest.sh:16-17`: reword the comment, which still refers to the delta report.

---

## 4. Both changes

- **Merge order:** cm_tools first, then offbuild. Removing the calls is safe while the function still exists.
- **Gerrit topic:** put both changes in the same topic (e.g. `CM-5302`) so they're reviewed and merged together.
- **Commit message (both):** "ISO Build Android Manifest always job times out" is garbled, and "gener-ation" is split across a line. Suggested wording:
  > The ISO build Android manifest job always times out during manifest delta report generation. Remove the delta report generation option from isobuild.

---

## 5. Gerrit review replies

### cm_tools (`Idaa82a37…`)
```
+1

Verified:
1. All create_delta_report calls (system, manifest-init, android-matrix,
   amss-matrix) and CREATE_MANIFEST_DELTA_REPORT checks are removed; no
   references remain in cm_tools.
2. Dropping "set -o pipefail" in android-result.sh is safe; the remaining
   commands do not depend on it, and the sub_label_packages handling is unaffected.

Nits:
- amss-matrix.sh: the "common" branch now only exports REQUESTS_CA_BUNDLE;
  please drop the branch, or rely on the offbuild change to exclude amss common.
- android-matrix.sh: the REQUESTS_CA_BUNDLE export in the common branch is no
  longer used.
- android-post-manifest.sh:16-17: comment still refers to the delta report.

This must merge before the offbuild change (same topic CM-5302), otherwise
system isobuild fails with "create_delta_report: command not found".
```

### offbuild (`I89ffa6d9…`)
```
-1 (Code-Review)

1. scriptutils.source:255: the new condition adds "common" for amss whenever
   CSM is off. With the cm_tools change, that cell only syncs the full source
   and does nothing. Please keep the amss exclusion:
   if [ "$USE_CODE_SYNC_MGR" != "true" ] && [ "$SYSTEM_COMPONENT" != "amss" ]; then
   and update the comment above it.
2. Depends on the cm_tools change (CM-5302), which must merge first.
3. Nit: commit message wording ("always job times out", "gener-ation").

Rest verified: all CREATE_MANIFEST_DELTA_REPORT parameters, propfile/trigger
pass-throughs and the delta_report.html copyartifact are removed, and no
project YAML overrides create-manifest-delta-report.
```

---

## 6. How to verify before merge

### 6.1 Static checks (local, a few minutes)
Run these in scratch copies of both repos at current `master`:
```bash
git fetch origin && git checkout origin/master
git fetch git://review.ptc.sony.co.jp/semctools/<repo> refs/changes/<NN>/<change>/<ps> && git cherry-pick FETCH_HEAD

# 1. no references left (run in both repos; expect no output except manifest_delta_reporter.py users)
grep -rn "create_delta_report\|CREATE_MANIFEST_DELTA_REPORT\|create-manifest-delta-report\|delta_report" . \
  | grep -v "manifest_delta_reporter.py\|manifest_review_supporter.py\|cm_deltareport.sh\|template-hourlybuild.yaml"

# 2. shell syntax (cm_tools)
for f in hudson-scripts/isobuild-superlabel-*.sh; do bash -n "$f" || echo "FAIL $f"; done
bash -n isobuild/scriptutils.source        # offbuild
```

### 6.2 JJB render (offbuild YAML side)
Render the jobs with and without the change and diff the XML. Only the expected removals should show up.
```bash
cd jenkins-jobs
export JENKINS_URL=https://ci-cm.ptc.sony.co.jp
git submodule update --init
make clean deployment-env
git checkout origin/master            && make test && cp -r ../configurator/xml /tmp/xml-before
git checkout <change-sha>             && make test && cp -r ../configurator/xml /tmp/xml-after
diff -r /tmp/xml-before /tmp/xml-after | grep -v "^Only in" | less
```
Expected diff, for isobuild jobs only:
- the `CREATE_MANIFEST_DELTA_REPORT` parameter is gone from the amss, android, system and compound jobs;
- the `CREATE_MANIFEST_DELTA_REPORT=` line is gone from the compound and compound-matrix property files and trigger parameters;
- `delta_report.html` is gone from the android `copyartifact` filter, and the amss `copyartifact` step and `mv` are gone.

No job outside isobuild should change.

### 6.3 Test run on Jenkins with the changes cherry-picked
Isobuild jobs can cherry-pick unmerged changes at run time:
- `OFFBUILD_SCRIPT_CHANGE_NUMBERS=<offbuild change number>`
- `CM_TOOLS_SCRIPT_CHANGE_NUMBERS=<cm_tools change number>`

(`hudson-scripts/fetch-semctools-{offbuild,cm-tools}.sh`). Use the sandbox site if an isobuild exists there.

> **Limitation:** this only applies the **script** changes (`scriptutils.source`, `hudson-scripts/*`). The **YAML** changes (parameters, `copyartifact`) are not applied until JJB deploys them, so the old `CREATE_MANIFEST_DELTA_REPORT` checkbox still appears. Leave it **unticked**.

Trigger the **isobuild compound** job with system + android + amss, and keep the default `USE_CODE_SYNC_MGR=false` (from `template-isobuild.yaml:76`). Then check:

| # | Where | Expected |
|---|---|---|
| 1 | Console of each job, start | the cherry-pick of both change numbers succeeds |
| 2 | System job | no `create_delta_report: command not found`; label status is not set to remove; job is green |
| 3 | Android manifest job | no delta-report step; duration well below the timeout (compare with a previous run) |
| 4 | Android matrix axes | `common` present only if `OBSOLETE_COMMON=false` (`run-offbuild-common.sh` exists on the branch) |
| 5 | Android result job | `sub_label_packages` still in `result-dir/` and uploaded |
| 6 | AMSS matrix axes | **with the patch as submitted there is a `common` cell** (the issue in 2.2); after the fix there is none |
| 7 | C2D label | no `delta-report-*` package; the other packages are there as before |

If possible, run the Android job once more with `USE_CODE_SYNC_MGR=true` to cover the `manifest-init.sh` path.

### 6.4 Negative check (optional)
Run the same compound job with **only** `OFFBUILD_SCRIPT_CHANGE_NUMBERS`, without the cm_tools change. The system job should fail with `create_delta_report: command not found`. This proves the merge-order requirement in 2.3 is real. Don't do this on a site where it would create a label that other people use.

---

## 7. After merge: what to check on a real run
1. **System isobuild:** finishes without `command not found`, and the label is not removed.
2. **Android isobuild with `USE_CODE_SYNC_MGR=false`:**
   - `common` is in the matrix only when `OBSOLETE_COMMON=false`;
   - `sub_label_packages` is still copied back and uploaded.
3. **Android isobuild with `USE_CODE_SYNC_MGR=true`:** the manifest job finishes well within its timeout, which confirms the original problem is fixed.
4. **AMSS isobuild:** there is no `common` cell in the matrix (needs the fix in 2.2).
5. **Job pages after the JJB deploy:** the "Tick to generate the manifest delta report" parameter is gone from the amss, android, system and compound jobs.
