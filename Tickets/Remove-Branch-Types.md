# Remove "Decoupled" and "Multi Platform Fix" from the New Branch Type dropdown

**Ticket:** Remove unused branch naming pattern from New Branch in CMWEB branch request tool
**Date:** 2026-12-02

## Request

In the CMWEB branch request tool, the **Type** dropdown of the **New Branch** form still offers two branch naming patterns that are no longer used:

- Decoupled (`DECOUPLED`)
- Multi Platform Fix (`MPF`)

Both are to be removed from the dropdown.

## Summary of the change

> **Status:** proposal only. No code has been changed yet; this document describes the change to make.

Filter the two types out of the New Branch form only. Leave the `Branch` model unchanged. The section [Can the model be updated instead?](#can-the-model-be-updated-instead) explains why.

| File | Change | Required |
| --- | --- | --- |
| `cmweb-app/request/forms.py` | Remove `DECOUPLED` and `MPF` from the `type` field's choices in `NewBranchForm.__init__` | Yes |
| `cmweb-app/request/static/js/cmweb.request.js` | Remove the MPF branch-name logic that can no longer run | Optional cleanup |
| `cmweb-app/request/models.py` | No change: `Branch.TYPE_CHOICES` stays as it is | No |

No migration and no `cmweb-scripts` change are needed.

## The change: `cmweb-app/request/forms.py`

In `class NewBranchForm` (line 77), add a class attribute and two lines at the end of `__init__` (line 143):

```diff
     def clean_name(self):
         ...
         return name

+    # Branch types no longer offered for new branches. They stay in
+    # Branch.TYPE_CHOICES so existing branches still display correctly.
+    RETIRED_TYPES = ('DECOUPLED', 'MPF')
+
     def __init__(self, *args, **kwargs):
         """Initialization."""
         super(NewBranchForm, self).__init__(*args, **kwargs)
         self.fields['name'].label = ''
         self.fields['name'].help_text = ''
         self.fields['name'].widget.attrs['style'] = 'display: none'
+        self.fields['type'].choices = [
+            c for c in self.fields['type'].choices
+            if c[0] not in self.RETIRED_TYPES]
```

After the change, the dropdown shows Development, Release, Volatile, Feature and ODM.

### Why this works

- **The dropdown comes from this form field.** `NewBranchForm` is the form behind New Branch (`request/views.py:177`). Its `type` field takes its options from `Branch.TYPE_CHOICES`. Filtering them in `__init__` removes the two entries from the dropdown.
- **The server rejects them too.** Django's `ChoiceField` validates against its own `.choices`. A crafted POST with `type=MPF` or `type=DECOUPLED` fails with "Select a valid choice", so the types are blocked, not just hidden.
- **This is the only form that creates branches with a chosen type.** `UpdateBranchForm` holds the type in a hidden field and offers no dropdown.

## Can the model be updated instead?

**Verdict: not safely, while any `DECOUPLED` or `MPF` branch exists in the database.** Removing the two entries from `Branch.TYPE_CHOICES` (`request/models.py:1265-1271`) would remove them from the dropdown, but it would also break the pages of every existing branch of those types. Change the form now. Change the model only later, as a separate cleanup, once no such branches are left.

### What depends on `Branch.TYPE_CHOICES`

| Where | What it does with the choices | Effect if `DECOUPLED`/`MPF` are removed from the model |
| --- | --- | --- |
| `NewBranchForm` (`request/forms.py:77`) | Builds the Type dropdown from the model choices | The two types disappear: the intended result |
| `UpdateBranchForm` (`request/forms.py:25`), used by `BranchDetail` (`request/views.py:330`) | Sends the branch's stored `type` back in a hidden field; Django validates it against the model choices | **Breaks.** Saving the page of an existing Decoupled or MPF branch fails with "Select a valid choice" |
| Branch admin (`request/admin.py:13-28`) | Edit form validates `type`; `list_filter` on `type` lists the choices | **Breaks** for editing those branches; they can no longer be filtered by type |
| Migrations (`request/migrations/0018_alter_branch_type.py`, 2025-11-04) | Django records `choices` in migrations; 0018 is the one that added `MPF` | A new `AlterField` migration would be generated and has to run through the `migrate_db` Jenkins job |
| Database column `request_branch.type` | Plain `varchar(12)`; choices are not enforced in the database | No effect: existing rows keep their `DECOUPLED`/`MPF` values |
| Templates `request/templates/inlines/request_branch.html:7` and `request/templates/request/branch_detail.html:74` | Show the stored code directly (`object.type`), not the choice label | No effect: they already show the code, not "Multi Platform Fix" |
| MPF approval flow (`request/models.py:467`, `518`, `1342`; `request/templates/inlines/request_branchrequest.html`; `request/templates/request/branchrequest_detail.html:3`) | Compares against the string `'MPF'`, not the choice list | No effect: keeps working for existing MPF requests |
| REST API (`api/serializers.py`) | Branch type is not exposed | No effect |

### Why the `UpdateBranchForm` break matters

The branch page is where users add repositories to a branch and act on its requests. In `BranchDetail` (`request/views.py:330`), the branch form (hidden `type` and `name`) and the request formset are submitted in one HTML form (`request/templates/request/branch_detail.html:28-69`). `form_valid()` (`request/views.py:365`), which saves the formset, only runs if the branch form is valid. So with the choices removed, an invalid `type` on an existing Decoupled or MPF branch blocks every change on that page, not just the type.

### What would make a model change possible

All of these have to be true first:

1. **No `DECOUPLED` or `MPF` branches remain**, or they are moved to another type. Check on prod in the Django shell:

   ```python
   from request.models import Branch
   Branch.objects.filter(type__in=['DECOUPLED', 'MPF']).values_list('type', 'name', 'status')
   ```

   The local sample database has no `Branch` rows, so it can't answer this; only prod can.
2. **No open MPF requests** depend on the MPF approval flow.
3. **The MPF code is removed**: the `arch_state`/`swp_state` handling in `request/models.py`, the MPF parts of the templates and JS, and the `SWProductOwner` and `MPFBranchTargets` models (`request/models.py:1471-1498`), if MPF is retired completely.
4. **A migration is written and run** through `migrate_db`. If rows are moved to another type, the same migration moves them.

That is a larger cleanup with schema and data changes, so it belongs in its own ticket, not this one.

## Optional cleanup: `cmweb-app/request/static/js/cmweb.request.js`

`getBranchName()` builds the branch name for each type. Its MPF code can no longer run:

- Lines 50-58: the `if (type == 'MPF') {...} else {...}` block that shows `notes` and makes android/platform required.
- Lines 108-120: the `else if (type == 'MPF') {...}` block that builds `<android>-<platform>-urgent`.

Removing them is tidy-up only. If you do, keep what the `else` part of the first block does (hide `notes`, set android/platform as not required), because the other types need it. `DECOUPLED` has no JS of its own. JS changes reach users through `make static` during the deploy.

## Check before shipping: the MPF message in `BranchRequestForm.clean()`

`request/forms.py:245-262` can reject a request with:

> Project belongs to MPF target. Please create request in MPF branch request.

After this change, users cannot create an MPF branch, so the message would point them at something they can't do. It only fires if the `MPFBranchTargets` table has rows.

Check `/admin/request/mpfbranchtargets/` on prod:

- **Empty:** leave the code as it is.
- **Has rows:** ask the ticket owner whether those targets are retired too. If yes, delete the rows. If not, MPF is still in use and the ticket needs another look.

## Testing

- Run `manage.py test request --keepdb`. No existing test refers to `DECOUPLED` or `MPF`, so nothing should break.
- Consider adding a test:
  - `NewBranchForm().fields['type'].choices` does not contain `MPF` or `DECOUPLED`.
  - A bound `NewBranchForm` with `type='MPF'` is invalid.
- Open New Branch locally and confirm the dropdown shows only Development, Release, Volatile, Feature and ODM.
- Open an existing MPF or Decoupled branch page and confirm it still saves.
- Run `make kwalitee` (80-column limit, docstrings).

## Deployment

This is an ordinary `cmweb-app` change:

- No migration, so no `migrate_db` run is needed.
- No `cmweb-scripts` change.
- If the JS is changed, `make static` in the deploy rebuilds the compressed assets.

## Commit message

```
Remove Decoupled and MPF types from New Branch request

Stop offering "Decoupled" and "Multi Platform Fix" in the Type
dropdown of the New Branch form, since these branch naming
patterns are no longer used.

The choices are filtered in NewBranchForm.__init__, so both the
dropdown and the server-side validation reject them for new
branches.

Branch.TYPE_CHOICES is left unchanged on purpose. Existing
DECOUPLED and MPF branches are still in the database, and
UpdateBranchForm sends the stored type back on every save of the
branch page. Removing the choices from the model would make those
branches fail validation on their branch page and in the admin,
and would need a migration. No migration is needed for this
change.
```

If the JS cleanup is included, add this before the last paragraph:

```
Also remove the now-unreachable MPF branch-name logic from
cmweb.request.js.
```
