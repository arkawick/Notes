### Remove "Decoupled" and "Multi Platform Fix" from the New Branch Type dropdown: analysis and proposed change

**Status:** analysis done, change proposed. No code has been changed yet.

**Proposal in short:**
- Remove `DECOUPLED` and `MPF` from the Type dropdown of the **New Branch** form only, by filtering them in `NewBranchForm`.
- Leave the `Branch` model unchanged, so existing Decoupled and MPF branches keep working.
- No migration and no deployment-script change are needed.
- Optionally, remove the MPF-only JavaScript that can no longer run.

---

#### 1. Request

The **Type** dropdown in the CMWEB branch request tool's **New Branch** form still offers two branch naming patterns that are no longer used:

- Decoupled (`DECOUPLED`)
- Multi Platform Fix (`MPF`)

Both should be removed from the dropdown.

#### 2. Proposed change

| File | Change | Required |
| --- | --- | --- |
| `cmweb-app/request/forms.py` | Filter `DECOUPLED` and `MPF` out of the `type` field choices in `NewBranchForm.__init__` | **Yes** |
| `cmweb-app/request/static/js/cmweb.request.js` | Remove the MPF branch-name logic that can no longer run | Optional cleanup |
| `cmweb-app/request/models.py` | No change: `Branch.TYPE_CHOICES` stays as it is | No |

The change in `request/forms.py` (`class NewBranchForm`):

```python
    # Branch types no longer offered for new branches. They stay in
    # Branch.TYPE_CHOICES so existing branches still display correctly.
    RETIRED_TYPES = ('DECOUPLED', 'MPF')

    def __init__(self, *args, **kwargs):
        """Initialization."""
        super(NewBranchForm, self).__init__(*args, **kwargs)
        ...
        self.fields['type'].choices = [
            c for c in self.fields['type'].choices
            if c[0] not in self.RETIRED_TYPES]
```

After the change the dropdown offers **Development, Release, Volatile, Feature and ODM**.

#### 3. Why the change goes in the form

- **The dropdown is built from this form field.** `NewBranchForm` is the form behind New Branch, and its `type` field takes its options from `Branch.TYPE_CHOICES`.
- **The server rejects the two types too.** Django checks a submitted value against the field's own choices. A hand-crafted request with `type=MPF` or `type=DECOUPLED` fails with *"Select a valid choice"*, so the types are blocked, not just hidden.
- **No other form picks a branch type.** The branch page of an existing branch (`UpdateBranchForm`) holds the type in a hidden field and has no dropdown.

#### 4. Why not change the model instead

Removing the two entries from `Branch.TYPE_CHOICES` would also remove them from the dropdown, but it **breaks existing branches** of those types:

| Area | Effect if the choices are removed from the model |
| --- | --- |
| Branch page of an existing Decoupled or MPF branch (`UpdateBranchForm`) | ❌ Every save fails with "Select a valid choice": the stored type is sent back in a hidden field and fails validation. Because the branch form and the repository-request formset are submitted together, users can't add repositories or act on requests on that branch at all. |
| Django admin for branches | ❌ These branches can't be edited, and the type filter no longer lists them |
| Migrations | A new `AlterField` migration would be needed and has to run through the `migrate_db` Jenkins job |
| Database, templates, MPF approval flow, REST API | No effect: they use the stored string, not the choice list |

**Conclusion:** change the form now. A model change is only safe once there are no Decoupled or MPF branches left and no open MPF requests, and the MPF approval code has been removed. That's a larger cleanup with schema and data changes, so it should be a separate ticket.

#### 5. Optional cleanup: `cmweb.request.js`

`getBranchName()` runs only in the New Branch pop-up. It shows or hides fields for the selected type and builds the "Requested name" preview. With `MPF` gone from the dropdown, its MPF parts can never run:

| Lines | Code | Action |
| --- | --- | --- |
| 50-54 | `if (type == 'MPF')`: shows `notes`, hides manifest, makes android/platform required | Remove (can no longer run) |
| 55-59 | `else`: hides `notes`, makes android/platform not required | Keep only the line that hides `notes` |
| 108-122 | `else if (type == 'MPF')`: builds `<android>-<platform>-urgent` | Remove the whole block |

- **Size:** 25 lines removed and 2 added. Nothing changes for users.
- **Unchanged types:** Development, ODM, Release, Volatile and Feature show the same fields and build the same names.
- **Why the `notes` line stays:** `notes` is still a field in `NewBranchForm`, so this line is what keeps it hidden.
- **Optional extra step:** `notes` is only used by MPF and isn't shown on any page. It could also be removed from `NewBranchForm`'s fields, and then the JS line can go too. The database column stays, because existing MPF branches have notes stored.
- **`DECOUPLED`:** it has no JS of its own, so nothing needs removing for it.

#### 6. To check on prod before shipping

1. **Existing branches of these types.** This doesn't block this change; it shows how big a later model cleanup would be:

   ```python
   from request.models import Branch
   Branch.objects.filter(type__in=['DECOUPLED', 'MPF']).values_list('type', 'name', 'status')
   ```

2. **MPF branch targets.** `BranchRequestForm.clean()` can reject a request with *"Project belongs to MPF target. Please create request in MPF branch request."* After this change, users can't create an MPF branch, so that message would point them at something they can't do. It only fires if `/admin/request/mpfbranchtargets/` has rows.
   - **Empty:** nothing to do.
   - **Has rows:** please confirm whether those targets are retired too. If they are, delete the rows. If they're still in use, MPF is still in use and this ticket needs another look.

#### 7. Testing plan

- [ ] Run `manage.py test request --keepdb`. No existing test refers to `DECOUPLED` or `MPF`.
- [ ] Add tests: `NewBranchForm` choices contain neither `MPF` nor `DECOUPLED`, and a form submitted with `type='MPF'` is invalid.
- [ ] Open New Branch locally and confirm the dropdown shows only Development, Release, Volatile, Feature and ODM.
- [ ] Open an existing MPF or Decoupled branch page and confirm it still saves.
- [ ] If the JS is changed:
  - run `make static` and hard-refresh;
  - pick each type and check the fields shown and the requested name;
  - switch between types and confirm `notes` never appears;
  - check the browser console for errors.
- [ ] Run `make kwalitee` (80-column limit, docstrings).

#### 8. Deployment

- **Code:** an ordinary `cmweb-app` change.
- **Database:** no migration, so no `migrate_db` run.
- **Scripts:** no `cmweb-scripts` change.
- **JS:** if it's changed, `make static` rebuilds the compressed assets during the normal deploy.

#### 9. Follow-up (separate ticket, if MPF is retired completely)

- [ ] Move or remove the remaining `DECOUPLED` and `MPF` branches.
- [ ] Remove the MPF approval flow: the `arch_state`/`swp_state` handling, the MPF parts of the templates, and the `SWProductOwner` and `MPFBranchTargets` models.
- [ ] Remove the two choices from `Branch.TYPE_CHOICES`, with a migration run through `migrate_db`.
