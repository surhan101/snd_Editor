import frappe
from frappe import _
from frappe.utils import cint

from snd_tinymce_editor.snd_tinymce_editor.permissions import (
	get_current_user_departments,
	has_template_permission,
	is_user_system_admin,
	is_user_template_manager,
)


def _can_user_access_smart_vars(user=None):
	"""Return True if user may insert/fetch Jinja smart variables."""
	if is_user_system_admin(user):
		return True

	if is_user_template_manager(user):
		allow_for_mgr = frappe.db.get_single_value(
			"SND Editor Settings", "allow_smart_vars_for_template_managers"
		)
		return bool(cint(allow_for_mgr))

	return False


@frappe.whitelist()
def get_user_template_permissions():
	"""Return current user template permissions and available departments."""
	user = frappe.session.user
	is_admin = is_user_template_manager(user)
	user_depts = get_current_user_departments(user)

	dept_filters = {"is_active": 1}
	if not is_admin and user_depts:
		dept_filters["name"] = ["in", user_depts]
	elif not is_admin:
		all_departments = []
		return {
			"user": user,
			"is_admin_or_manager": False,
			"can_use_smart_vars": _can_user_access_smart_vars(user),
			"user_departments": [],
			"all_departments": all_departments,
		}

	all_departments = frappe.get_all(
		"Sanad Department",
		filters=dept_filters,
		fields=["name", "department_name", "code"],
		order_by="department_name asc",
	)

	return {
		"user": user,
		"is_admin_or_manager": is_admin,
		"can_use_smart_vars": _can_user_access_smart_vars(user),
		"user_departments": user_depts,
		"all_departments": all_departments,
	}


@frappe.whitelist()
def get_templates(target_doctype=None, category=None, department=None, only_public=0):
	"""Fetch active templates filtered strictly by user's department permissions."""
	user = frappe.session.user
	is_admin = is_user_template_manager(user)
	user_depts = set(get_current_user_departments(user))

	filters = {"is_active": 1}
	if category:
		filters["category"] = category
	if cint(only_public):
		filters["is_public"] = 1

	raw_templates = frappe.get_all(
		"Sanad Document Template",
		filters=filters,
		fields=[
			"name",
			"template_name",
			"category",
			"target_doctype",
			"is_public",
			"department",
			"description",
			"template_content",
			"usage_count",
		],
		order_by="is_public desc, usage_count desc, template_name asc",
	)

	template_allowed_depts = {}
	allowed_records = frappe.get_all(
		"Sanad Template Department",
		fields=["parent", "department"],
	)
	for r in allowed_records:
		if r.parent and r.department:
			template_allowed_depts.setdefault(r.parent, []).append(r.department)

	filtered_templates = []
	for t in raw_templates:
		if target_doctype and t.target_doctype and t.target_doctype != target_doctype:
			continue

		is_pub = bool(t.is_public)
		allowed_for_t = template_allowed_depts.get(t.name, [])

		if is_admin:
			if department and t.department != department and department not in allowed_for_t and not is_pub:
				continue
			filtered_templates.append(t)
		else:
			if not is_pub:
				has_access = (t.department in user_depts) or any(d in user_depts for d in allowed_for_t)
				if not has_access:
					continue
			if department and not is_pub and t.department != department and department not in allowed_for_t:
				continue
			filtered_templates.append(t)

	for t in filtered_templates:
		t["allowed_depts"] = template_allowed_depts.get(t.name, [])
		t["department_label"] = t.department or (_("عام لجميع الإدارات") if t.is_public else _("غير محدد"))

	return filtered_templates


@frappe.whitelist()
def log_template_usage(template_name, target_doctype=None, target_docname=None):
	"""Log authorized template usage in Sanad Template Usage Log and increment counter."""
	if not template_name or not frappe.db.exists("Sanad Document Template", template_name):
		return {"success": False, "message": "Template does not exist"}

	tpl = frappe.get_doc("Sanad Document Template", template_name)
	user = frappe.session.user
	if not has_template_permission(tpl, "read", user):
		frappe.throw(_("You are not permitted to access this template."), frappe.PermissionError)

	user_fullname = frappe.utils.get_fullname(user)
	user_depts = get_current_user_departments(user)
	department = tpl.department or (user_depts[0] if user_depts else None)

	try:
		log_doc = frappe.get_doc(
			{
				"doctype": "Sanad Template Usage Log",
				"template": tpl.name,
				"template_name": tpl.template_name,
				"category": tpl.category,
				"is_public": tpl.is_public,
				"department": department,
				"user": user,
				"user_fullname": user_fullname,
				"target_doctype": target_doctype,
				"target_docname": target_docname,
				"usage_timestamp": frappe.utils.now_datetime(),
			}
		)
		log_doc.flags.ignore_permissions = True
		log_doc.insert()

		tpl.db_set("usage_count", (tpl.usage_count or 0) + 1, update_modified=False)
		return {"success": True, "log_id": log_doc.name}
	except Exception as e:
		frappe.log_error(f"Error logging template usage: {str(e)}", "Sanad Template Usage Log")
		return {"success": False, "error": str(e)}


