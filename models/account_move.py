from odoo import models


class AccountMove(models.Model):
    _inherit = "account.move"

    def _einvoice_buyer_reference(self):
        """BT-10: "Reference" of the invoice contact, else of its parents."""
        self.ensure_one()
        if not self.is_sale_document(include_receipts=True) or not self.partner_id:
            return False
        return self.partner_id._einvoice_value_from_contact_chain("ref")

    def _einvoice_seller_identifier(self):
        """BT-29: supplier number at the customer of the invoice contact, else
        of its parents."""
        self.ensure_one()
        if not self.is_sale_document(include_receipts=True) or not self.partner_id:
            return False
        return self.partner_id._einvoice_value_from_contact_chain("x_supplier_number")
