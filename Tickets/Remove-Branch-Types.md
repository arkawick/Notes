# Remove "Decoupled" and "Multi Platform Fix" from the New Branch Type dropdown

**Ticket:** Remove unused branch naming pattern from New Branch in CMWEB branch request tool
**Date:** 2026-12-02

## Request

In the CMWEB branch request tool, the **Type** dropdown of the **New Branch** form still offers two branch naming patterns that are no longer used:

- Decoupled (`DECOUPLED`)
- Multi Platform Fix (`MPF`)

Both are to be removed from the dropdown.

## Summary of the change

Filter the two types out of the New Branch form only. Leave the `Branch` model unchanged.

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

## Why the model is not changed

Removing the two entries from `Branch.TYPE_CHOICES` (`request/models.py:1264-1271`) would also remove them from the dropdown, but it would break existing data:

1. **Pages for existing Decoupled and MPF branches would stop saving.** The branch page (`BranchDetail`, `request/views.py:330`) uses `UpdateBranchForm`. That form sends the branch's stored `type` back in a hidden field, and the value is checked against the model's choices on every save. A branch stored as `MPF` or `DECOUPLED` would fail with "Select a valid choice". Users could no longer add repositories or act on requests for those branches, because that page saves the branch form and the request formset together.
2. **The admin would break the same way.** Editing one of those branches in `/admin/` would fail model validation.
3. **Labels would turn into raw codes.** Without a matching choice, `get_type_display()` and the admin would show `MPF` and `DECOUPLED` instead of "Multi Platform Fix" and "Decoupled".
4. **It would need a migration.** Django records `choices` in migrations, so `makemigrations` would generate an `AlterField`. It changes nothing in the database, but it is still a schema change that has to go through the `migrate_db` Jenkins job as a separate step.

The MPF approval flow (`request/models.py:467`, `518`, `1342` and `request/templates/inlines/request_branchrequest.html`) compares against the string `'MPF'`, not the choice list. It keeps working for existing MPF requests either way.

Removing the types from the model only makes sense once no `DECOUPLED` or `MPF` branches remain and the MPF code has been removed. That would be a separate ticket with a data migration.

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
branches fail validation, show raw type codes, and need a
migration. No migration is needed for this change.
```

If the JS cleanup is included, add this before the last paragraph:

```
Also remove the now-unreachable MPF branch-name logic from
cmweb.request.js.
```
