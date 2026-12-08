import frappe
from frappe.utils import cint


def boot_session(bootinfo):
	if frappe.session.get("user") in ("Guest", None):
		return bootinfo

	try:
		singles = frappe.db.get_singles_dict("SND Editor Settings")
		if not singles:
			return bootinfo

		sanad_editor_items = (
			frappe.get_all(
				"Sanad Editor items",
				fields=["editor_doctype", "editor_name", "disabled"],
			)
			if frappe.db.exists("DocType", "Sanad Editor items")
			else []
		)

		bootinfo.update(
			{
				"tinymce_editor_config": {
					"toolbar": singles.get("toolbar"),
					"plugins": singles.get("plugins"),
					"menubar": singles.get("menubar"),
					"apply_on_all_default_editors": cint(singles.get("apply_on_all_default_editors")),
					"editor_preset": singles.get("editor_preset") or "Professional V2.3",
					"freeze_on_workflow_states": cint(singles.get("freeze_on_workflow_states", 1)),
					"allow_smart_vars_for_template_managers": cint(
						singles.get("allow_smart_vars_for_template_managers", 0)
					),
					"fields": sanad_editor_items,
				}
			}
		)
	except Exception:
		pass

	return bootinfo
