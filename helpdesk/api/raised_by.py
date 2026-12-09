"""
Who raised a ticket — Student, Applicant, Faculty, Staff, AAD, ... — and the
requester's Name / ID for that label.

The label comes from HD Settings > Ticket Settings > Raised By Label
(raised_by_role_map): the first row whose role the user holds wins. Each
HD Raised By Label names a data_source that decides where Name / ID are read
from, so admins can add labels without code changes.
"""

from email.utils import parseaddr

import frappe

from helpdesk.api.nls_student import (
	NLSAT_INTERNATIONAL_TICKET_TYPE,
	NLSAT_TICKET_TYPES,
	_get_applicant_context,
	_get_nlsat_application,
	_get_nlsat_portal_ticket_type,
	_get_nlsat_ticket_type,
	_get_student_master_context,
	normalize_contact_number,
)

DATA_SOURCE_STUDENT_MASTER = "Student Master"
DATA_SOURCE_APPLICANT = "Applicant"
DATA_SOURCE_FACULTY = "Faculty"
DATA_SOURCE_USER = "User"

NLSAT_APPLICANT_LABEL = "NLSAT Applicant"
INTERNATIONAL_APPLICANT_LABEL = "International Applicant"
PACE_APPLICANT_LABEL = "PACE Applicant"

# Domestic and international NLSAT applicants hold the same role, so the role
# map can only pick the domestic label; it is swapped for its international
# counterpart when the applicant is a foreign national.
INTERNATIONAL_LABELS = {NLSAT_APPLICANT_LABEL: INTERNATIONAL_APPLICANT_LABEL}

# Default labels and role mapping seeded on install (create-if-missing). Row
# order is precedence: an enrolled student who still holds an applicant role
# is shown as a Student.
DEFAULT_LABELS = {
	"Student": DATA_SOURCE_STUDENT_MASTER,
	"Applicant": DATA_SOURCE_APPLICANT,
	NLSAT_APPLICANT_LABEL: DATA_SOURCE_APPLICANT,
	INTERNATIONAL_APPLICANT_LABEL: DATA_SOURCE_APPLICANT,
	PACE_APPLICANT_LABEL: DATA_SOURCE_APPLICANT,
	"Faculty": DATA_SOURCE_FACULTY,
	"Staff": DATA_SOURCE_FACULTY,
	"AAD": DATA_SOURCE_FACULTY,
}
DEFAULT_ROLE_MAP = [
	("slcm_Student", "Student"),
	("Student", "Student"),
	("Applicant", NLSAT_APPLICANT_LABEL),
	("PACE Applicant", PACE_APPLICANT_LABEL),
	("slcm_Faculty", "Faculty"),
	("Guest Faculty", "Faculty"),
	("AAD", "AAD"),
	("AAD Staff", "AAD"),
	("Staff", "Staff"),
]

FACULTY_FIELDS = ["faculty_id", "name", "first_name", "last_name", "phone"]


@frappe.whitelist()
def get_my_raised_by_context() -> dict:
	"""Raised By label and requester details for the session user (portal form pre-fill)."""
	user = frappe.session.user
	if not user or user == "Guest":
		return {}
	return get_raised_by_context(user)


def get_raised_by_context(identifier: str, ticket_type: str | None = None) -> dict:
	"""
	{"raised_by_label", "custom_student_name", "custom_student_id", ...} for a
	user name or email. Empty dict when no mapped role matches. Any extra
	custom_* fields the data source provides (programme, contact number, ...)
	are passed through so callers can pre-fill them too.

	`ticket_type` is the ticket's type, when there is one; it tells domestic
	and international NLSAT applicants apart if their application doesn't.
	"""
	user = resolve_user(identifier)
	if not user:
		return {}

	roles = frappe.get_roles(user)
	label = get_raised_by_label(roles)
	if not label:
		return {}

	data_source = frappe.get_cached_value("HD Raised By Label", label, "data_source")
	ctx = get_source_context(data_source, user, roles) or get_user_context(user)
	ctx["raised_by_label"] = get_international_label(label, user, ticket_type)
	return ctx


def get_international_label(label: str, user: str, ticket_type: str | None) -> str:
	"""`label`'s international counterpart for foreign-national NLSAT applicants, else `label`."""
	international_label = INTERNATIONAL_LABELS.get(label)
	if not international_label:
		return label
	if not frappe.get_cached_value("HD Raised By Label", international_label, "enabled"):
		return label
	if get_nlsat_ticket_type(user, ticket_type) != NLSAT_INTERNATIONAL_TICKET_TYPE:
		return label
	return international_label


def get_nlsat_ticket_type(user: str, ticket_type: str | None) -> str | None:
	"""
	NLSAT / NLSAT International for an applicant: their application's
	foriegn_national (the recorded fact) wins, then the ticket's own NLSAT
	ticket type, then the portal they logged in through.
	"""
	from_application = _get_nlsat_ticket_type(_get_nlsat_application(user))
	if from_application:
		return from_application
	if ticket_type in NLSAT_TICKET_TYPES:
		return ticket_type
	return _get_nlsat_portal_ticket_type()


def get_raised_by_label(roles: list) -> str | None:
	"""First enabled label in the HD Settings role map whose role is in `roles`."""
	role_map = frappe.get_cached_doc("HD Settings").get("raised_by_role_map") or []
	for row in role_map:
		if row.role not in roles:
			continue
		if frappe.get_cached_value("HD Raised By Label", row.label, "enabled"):
			return row.label
	return None


def resolve_user(identifier: str) -> str | None:
	"""User name for a user name or email (tickets store raised_by as an email)."""
	# Inbound email can set raised_by as "Name <email>"
	identifier = parseaddr(identifier or "")[1] or identifier
	if not identifier or identifier == "Guest":
		return None
	if frappe.db.exists("User", identifier):
		return identifier
	return frappe.db.get_value("User", {"email": identifier}, "name")


def get_source_context(data_source: str, user: str, roles: list) -> dict:
	"""Requester details from the label's data source; {} when no record is found."""
	if data_source == DATA_SOURCE_STUDENT_MASTER:
		return _get_student_master_context(user)
	if data_source == DATA_SOURCE_APPLICANT:
		ctx = _get_applicant_context(user, roles)
		# nlsat_ticket_type alone means no application record was found
		return ctx if ctx.get("custom_student_id") else {}
	if data_source == DATA_SOURCE_FACULTY:
		return get_faculty_context(user)
	return {}


def get_faculty_context(user: str) -> dict:
	"""Name / Faculty ID from the Faculty doctype (also holds Staff and AAD users)."""
	faculty = None
	for field in ("user_id", "email", "official_email_id"):
		faculty = frappe.db.get_value("Faculty", {field: user}, FACULTY_FIELDS, as_dict=True)
		if faculty:
			break
	if not faculty:
		return {}

	return {
		"custom_student_name": " ".join(p for p in (faculty.first_name, faculty.last_name) if p),
		"custom_student_id": faculty.faculty_id or faculty.name,
		"custom_contact_number": normalize_contact_number(faculty.phone),
	}


def get_user_context(user: str) -> dict:
	"""Fallback for labels with no source record: the User's full name and email."""
	user_doc = frappe.db.get_value("User", user, ["full_name", "email"], as_dict=True)
	if not user_doc:
		return {}
	return {
		"custom_student_name": user_doc.full_name or "",
		"custom_student_id": user_doc.email or user,
	}
