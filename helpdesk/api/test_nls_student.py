import frappe
from frappe.tests import IntegrationTestCase

from helpdesk.api.nls_student import _get_student_master_context, normalize_contact_number
from helpdesk.test_utils import make_ticket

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
			}
		)
		self.student.set_new_name()
		self.student.db_insert()

	def tearDown(self):
		frappe.db.rollback()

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
