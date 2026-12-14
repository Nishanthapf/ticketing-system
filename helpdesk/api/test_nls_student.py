import frappe
from frappe.tests import IntegrationTestCase

from helpdesk.api.nls_student import (
	ADMISSION_TICKET_TYPES,
	FACULTY_ONLY_TYPE,
	FACULTY_TICKET_TYPES,
	_get_student_master_context,
	get_in_campus_students,
	get_student_current_term_courses,
	get_ticket_types,
	get_transport_context,
	normalize_contact_number,
	sync_transcript_status_to_ticket,
)
from helpdesk.test_utils import (
	create_user,
	make_ticket,
	make_ticket_type,
	make_user_with_roles,
)

USER_EMAIL = "nls-student-ctx-test@example.com"


class TestStudentMasterContext(IntegrationTestCase):
	def setUp(self):
		self.programme = frappe.db.get_value("Programme", {}, "name")
		if not self.programme:
			self.skipTest("No Programme on this site")
		# db_insert: a bare fixture row; the Student Master controller needs
		# admission data this test does not care about
		self.student = frappe.get_doc(
			{
				"doctype": "Student Master",
				"first_name": "Ctx Test Student",
				"email": USER_EMAIL,
				"programme_of_study": self.programme,
				"phone": "8861314449",
				"is_hosteller": 1,
				"registration_id": "CTX-TEST-01",
			}
		)
		self.student.set_new_name()
		self.student.db_insert()
		create_user(USER_EMAIL)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def make_enrollment(self, courses):
		enrollment = frappe.get_doc(
			{
				"doctype": "Student Enrollment",
				"student": self.student.name,
				"status": "Enrolled",
				"enrolled_courses": [{"course": c, "status": st} for c, st in courses],
			}
		)
		enrollment.set_new_name()
		enrollment.db_insert()
		for row in enrollment.enrolled_courses:
			row.parent, row.parenttype, row.parentfield = enrollment.name, "Student Enrollment", "enrolled_courses"
			row.set_new_name()
			row.db_insert()

	def test_condonation_courses_prefer_ongoing_term(self):
		self.make_enrollment(
			[("CTX-OLD", "Completed"), ("CTX-NOW", "Ongoing"), ("CTX-DROP", "Dropped")]
		)
		frappe.set_user(USER_EMAIL)
		self.assertEqual([o["value"] for o in get_student_current_term_courses()], ["CTX-NOW"])

	def test_condonation_courses_without_ongoing_skip_dropped(self):
		self.make_enrollment([("CTX-OLD", "Completed"), ("CTX-DROP", "Withdrawn")])
		frappe.set_user(USER_EMAIL)
		self.assertEqual([o["value"] for o in get_student_current_term_courses()], ["CTX-OLD"])

	def test_roommates_exclude_self_and_need_student_or_agent(self):
		frappe.set_user(USER_EMAIL)
		labels = [o["value"] for o in get_in_campus_students()]
		self.assertNotIn("Ctx Test Student (CTX-TEST-01)", labels)

		create_user("ctx-not-a-student@example.com")
		frappe.set_user("ctx-not-a-student@example.com")
		self.assertEqual(get_in_campus_students(), [])

		frappe.set_user("Administrator")
		labels = [o["value"] for o in get_in_campus_students()]
		self.assertIn("Ctx Test Student (CTX-TEST-01)", labels)

	def test_programme_comes_from_programme_of_study(self):
		ctx = _get_student_master_context(USER_EMAIL)
		self.assertEqual(ctx["custom_programme"], self.programme)
		self.assertEqual(ctx["custom_student_name"], "Ctx Test Student")

	def test_contact_number_gets_country_code(self):
		ctx = _get_student_master_context(USER_EMAIL)
		self.assertEqual(ctx["custom_contact_number"], "+91-8861314449")


class TestNormalizeContactNumber(IntegrationTestCase):
	def test_formats(self):
		for value in ("8861314449", "91-8861314449", "+91-8861314449", "+918861314449", "08861314449"):
			self.assertEqual(normalize_contact_number(value), "+91-8861314449", value)
		self.assertEqual(normalize_contact_number("+44 7911 123456"), "+44-7911123456")

	def test_empty_or_invalid_gives_blank(self):
		for value in (None, "", "  ", "12345", "not a number"):
			self.assertEqual(normalize_contact_number(value), "", value)


class TestTicketContactNumber(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_ticket_saves_with_bare_contact_number(self):
		"""A bare 10-digit number used to fail with "Please select a country code"."""
		ticket = make_ticket(
			raised_by="Administrator",
			custom_contact_number="8861314449",
		)
		self.assertEqual(ticket.custom_contact_number, "+91-8861314449")


class TestTicketStatusAutomation(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_intimation_ticket_is_closed_on_insert(self):
		"""There is no "Closed" status category; the ticket used to stay Open."""
		if not frappe.db.exists("HD Ticket Type", "OOR Intimation"):
			self.skipTest("No OOR Intimation ticket type on this site")
		ticket = make_ticket(raised_by="Administrator", ticket_type="OOR Intimation")
		self.assertEqual(ticket.status, "Closed")
		self.assertEqual(ticket.status_category, "Resolved")

	def test_rejected_transcript_closes_ticket(self):
		ticket = make_ticket(raised_by="Administrator")
		sync_transcript_status_to_ticket(
			frappe._dict(
				helpdesk_ticket=ticket.name,
				status="Rejected",
				payment_status="",
				rejection_reason="test",
				fee_amount=0,
			)
		)
		self.assertEqual(
			frappe.db.get_value("HD Ticket", ticket.name, ["status", "status_category"]),
			("Closed", "Resolved"),
		)

	def test_delivered_transcript_resolves_ticket(self):
		ticket = make_ticket(raised_by="Administrator")
		sync_transcript_status_to_ticket(
			frappe._dict(
				helpdesk_ticket=ticket.name, status="Delivered", payment_status="Paid", fee_amount=0
			)
		)
		self.assertEqual(frappe.db.get_value("HD Ticket", ticket.name, "status"), "Resolved")


class TestTransportContext(IntegrationTestCase):
	def test_does_not_crash(self):
		"""frappe.db.get_value has no ignore_permissions argument: it raised TypeError."""
		ctx = get_transport_context()
		self.assertIn("custom_transport_requestor", ctx)


class TestTicketTypeVisibility(IntegrationTestCase):
	USER = "nls-ticket-type-visibility@example.com"

	def setUp(self):
		for ticket_type in ADMISSION_TICKET_TYPES | FACULTY_TICKET_TYPES | {"Academics"}:
			make_ticket_type(ticket_type)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def get_ticket_types_as(self, roles):
		make_user_with_roles(self.USER, roles)
		frappe.set_user(self.USER)
		return {t["value"] for t in get_ticket_types()}

	def test_student_does_not_see_admission_or_travel_types(self):
		types = self.get_ticket_types_as(["slcm_Student"])
		self.assertFalse(types & ADMISSION_TICKET_TYPES)
		self.assertNotIn(FACULTY_ONLY_TYPE, types)
		self.assertTrue({"Academics", "IT", "Facilities"} <= types)

	def test_enrolled_student_with_applicant_role_gets_student_types(self):
		types = self.get_ticket_types_as(["slcm_Student", "Applicant"])
		self.assertFalse(types & ADMISSION_TICKET_TYPES)
		self.assertIn("Academics", types)

	def test_faculty_sees_only_travel_it_and_facilities(self):
		types = self.get_ticket_types_as(["slcm_Faculty"])
		self.assertEqual(types, FACULTY_TICKET_TYPES)
