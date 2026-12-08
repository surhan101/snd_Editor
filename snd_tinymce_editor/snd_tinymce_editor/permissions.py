import frappe


def get_current_user_departments(user=None):
	"""Return active Sanad Department names linked to the given user (MariaDB & PostgreSQL safe)."""
	if not user:
		user = frappe.session.user

	if user in ("Administrator", "Guest"):
		return []

	dept_names = set()

	# 1. Explicit membership in Sanad Department User child table
	sdu = frappe.qb.DocType("Sanad Department User")
	member_depts = (
		frappe.qb.from_(sdu)
		.select(sdu.parent)
		.distinct()
		.where((sdu.user == user) & (sdu.parenttype == "Sanad Department"))
		.run(as_dict=True)
	)
	for d in member_depts:
		if d.parent:
			dept_names.add(d.parent)

	# 2. Department manager assignment
	manager_depts = frappe.db.get_all(
		"Sanad Department",
		filters={"manager": user, "is_active": 1},
		pluck="name",
	)
	for d in manager_depts:
		dept_names.add(d)

	# 3. Auto-link via Employee.department if HR/Employee DocType exists
	if frappe.db.exists("DocType", "Employee"):
		emp = frappe.qb.DocType("Employee")
		sd = frappe.qb.DocType("Sanad Department")
		employee_depts = (
			frappe.qb.from_(emp)
			.left_join(sd)
			.on(
				((sd.department_link == emp.department) | (sd.department_name == emp.department))
				& (sd.is_active == 1)
			)
			.select(emp.department, sd.name.as_("sanad_dept"))
			.where((emp.user_id == user) & (emp.status == "Active"))
			.run(as_dict=True)
		)
		for ed in employee_depts:
			if ed.sanad_dept:
				dept_names.add(ed.sanad_dept)
			elif ed.department and frappe.db.exists("Sanad Department", {"name": ed.department, "is_active": 1}):
				dept_names.add(ed.department)

	return list(dept_names)


def is_user_system_admin(user=None):
	"""Return True if user is Administrator or holds System Manager role."""
	if not user:
		user = frappe.session.user

	if user == "Administrator":
		return True

	return "System Manager" in frappe.get_roles(user)


def is_user_template_manager(user=None):
	"""Return True if user is Administrator, System Manager, or Sanad Template Manager."""
	if not user:
		user = frappe.session.user

	if is_user_system_admin(user):
		return True

	return "Sanad Template Manager" in frappe.get_roles(user)


def get_template_permission_query_conditions(user=None):
	"""Restrict Sanad Document Template list/REST queries by user's departments."""
	if not user:
		user = frappe.session.user

	if is_user_template_manager(user):
		return ""

	user_depts = get_current_user_departments(user)
	if not user_depts:
		return "(`tabSanad Document Template`.`is_public` = 1)"

	escaped_depts = ", ".join(frappe.db.escape(d) for d in user_depts)
	return (
		"(`tabSanad Document Template`.`is_public` = 1 "
		f"OR `tabSanad Document Template`.`department` IN ({escaped_depts}) "
		"OR EXISTS ("
		"SELECT 1 FROM `tabSanad Template Department` std "
		"WHERE std.`parent` = `tabSanad Document Template`.`name` "
		"AND std.`parenttype` = 'Sanad Document Template' "
		f"AND std.`department` IN ({escaped_depts})"
		"))"
	)


def has_template_permission(doc, ptype="read", user=None):
	"""Enforce department isolation and write protection on Sanad Document Template."""
	if not user:
		user = frappe.session.user

	if is_user_template_manager(user):
		return True

	if ptype in ("create", "write", "delete", "submit", "cancel", "amend", "share"):
		return False

	if getattr(doc, "is_public", 0):
		return True

	user_depts = set(get_current_user_departments(user))
	if not user_depts:
		return False

	if getattr(doc, "department", None) in user_depts:
		return True

	allowed = [row.department for row in (getattr(doc, "allowed_departments", None) or []) if row.department]
	return any(d in user_depts for d in allowed)


def get_usage_log_permission_query_conditions(user=None):
	"""Restrict Sanad Template Usage Log queries to own logs for non-managers."""
	if not user:
		user = frappe.session.user

	if is_user_template_manager(user):
		return ""

	return f"(`tabSanad Template Usage Log`.`user` = {frappe.db.escape(user)})"


def has_usage_log_permission(doc, ptype="read", user=None):
	"""Restrict usage log document access to managers or the acting user."""
	if not user:
		user = frappe.session.user

	if is_user_template_manager(user):
		return True

	if ptype in ("create", "write", "delete", "share"):
		return False

	return getattr(doc, "user", None) == user
