import frappe


def execute():
	"""Ensure Sanad Template Manager role exists before DocType permission sync."""
	if not frappe.db.exists("Role", "Sanad Template Manager"):
		role = frappe.get_doc(
			{
				"doctype": "Role",
				"role_name": "Sanad Template Manager",
				"desk_access": 1,
			}
		)
		role.insert(ignore_permissions=True)
		frappe.db.commit()
