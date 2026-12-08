import frappe
from frappe import _
from frappe.query_builder import Case, Order, functions as fn


def execute(filters=None):
	columns = get_columns()
	data, chart, report_summary = get_data(filters or {})
	return columns, data, None, chart, report_summary


def get_columns():
	return [
		{
			"label": _("اسم النموذج"),
			"fieldname": "template_name",
			"fieldtype": "Link",
			"options": "Sanad Document Template",
			"width": 240,
		},
		{
			"label": _("التصنيف"),
			"fieldname": "category",
			"fieldtype": "Data",
			"width": 140,
		},
		{
			"label": _("الإدارة / الدائرة"),
			"fieldname": "department",
			"fieldtype": "Link",
			"options": "Sanad Department",
			"width": 200,
		},
		{
			"label": _("نطاق النموذج"),
			"fieldname": "scope",
			"fieldtype": "Data",
			"width": 110,
		},
		{
			"label": _("مرات الاستخدام"),
			"fieldname": "total_usage",
			"fieldtype": "Int",
			"width": 130,
		},
		{
			"label": _("المستخدمون الفريدون"),
			"fieldname": "unique_users",
			"fieldtype": "Int",
			"width": 140,
		},
		{
			"label": _("آخر مستخدم"),
			"fieldname": "last_user",
			"fieldtype": "Data",
			"width": 160,
		},
		{
			"label": _("آخر تاريخ استخدام"),
			"fieldname": "last_used",
			"fieldtype": "Datetime",
			"width": 160,
		},
		{
			"label": _("أكثر مستند مرتبط"),
			"fieldname": "top_doctype",
			"fieldtype": "Data",
			"width": 150,
		},
	]


def get_data(filters):
	log = frappe.qb.DocType("Sanad Template Usage Log")

	total_usage_col = fn.Count(log.name).as_("total_usage")
	last_used_col = fn.Max(log.usage_timestamp).as_("last_used")
	scope_expr = Case().when(log.is_public == 1, "عام (الجميع)").else_("خاص بالإدارة").as_("scope")

	query = (
		frappe.qb.from_(log)
		.select(
			log.template.as_("template_name"),
			log.category,
			fn.Coalesce(log.department, "عام لجميع الإدارات").as_("department"),
			scope_expr,
			total_usage_col,
			fn.Count(log.user).distinct().as_("unique_users"),
			fn.Max(log.user_fullname).as_("last_user"),
			last_used_col,
			fn.Coalesce(fn.Max(log.target_doctype), "غير محدد").as_("top_doctype"),
		)
		.groupby(log.template, log.category, log.department, log.is_public)
		.orderby(total_usage_col, order=Order.desc)
		.orderby(last_used_col, order=Order.desc)
	)

	if filters.get("from_date"):
		query = query.where(log.usage_timestamp >= f"{filters.get('from_date')} 00:00:00")

	if filters.get("to_date"):
		query = query.where(log.usage_timestamp <= f"{filters.get('to_date')} 23:59:59.999999")

	if filters.get("department"):
		query = query.where(log.department == filters.get("department"))

	if filters.get("template"):
		query = query.where(log.template == filters.get("template"))

	if filters.get("category"):
		query = query.where(log.category == filters.get("category"))

	if filters.get("user"):
		query = query.where(log.user == filters.get("user"))

	data = query.run(as_dict=True)

	total_usages = sum(d.get("total_usage", 0) for d in data)
	dept_usage = {}
	top_template = data[0].get("template_name") if data else _("لا يوجد بعد")

	for d in data:
		dept = d.get("department") or _("عام")
		dept_usage[dept] = dept_usage.get(dept, 0) + d.get("total_usage", 0)

	chart_labels = list(dept_usage.keys())[:7]
	chart_values = [dept_usage[k] for k in chart_labels]

	chart = (
		{
			"data": {
				"labels": chart_labels,
				"datasets": [{"name": _("مرات الاستخدام"), "values": chart_values}],
			},
			"type": "bar",
			"colors": ["#0f4c81", "#2563eb", "#10b981", "#f59e0b", "#8b5cf6"],
		}
		if chart_labels
		else None
	)

	top_dept = max(dept_usage, key=dept_usage.get) if dept_usage else _("لا يوجد")
	report_summary = [
		{
			"value": total_usages,
			"label": _("إجمالي استخدامات النماذج"),
			"datatype": "Int",
			"indicator": "Blue",
		},
		{
			"value": len(data),
			"label": _("عدد النماذج المفعلة المستخدمة"),
			"datatype": "Int",
			"indicator": "Green",
		},
		{
			"value": top_dept,
			"label": _("أكثر الإدارات استخداماً"),
			"datatype": "Data",
			"indicator": "Purple",
		},
		{
			"value": top_template,
			"label": _("النموذج الأكثر طلباً"),
			"datatype": "Data",
			"indicator": "Orange",
		},
	]

	return data, chart, report_summary
