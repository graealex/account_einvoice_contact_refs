from odoo import models


class AccountEdiCii(models.AbstractModel):
    _inherit = "account.edi.cii"

    def _cii_get_applicable_header_trade_agreement_node(self, vals):
        # EXTENDS account_edi_ubl_cii (ZUGFeRD / Factur-X)
        node = super()._cii_get_applicable_header_trade_agreement_node(vals)
        invoice = vals["invoice"]

        # BT-10. A buyer reference typed on the invoice itself (field added by
        # l10n_fr_facturx_chorus_pro) keeps priority.
        typed_on_invoice = "buyer_reference" in invoice._fields and invoice.buyer_reference
        if not typed_on_invoice and (buyer_reference := invoice._einvoice_buyer_reference()):
            node["ram:BuyerReference"] = {"_text": buyer_reference}

        # BT-29
        seller_party = node.get("ram:SellerTradeParty")
        if isinstance(seller_party, dict) and (seller_id := invoice._einvoice_seller_identifier()):
            seller_party["ram:ID"] = {"_text": seller_id}

        return node
