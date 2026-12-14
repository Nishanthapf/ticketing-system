import frappe
from frappe.tests import IntegrationTestCase

from helpdesk.patches.remove_default_ticket_types import remove_ticket_type
from helpdesk.test_utils import make_ticket, make_ticket_type

TICKET_TYPE = "_Test Removed Ticket Type"


class TestRemoveDefaultTicketTypes(IntegrationTestCase):
	def setUp(self):
		make_ticket_type(TICKET_TYPE)

	def tearDown(self):
		frappe.db.rollback()

	def test_unused_type_is_deleted(self):
		remove_ticket_type(TICKET_TYPE)
		self.assertFalse(frappe.db.exists("HD Ticket Type", TICKET_TYPE))

	def test_type_with_tickets_is_disabled(self):
		make_ticket(raised_by="Administrator", ticket_type=TICKET_TYPE)
		remove_ticket_type(TICKET_TYPE)
		self.assertEqual(frappe.db.get_value("HD Ticket Type", TICKET_TYPE, "disabled"), 1)
