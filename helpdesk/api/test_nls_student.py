import frappe
from frappe.tests import IntegrationTestCase

from helpdesk.api.nls_student import _get_student_master_context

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
