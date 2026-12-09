# Ticket status automation

HD Ticket Status categories are only **Open**, **Paused** and **Resolved**.
The statuses *Resolved* and *Closed* both belong to the Resolved category, so
code must pick a status **by name**, never "the first status of a category".
`helpdesk.api.nls_student._get_ticket_status(name)` does this: the status with
that name, else the first enabled Resolved-category status by `order`.

| When | Ticket becomes |
|---|---|
| An **OOR Intimation** or **Electric Appliance Declaration** ticket is created (`auto_close_intimation_ticket`, after_insert) | Closed |
| Its Transcript Request becomes **Generated** / **Delivered** (`sync_transcript_status_to_ticket`) | Resolved |
| Its Transcript Request becomes **Rejected** / **Cancelled** | Closed |

`status_category` is written together with `status`.

Before 2026-12-09 these looked up a non-existent "Closed" category: intimation
tickets stayed Open, Rejected/Cancelled transcripts left the ticket untouched,
and a Delivered transcript could close the ticket instead of resolving it.

Test: `helpdesk/api/test_nls_student.py` (`TestTicketStatusAutomation`).
