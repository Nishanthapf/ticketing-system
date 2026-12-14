import frappe

# Upstream Helpdesk defaults that NLS does not use
REMOVED_TICKET_TYPES = ["Bug", "Question", "Incident"]


def execute():
	for ticket_type in REMOVED_TICKET_TYPES:
		if not frappe.db.exists("HD Ticket Type", ticket_type):
			continue
		remove_ticket_type(ticket_type)


def remove_ticket_type(ticket_type: str):
	"""Delete the ticket type, or disable it when tickets or other records still link to it."""
	if frappe.db.exists("HD Ticket", {"ticket_type": ticket_type}):
		disable_ticket_type(ticket_type)
		return

	try:
		frappe.delete_doc("HD Ticket Type", ticket_type, ignore_permissions=True)
	except frappe.LinkExistsError:
		frappe.clear_last_message()
		disable_ticket_type(ticket_type)


def disable_ticket_type(ticket_type: str):
	frappe.db.set_value("HD Ticket Type", ticket_type, "disabled", 1)
