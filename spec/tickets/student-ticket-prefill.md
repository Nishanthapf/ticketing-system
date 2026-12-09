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
| Contact Number | `phone`, with a country code added (see below) |
| Hostel / Room No | `hostel` → Hostel name, `hostel_room` → Room number |

The student is found by Student Master `user`, then `email`, then `official_email_id`.
Tickets created without a browser session (inbound email) use the same lookup through
`resolve_programme_context` in `HD Ticket` routing.

Student Master has no `programme`, `middle_name` or `last_name` fields; old sites keep
stale columns with those names. Do not read them.

## Contact number format

`custom_contact_number` is a Phone field, and Frappe rejects a number without a
country code ("Please select a country code for field Contact Number"). Student,
Faculty and applicant records store bare numbers such as `8861314449`, so
`normalize_contact_number` turns them into `+91-8861314449` (numbers without a
code are read as Indian). This runs in every pre-fill source and again in
`HD Ticket.before_validate`, so tickets from any client or older form save too.
A value that is not a valid phone number becomes blank: the field is read-only,
so the requester could not fix it and the ticket would never save.

Test: `helpdesk/api/test_nls_student.py`.

## Form option lists

| Field | Endpoint | Rule |
|---|---|---|
| Attendance Condonation → Course | `get_student_current_term_courses` | Courses of the student's latest *Enrolled* Student Enrollment with row status **Ongoing**; with none Ongoing, every row except Withdrawn / Dropped. (One enrollment holds the courses of every year, so without the Ongoing filter past years' courses showed.) |
| Roommate 1 / 2 | `get_in_campus_students` | Every hosteller (`is_hosteller = 1`) as "Full Name (Registration ID)", minus the caller. Only students and helpdesk agents get the list; anyone else gets `[]`. |
| Travel & Transportation → Requestor | `get_transport_context` | Faculty (`user_id`, then `email`), else the User's full name and email. |
