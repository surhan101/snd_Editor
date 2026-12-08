// Copyright (c) 2024, Sanad and contributors
// For license information, please see license.txt

frappe.ui.form.on('SND Editor Settings', {
	refresh: function(frm) {
		frm.set_value(
			'toolbar_options',
			'undo redo | fontfamily fontsize blocks styles | lineheight | bold italic underline strikethrough | forecolor backcolor | alignleft aligncenter alignright alignjustify | ltr rtl | numlist bullist | outdent indent | subscript superscript | blockquote hr pagebreak insertdatetime | charmap emoticons | link image media accordion | table snd_cell_align_btn | sanad_templates_btn sanad_snippets_btn snd_import_word_btn smart_vars_btn | removeformat searchreplace visualblocks fullscreen code preview'
		);
		frm.set_value(
			'plugins_options',
			'accordion advlist anchor autolink autoresize autosave charmap code codesample directionality emoticons fullscreen help image importcss insertdatetime link lists media nonbreaking pagebreak preview quickbars save searchreplace table visualblocks visualchars wordcount'
		);
		frm.set_value('menubar_options', 'file edit view insert format tools table sanad_menu');
		frm.refresh_field('menubar_options');
	}
});
