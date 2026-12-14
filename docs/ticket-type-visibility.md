# Ticket Type Visibility

Which ticket types a portal user can pick on the new-ticket form.

## Where

- `helpdesk/api/nls_student.py` → `get_ticket_types()`: the `url_method` of
  the `ticket_type` field in the **Default** HD Ticket Template.
- Form script **NLS Student Ticket Auto-populate**
  (`helpdesk/fixtures/hd_form_script.json`): faculty / student form
  behaviour.

Disabled ticket types are never offered.

## Rules (first match wins)

| User | Ticket types offered |
|---|---|
| `Applicant` / `PACE Applicant` (without `slcm_Student`) | Their admission types (NLSAT / NLSAT International / PACE) + Technical Issue |
| `slcm_Student` | All, except Travel & Transportation and the admission types (`ADMISSION_TICKET_TYPES`: PACE, NLSAT, NLSAT International, CLAT Admission) |
| `slcm_Faculty` | Only `FACULTY_TICKET_TYPES`: Travel & Transportation, IT, Facilities |
| Not System Manager | Stores Request is hidden (`SYSTEM_MANAGER_ONLY_TYPES`) |

An enrolled student who still holds the `Applicant` role gets the student
list, not the applicant list. This matches `is_nlsat_applicant()`.

`get_ticket_types()` only filters the dropdown. It does not validate the
ticket type when the ticket is saved.

## Faculty form

- No ticket type is preselected, because faculty have three to choose from.
- The Travel & Transportation requestor fields are still pre-filled.
- When faculty pick IT or Facilities, "Type of Issue" is narrowed to that
  type's issues, the same way as for students (`applyIssueOptionsFor`).
- The IT / Facilities fields (Hostel, Floor, Room No, and for Facilities the
  preferred visit date and time) are shown to faculty as they are to
  students.

## Removed ticket types

The upstream default types **Bug**, **Question** and **Incident** are not
used. The `remove_default_ticket_types` patch deletes them. If a ticket or
another record still links to one of them, the patch disables it instead.
`create_ootb_ticket_types` was removed from `after_install`, so new sites do
not get them.

## Tests

- `helpdesk/api/test_nls_student.py` → `TestTicketTypeVisibility`
- `helpdesk/patches/test_remove_default_ticket_types.py`

Helpers: `make_ticket_type`, `make_user_with_roles` in
`helpdesk/test_utils.py`.
