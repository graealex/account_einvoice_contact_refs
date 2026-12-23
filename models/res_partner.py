from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    # Takes over the field of the same name that was created by hand in the
    # database (column and values stay as they are). The name keeps its x_ prefix
    # for that reason.
    x_supplier_number = fields.Char(
        string="Supplier Number at Customer",
        help="Number under which this customer lists your company as a supplier. "
        "It is written into e-invoices as seller identifier (BT-29). "
        "If empty, the value of the parent contact is used.",
    )

    def _einvoice_value_from_contact_chain(self, field_name):
        """Return the first non-empty value of ``field_name``, starting at this
        contact and going up through its parents, at most up to the commercial
        partner (the company the contact belongs to)."""
        self.ensure_one()
        top = self.commercial_partner_id
        partner = self
        visited = set()
        while partner and partner.id not in visited:
            visited.add(partner.id)
            value = (partner[field_name] or "").strip()
            if value:
                return value
            if partner == top:
                break
            partner = partner.parent_id
        return False

    def _einvoice_values(self):
        """(BT-10, BT-29) as an invoice to this contact would carry them."""
        self.ensure_one()
        return (
            self._einvoice_value_from_contact_chain("ref"),
            self._einvoice_value_from_contact_chain("x_supplier_number"),
        )

    def _einvoice_matching_invoice_address(self):
        """Only for customers whose invoice addresses carry different BT-10 /
        BT-29 values (one legal entity invoiced per business unit).

        Odoo's own search takes the first invoice address it finds anywhere
        below the company, so an order for the company or for a contact that
        is not below a unit would be invoiced to whichever unit sorts first.
        Here the invoice address has to carry the same values as the contact
        the order is placed on. Returns:

        * False: nothing to decide, keep what Odoo found;
        * the first invoice address, in Odoo's search order, with the same
          values as this contact;
        * this contact itself if no invoice address matches: staying on the
          contact is better than guessing a unit.
        """
        self.ensure_one()
        top = self.commercial_partner_id
        candidates = self.search(
            [("id", "child_of", top.id), ("type", "=", "invoice")]
        ).filtered(lambda c: c.commercial_partner_id == top)
        values = {c.id: c._einvoice_values() for c in candidates}
        if len(set(values.values())) < 2:
            return False
        wanted = self._einvoice_values()
        visited = set()
        node = self
        while node:
            to_scan = [node]
            while to_scan:
                record = to_scan.pop(0)
                if record.id in visited:
                    continue
                visited.add(record.id)
                if record.type == "invoice" and values.get(record.id) == wanted:
                    return record
                to_scan = [
                    child
                    for child in record.child_ids
                    if child.id not in visited and not child.is_company
                ] + to_scan
            if node.is_company or not node.parent_id:
                break
            node = node.parent_id
        return self

    def address_get(self, adr_pref=None):
        # EXTENDS base: see _einvoice_matching_invoice_address
        result = super().address_get(adr_pref)
        if len(self) == 1 and self.id and adr_pref and "invoice" in adr_pref:
            match = self._einvoice_matching_invoice_address()
            if match:
                result["invoice"] = match.id
        return result
