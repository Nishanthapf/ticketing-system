# Student ticket pre-fill

When a student opens **New Ticket** in the helpdesk (also inside the Student Portal),
the requester fields are filled from their Student Master by
`helpdesk.api.nls_student.get_student_context` and are read-only.

| Ticket field | Source |
|---|---|
| Student Name | Student Master `first_name` (the "Full Name" field) |
| Student ID | `registration_id`, else the Student Master name |
| Programme | Latest *Enrolled* Student Enrollment's `program`, else Student Master `programme_of_study` (same as the Student Portal header, via `slcm.slcm.utils.exam_schedule.get_student_programme`) |
| Year | `current_year` |
| Section / Term | `current_term` |
| Contact Number | `phone` |
| Hostel / Room No | `hostel` → Hostel name, `hostel_room` → Room number |

The student is found by Student Master `user`, then `email`, then `official_email_id`.
Tickets created without a browser session (inbound email) use the same lookup through
`resolve_programme_context` in `HD Ticket` routing.

Student Master has no `programme`, `middle_name` or `last_name` fields; old sites keep
stale columns with those names. Do not read them.

Test: `helpdesk/api/test_nls_student.py`.
