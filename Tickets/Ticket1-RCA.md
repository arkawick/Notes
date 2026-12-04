# RCA: Citrine target sublabel not indexed in system SW labels

**Ticket:** Target manifest SW labels not getting indexed for citrine
**Date:** 2026-12-02

## Summary

System SW labels on `a17-citrine-bpf` were indexed without their target manifest sublabel, so CMWEB showed them as incomplete. The QSSI and AMSS sublabels were linked normally.

**Root cause:** the platform `citrine` had no entry in the **Platforms** table in the CMWEB admin (`request.Platform`). The indexer works out a label's platform by matching the parts of its branch name against active Platform entries. With no match it could not find the per-platform target delivery list, so it skipped the target sublabel without a warning.

**Fix:** `citrine` was added to the Platforms table and the branch was re-indexed (`run_commands` #223 on 2026-11-18). The target sublabel is now linked.

No code was wrong: a configuration step for the new platform was missing, and the indexer logged the failure only at debug level.

## Impact

Every system SW label on `a17-citrine-bpf` built from 2026-11-10 until the fix on 2026-11-18 was shown as incomplete in CMWEB. Only CMWEB's view of the builds was affected; the builds themselves were not.

| Affected | Effect |
| --- | --- |
| System labels A17-CITRINE-BPF-261110-1406, -261111-0631, -261112-0625 | Marked incomplete; only 2 of the 3 expected sublabels (QSSI, AMSS) were linked |
| Target content in those labels | Target repositories and commits were missing from the system label's sublabel view and commit lists |
| Target manifest labels (`platform/targetmanifest`) | Not affected: they indexed fully when indexed on their own ([target label list](https://cmweb.ptc.sony.co.jp/builds/branch/a17-citrine-bpf/manifest/platform/targetmanifest)) |
| Other platforms and branches | Not affected: their platforms were already in the Platforms table |

Open question: were any other system labels on this branch, or other branches for a new platform, indexed during this window?

## Timeline

The issue lasted 8 days, from the first citrine system build on 2026-11-10 to the fix on 2026-11-18. Times are from the Jenkins logs, newest first.

| Date and time | Event |
| --- | --- |
| 2026-11-18 06:12–06:15 | [`run_commands` #223](https://ci-tools.ptc.sony.co.jp/job/cmweb/job/run_commands/223/console) re-indexes the system branch: the target sublabel is found (`build-metadata-android-target`) and A17-CITRINE-BPF-261118-0507 completes |
| 2026-11-17 to 11-18 | Root cause found: `citrine` missing from the Platforms table; entry added in the admin |
| 2026-11-17 11:25 | [`run_commands` #222](https://ci-tools.ptc.sony.co.jp/job/cmweb/job/run_commands/222/console): `index_sublabels` on A17-CITRINE-BPF-261110-1406 links QSSI and AMSS but still no target; job reports SUCCESS |
| 2026-11-17 10:59 | [`run_commands` #221](https://ci-tools.ptc.sony.co.jp/job/cmweb/job/run_commands/221/console): `index_jenkins_job` on the system branch; same result |
| 2026-11-17 10:51 | [`run_commands` #220](https://ci-tools.ptc.sony.co.jp/job/cmweb/job/run_commands/220/console): target manifest labels indexed on their own, successfully. This rules out a target indexing failure |
| 2026-11-17 | Ticket raised: target labels not indexed for citrine |
| 2026-11-10 | First affected system build, A17-CITRINE-BPF-261110-1406 |

## Root cause

The indexer finds the target sublabel through a platform lookup that depends on the Platforms admin table, and `citrine` was not in it.

How the indexer links sublabels to a system label (`explorer/management/commands/index_sublabels.py:107`):

1. For each delivery git in `DELIVERY_GITS` (`explorer/constants.py:24-35`) that is in the system manifest, it calls `get_decoupled_app_packages()` to read the list of delivered build-metadata packages. For citrine, three delivery gits are present: AMSS (`pld-packages`), QSSI (`android-qssi-packages`) and target (`android-target-packages`). The log shows the other four as "not in manifest".
2. `get_decoupled_app_packages()` (`packages/management/indexing.py:160-189`) works out the platform. It splits the branch name `a17-citrine-bpf` on `-` and takes the first part that matches the `value` of an **active** `request.Platform` row (`request/models.py:1391`). With no `citrine` row, `platform` stayed `None`.
3. `get_decoupled_packages()` (`packages/management/indexing.py:283-372`) looks for the delivery list in a fixed order: `package-files/`, `delivery.xml`, `<variant>/packages.xml`, `packages.xml`, `<platform>/<variant>/packages.xml`, then `<platform>/packages.xml`. The QSSI and AMSS gits matched one of the earlier layouts that don't depend on the platform, so they worked. The target git needs one of the per-platform layouts. With `platform = None`, `platform.encode()` raised `AttributeError`. The code caught it, logged it at **debug** level, and returned an empty result.
4. With no target package in the result, no target sublabel was linked. `Label.save()` (`explorer/models.py:1376-1386`) expects one sublabel per delivery git present (3) and found 2. It set `sublabels_incomplete`, and the label showed as incomplete.

The target git's per-platform folder layout is inferred from the code and from the fact that adding the Platform row fixed the problem. Nobody has confirmed it in the repo.

The same logs contain unrelated noise: `Revision not found` warnings on the all-zero SHA (repos new in this branch, with no previous revision), and `MultipleObjectsReturned` errors while indexing `platform/targetmanifest`. Neither stopped the target labels from indexing, and neither caused this issue.

## Why it was not detected earlier

Nothing in the indexing runs pointed at the platform lookup. The problem looked like a target indexing failure until someone traced the code.

- **The failure was logged at debug level.** The jobs run with `-v3`, but the "No tree object" and "No blob" messages in `get_decoupled_packages()` are `logging.debug` calls. No warning said that the platform could not be found or that the target delivery list was missing.
- **The jobs reported SUCCESS.** Both runs that missed the sublabel (#221, #222) exited 0 with an empty `failed_commands`. A missing sublabel only shows up as an "incomplete" flag in the UI.
- **Adding a platform has an undocumented step.** The Platforms table is maintained by hand in the admin. Nothing in the branch or label setup checks that the platform in a new branch name has a row there.
- **The table looks unrelated.** `request.Platform` also feeds the Platform dropdown in the branch request tool. It reads as a request-tool setting, not something the indexer depends on.

## Resolution

The fix was a configuration change only. No code was changed or deployed.

1. Added a Platform row for citrine in the CMWEB admin (Request › Platforms), with `value` = `citrine` and **Active** ticked. `value` must match the platform part of the branch name exactly.
2. Re-indexed the system branch with [`run_commands` #223](https://ci-tools.ptc.sony.co.jp/job/cmweb/job/run_commands/223/console) on 2026-11-18:
   ```
   index_jenkins_job https://ci-cm.ptc.sony.co.jp/job/offbuild_a17-citrine-bpf_system --branch a17-citrine-bpf --manifest platform/systemmanifest --days 50.0
   ```

**Verification:** the #223 log shows `index_sublabels: platform/targetmanifest A17-CITRINE-BPF-261112-0221 build-metadata-android-target`, meaning the target sublabel was found and linked. A17-CITRINE-BPF-261118-0507 then completed with 7 commits indexed. The [system label list for a17-citrine-bpf](https://cmweb.ptc.sony.co.jp/builds/branch/a17-citrine-bpf/manifest/platform/systemmanifest) should no longer show these labels as incomplete.

Open question: did #223 also complete the three older labels (261110-1406, 261111-0631, 261112-0625)? For any that still shows incomplete, run `index_sublabels <label> platform/systemmanifest --reindex-existing`.

## Corrective and preventive actions

The fix is done. The follow-ups would make the next missing platform visible on the first day instead of after a ticket. Owners and dates are not yet assigned.

| # | Action | Owner | Status |
| --- | --- | --- | --- |
| 1 | Add `citrine` to the Platforms table and re-index `a17-citrine-bpf` | | Done (2026-11-18) |
| 2 | Confirm the three older citrine system labels are no longer incomplete; re-index any that are | | Open |
| 3 | Log a **warning** in `get_decoupled_app_packages()` (`packages/management/indexing.py:177-180`) when no active platform matches the branch name, naming the branch and the parts it tried | | Open |
| 4 | Raise the final fallback in `get_decoupled_packages()` (`packages/management/indexing.py:369-372`) from debug to warning, so a delivery git that yields no package list shows in the job log | | Open |
| 5 | Add "create the Platform row in the admin" to the checklist for bringing up a new platform, before its first branch is indexed | | Open |
| 6 | Audit the Platforms table against active branch names on `platform/systemmanifest` to find any other platform that is missing or inactive | | Open |
| 7 | Check whether the existing `find_incomplete_labels` Jenkins job (`jobs_on_cloud/find_incomplete_labels.yaml`) could alert on labels whose sublabels stay incomplete for more than a day | | Open |
