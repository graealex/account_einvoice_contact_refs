import logging

from lxml import etree

from . import models

_logger = logging.getLogger(__name__)


def post_init_hook(env):
    """Archive hand-made contact form extensions that do nothing but show
    ``x_supplier_number``. This module ships that field in its own view, so such
    a leftover would display the field twice."""
    own_view = env.ref("account_einvoice_contact_refs.view_partner_form_einvoice_refs")
    candidates = env["ir.ui.view"].search(
        [
            ("model", "=", "res.partner"),
            ("inherit_id", "!=", False),
            ("id", "!=", own_view.id),
            ("arch_db", "like", "x_supplier_number"),
        ]
    )
    for view in candidates:
        if view.get_external_id().get(view.id):
            continue  # belongs to a module, not hand-made
        try:
            fields_in_arch = etree.fromstring(view.arch.encode()).xpath("//field/@name")
        except etree.XMLSyntaxError:
            continue
        if fields_in_arch == ["x_supplier_number"]:
            view.active = False
            _logger.info(
                "Archived custom view %s (%s): x_supplier_number is now shown by %s",
                view.id,
                view.name,
                own_view.xml_id,
            )
