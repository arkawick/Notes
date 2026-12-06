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

Once `NewBranchForm` no longer offers `MPF`, part of this file can never run. Removing it changes nothing
for users. It's tidy-up only, and the ticket is complete without it.

### Where this JS runs

- `cmweb-project/templates/base.html:95` loads the file on every page.
- `DOMRouter.hooks.request.branch_list` binds `getBranchName()` to `#generic-modal form.branch-form`.
  The only template with the `branch-form` class is `request/templates/request/branch_form.html`. That
  is the **New Branch** modal (`NewBranchForm`, `request/views.py:177`).
- The branch page of an **existing** branch uses `UpdateBranchForm`, which has no Type dropdown and
  doesn't use this code. So existing MPF branches never reach the code being removed.
- On every change in the modal, `getBranchName()` reads the selected type, shows or hides fields,
  builds the branch name preview (`#requested-name`) and writes it into the hidden `name` field.

### What is MPF-only

| Lines | Code | What it does | After the form change |
| --- | --- | --- | --- |
| 50-54 | `if (type == 'MPF') { ... }` | Shows the `notes` field, hides `qssi`, adds the HTML `required` attribute to `android` and `platform` | **Dead.** `type` can no longer be `'MPF'` |
| 55-59 | `} else { ... }` | Hides `notes`, removes `required` from `android` and `platform` | Now runs for **every** type, so it needs a closer look (below) |
| 108-122 | `} else if (type == 'MPF') { ... }` | Shows `android`/`platform` and builds `<android>-<platform>-urgent[-<free text>]` | **Dead.** Remove the whole branch; other types fall through to the final `else` as before |

`DECOUPLED` has no code of its own. When it was selected, it fell into the final `else` (lines
123-132), which hides the fields and adds no prefix. Nothing needs removing for it.

### Lines 55-59: which of the three lines are still needed

1. **`$('#id_notes').closest('.form-group').hide();` (keep).** `notes` is still in
   `NewBranchForm.Meta.fields` (`request/forms.py:123`), so Django still renders it. Only this line
   keeps it hidden. Drop the line only if you also remove `notes` from the form (see "Going one step
   further" below).
2. **`$('#id_android').attr('required', false)` (can go).** This only undid the `required` attribute
   that the MPF block had added when someone switched from MPF to another type. `android` is
   `required=False` in the form, so Django never renders `required`, and nothing else sets it.
3. **`$('#id_platform').attr('required', false)` (can go).** Same reason as `android`.

Removing lines 2 and 3 is optional. They do no harm, but they hint at a rule that no longer exists.

### The change

```diff
@@ getBranchName()
       } else {
         $('#id_operating_system').closest('.form-group').hide();
         $('#id_odm_vendor').closest('.form-group').hide();
       }
-      if (type == 'MPF') {
-        $('#id_notes').closest('.form-group').show();
-        $('#id_qssi').closest('.form-group').hide();
-        $('#id_android').attr('required', true)
-        $('#id_platform').attr('required', true)
-      } else {
-        $('#id_notes').closest('.form-group').hide();
-        $('#id_android').attr('required', false)
-        $('#id_platform').attr('required', false)
-      }
+      // notes was only used by the retired MPF type.
+      $('#id_notes').closest('.form-group').hide();

       if (type == 'DEVELOPMENT' || type == 'ODM') {
@@
         if (branch != "" && free_text != "") {
           branch += '-';
         }
-      } else if(type == 'MPF'){
-        $('#id_android').closest('.form-group').show();
-        $('#id_platform').closest('.form-group').show();
-        var android = $('#id_android').val();
-        var platform = $('#id_platform').val();
-        branch = ""
-        if (android != "" && platform != ""){
-          branch = android + '-' + platform;
-        }
-        if (branch != ""){
-          branch += "-urgent"
-        }
-        if (branch != "" && free_text != "") {
-          branch += '-';
-        }
       } else {
         $('#id_android').closest('.form-group').hide();
```

That removes 25 lines (50-59 and 108-122) and adds 2. As a side effect it removes the second `var android` / `var platform`
declaration in the same function, which was harmless in JS but confusing to read.

### Behaviour for the remaining types (unchanged)

| Type | Fields shown | Name built | Changed by the cleanup? |
| --- | --- | --- | --- |
| Development | android, platform, manifest (`qssi`) | `master`, `<android>-common`, `<android>-<qssi>[-<platform>]`, … | No |
| ODM | operating system, ODM vendor, android, platform | `odm/<vendor>/<os>/<…>` | No |
| Release | none of the optional ones | `<free text>` | No |
| Volatile | none | `volatile-<free text>` | No |
| Feature | none | `feature-<free text>` | No |

`notes` stays hidden for all of them, as before.

### Going one step further (Python change, optional)

`Branch.notes` (`request/models.py:1287`) is filled only by the New Branch form, and no template in
`request/` displays it. With MPF gone, the field is always hidden, so it could also be removed from
`NewBranchForm.Meta.fields` (`request/forms.py:122-123`):

```diff
         fields = ('name', 'type', 'free_text', 'operating_system',
-                  'odm_vendor', 'android', 'qssi', 'platform', 'notes')
+                  'odm_vendor', 'android', 'qssi', 'platform')
```

Then the `#id_notes` line in the JS can go too. Keep the **model** field: existing MPF branches have
notes stored, and dropping the column would need a migration. That belongs in the larger MPF cleanup
described in [What would make a model change possible](#what-would-make-a-model-change-possible).

### Out of scope (other cleanups, not MPF-related)

Seen in the same file, but **not** part of this ticket:

- Line 6 (`pk = m[1]`) and line 176 (`url = urlBase + ...`) assign to undeclared variables, which makes
  them globals.
- A few statements have no semicolons.

Leave these alone so the diff stays about MPF.

### Testing the JS change

There are no JS tests in the repo, so check by hand with `runserver` and a browser:

1. Run `make static` (or `./manage.py collectstatic`), then hard-refresh. `COMPRESS_OFFLINE` bundles
   the JS, so the browser may otherwise keep the old file.
2. Open **New Branch** and pick each type in turn: Development, Release, Volatile, Feature, ODM. Check
   that the right fields appear and that "Requested name" matches the table above.
3. Switch between types several times. `notes` must never appear, and Save must not be blocked by a
   "required" field.
4. Open the browser console and check that there are no JS errors on the New Branch modal.
5. Open the page of an existing branch. Nothing should change, since this code isn't used there.

The change reaches users through `make static`, which runs during the normal deploy. No other step is
needed.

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
Also remove the now-unreachable MPF code from cmweb.request.js:
the MPF field toggling in getBranchName() and the
<android>-<platform>-urgent name builder.
```
