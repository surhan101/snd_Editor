import re
import frappe
from frappe.query_builder import functions as fn
from pypika.terms import ExistsCriterion

COMMERCIAL_UNAVAILABLE_PLUGINS = {
	"powerpaste",
	"checklist",
	"casechange",
	"permanentpen",
	"formatpainter",
	"pageembed",
	"showcomments",
	"addcomment",
	"footnotes",
	"mergetags",
	"tinycomments",
	"tinydrive",
	"export",
	"a11ychecker",
	"advcode",
	"advtable",
	"autocorrect",
	"inlinecss",
	"markdown",
	"importword",
	"exportword",
	"exportpdf",
	"template",
	"print",
	"insertfile",
}


def execute():
	"""Preserve legacy templates and clean unsupported TinyMCE plugins on upgrade."""
	_mark_unassigned_legacy_templates_public()
	_sanitize_editor_settings()


def _mark_unassigned_legacy_templates_public():
	"""Make pre-existing templates without a department public (MariaDB & PostgreSQL compatible)."""
	if not frappe.db.exists("DocType", "Sanad Document Template"):
		return

	tpl = frappe.qb.DocType("Sanad Document Template")
	std = frappe.qb.DocType("Sanad Template Department")

	has_allowed_depts = (
		frappe.qb.from_(std)
		.select(std.name)
		.where((std.parent == tpl.name) & (std.parenttype == "Sanad Document Template"))
	)

	(
		frappe.qb.update(tpl)
		.set(tpl.is_public, 1)
		.where(
			(fn.Coalesce(tpl.is_public, 0) == 0)
			& (fn.Coalesce(tpl.department, "") == "")
			& (~ExistsCriterion(has_allowed_depts))
		)
	).run()
	frappe.db.commit()


def _sanitize_editor_settings():
	"""Remove commercial/missing TinyMCE plugins and initialize V2.3 governance defaults."""
	if not frappe.db.exists("DocType", "SND Editor Settings"):
		return

	existing_singles = frappe.db.get_singles_dict("SND Editor Settings")
	doc = frappe.get_single("SND Editor Settings")
	changed = False

	if doc.plugins:
		cleaned_plugins = [
			p for p in doc.plugins.split() if p.strip() and p.strip().lower() not in COMMERCIAL_UNAVAILABLE_PLUGINS
		]
		new_plugins = " ".join(dict.fromkeys(cleaned_plugins))
		if new_plugins != doc.plugins:
			doc.plugins = new_plugins
			changed = True

	if doc.toolbar:
		tokens = [
			t for t in doc.toolbar.split() if t.strip().lower() not in COMMERCIAL_UNAVAILABLE_PLUGINS
		]
		new_toolbar = re.sub(r"(?:\|\s*)+", "| ", " ".join(tokens)).strip(" |")
		if new_toolbar != doc.toolbar:
			doc.toolbar = new_toolbar
			changed = True

	if not getattr(doc, "editor_preset", None):
		doc.editor_preset = "Professional V2.3"
		changed = True

	if "freeze_on_workflow_states" not in existing_singles:
		doc.freeze_on_workflow_states = 1
		changed = True

	if changed:
		doc.flags.ignore_permissions = True
		doc.save()
		frappe.db.commit()