@frappe.whitelist()
def get_doctype_fields(target_doctype):
	"""Return mergeable Jinja field tokens for authorized users and DocTypes."""
	if not target_doctype or not frappe.db.exists("DocType", target_doctype):
		return []

	if not _can_user_access_smart_vars():
		frappe.throw(_("Not permitted to access document fields for smart variables."), frappe.PermissionError)

	if not frappe.has_permission(target_doctype, "read"):
		frappe.throw(_("Insufficient permission to read {0}.").format(target_doctype), frappe.PermissionError)

	meta = frappe.get_meta(target_doctype)
	excluded_fieldtypes = {
		"Section Break",
		"Column Break",
		"Tab Break",
		"HTML",
		"Fold",
		"Heading",
		"Password",
	}

	fields = [
		{"label": _("Document ID (رقم القيد/المستند)"), "value": "{{ doc.name }}"},
		{"label": _("Creation Date (تاريخ الإنشاء)"), "value": "{{ doc.creation }}"},
		{"label": _("Owner / User (المستخدم المنشئ)"), "value": "{{ doc.owner }}"},
		{
			"label": _("Current User Full Name"),
			"value": "{{ frappe.session.user_fullname or frappe.session.user }}",
		},
		{"label": _("Today's Date (تاريخ اليوم)"), "value": "{{ frappe.utils.today() }}"},
	]

	for df in meta.fields:
		if df.fieldtype not in excluded_fieldtypes and df.fieldname:
			label = f"{df.label or df.fieldname} ({{{{ doc.{df.fieldname} }}}})"
			fields.append({"label": label, "value": f"{{{{ doc.{df.fieldname} }}}}"})

	return fields


@frappe.whitelist()
def get_quick_snippets(target_doctype=None, category=None):
	"""Fetch active snippets from Sanad Document Snippet filtered by DocType and category."""
	filters = {"is_active": 1}
	if category:
		filters["category"] = category

	try:
		snippets = frappe.get_all(
			"Sanad Document Snippet",
			filters=filters,
			fields=["name", "snippet_name", "category", "target_doctype", "description", "snippet_content"],
			order_by="category asc, idx asc, creation asc",
		)

		if target_doctype:
			snippets = [s for s in snippets if not s.target_doctype or s.target_doctype == target_doctype]

		if snippets:
			return [
				{
					"title": s.snippet_name,
					"category": s.category or "عام",
					"description": s.description or "",
					"content": s.snippet_content,
				}
				for s in snippets
			]
	except Exception as e:
		frappe.log_error(f"Error fetching snippets: {str(e)}", "SND TinyMCE Snippets")

	return [
		{
			"title": "البسملة الرسمية (وسط)",
			"category": "مقدمات وافتتاحيات",
			"description": "البسملة بالخط العربي في المنتصف",
			"content": "<p style='text-align: center; font-size: 16pt; font-weight: bold; font-family: Cairo, Arial, sans-serif; margin-bottom: 25px;'>بِسْمِ اللَّـهِ الرَّحْمَـٰنِ الرَّحِيمِ</p>",
		},
		{
			"title": "افتتاحية توجيه خطاب رسمي",
			"category": "مقدمات وافتتاحيات",
			"description": "توجيه الخطاب للجهة مع التحية",
			"content": "<p style='font-size: 13pt; line-height: 1.8;'><strong>سعادة / ................................................................ المحترم</strong><br>السلام عليكم ورحمة الله وبركاته ،،، وبعد:</p>",
		},
		{
			"title": "خاتمة واعتماد رسمي",
			"category": "خواتم واعتمادات",
			"description": "خاتمة مع توقيع وختم",
			"content": "<p style='font-size: 13pt; line-height: 1.8; margin-top: 30px;'>وتقبلوا خالص التحية والتقدير ،،،</p><table style='width: 100%; margin-top: 40px; border: none;'><tr><td style='width: 50%; text-align: right;'><strong>الاسم والصفة:</strong> ..............................</td><td style='width: 50%; text-align: left;'><strong>التوقيع والختم:</strong> ..............................</td></tr></table>",
		},
	]
