from odoo import models


class AccountEdiXmlUblBis3(models.AbstractModel):
    # Peppol BIS 3. XRechnung (account.edi.xml.ubl_de) inherits from it and
    # applies its own rules afterwards (Leitweg-ID, "N/A" when empty).
    _inherit = "account.edi.xml.ubl_bis3"

    def _ubl_add_buyer_reference_node(self, vals):
        # EXTENDS account_edi_ubl_cii: BT-10
        super()._ubl_add_buyer_reference_node(vals)
        invoice = vals.get("invoice")
        if invoice and (buyer_reference := invoice._einvoice_buyer_reference()):
            vals["document_node"]["cbc:BuyerReference"]["_text"] = buyer_reference

    def _ubl_add_accounting_supplier_party_identification_nodes(self, vals):
        # EXTENDS account_edi_ubl_cii: BT-29
        super()._ubl_add_accounting_supplier_party_identification_nodes(vals)
        invoice = vals.get("invoice")
        if not invoice or not (seller_id := invoice._einvoice_seller_identifier()):
            return
        nodes = vals["party_node"]["cac:PartyIdentification"]
        if all((node.get("cbc:ID") or {}).get("_text") != seller_id for node in nodes):
            nodes.insert(0, {"cbc:ID": {"_text": seller_id, "schemeID": None}})
