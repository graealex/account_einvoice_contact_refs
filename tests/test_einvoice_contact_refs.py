from lxml import etree

from odoo import Command
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.base.models.res_partner import ResPartner as BaseResPartner

from .. import post_init_hook

NS = {
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
}


@tagged("post_install", "-at_install")
class TestEinvoiceContactRefs(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner = cls.env["res.partner"]
        germany = cls.env.ref("base.de")
        address = {"zip": "10115", "city": "Berlin", "country_id": germany.id}

        # One legal entity, invoiced per business unit
        cls.company_multi = partner.create(
            {"name": "Example AG", "is_company": True, "street": "Hauptstr. 1", **address}
        )
        cls.own_invoice_address = partner.create(
            {"parent_id": cls.company_multi.id, "type": "invoice", "street": "Hauptstr. 1", **address}
        )
        cls.unit_north = partner.create(
            {
                "name": "Unit North",
                "parent_id": cls.company_multi.id,
                "type": "invoice",
                "ref": "4711",
                "x_supplier_number": "80001",
                **address,
            }
        )
        cls.unit_south = partner.create(
            {
                "name": "Unit South",
                "parent_id": cls.company_multi.id,
                "type": "invoice",
                "ref": "4712",
                "x_supplier_number": "80002",
                **address,
            }
        )
        cls.person_north = partner.create({"name": "Jane Doe", "parent_id": cls.unit_north.id})
        cls.purchaser = partner.create({"name": "John Smith", "parent_id": cls.company_multi.id})

        # Ordinary customer: values on the company, two invoice addresses without own values
        cls.company_plain = partner.create(
            {
                "name": "Plain GmbH",
                "is_company": True,
                "ref": "PLAIN-REF",
                "x_supplier_number": "90001",
                "street": "Nebenstr. 2",
                **address,
            }
        )
        cls.plain_invoice_a = partner.create(
            {"name": "Accounting A", "parent_id": cls.company_plain.id, "type": "invoice", **address}
        )
        cls.plain_invoice_b = partner.create(
            {"name": "Accounting B", "parent_id": cls.company_plain.id, "type": "invoice", **address}
        )
        cls.plain_person = partner.create({"name": "Max Plain", "parent_id": cls.company_plain.id})

        # Customer without any value
        cls.company_empty = partner.create(
            {"name": "Empty GmbH", "is_company": True, "street": "Leerstr. 3", **address}
        )

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _invoice(self, partner, move_type="out_invoice"):
        move = self.env["account.move"].create(
            {
                "move_type": move_type,
                "partner_id": partner.id,
                "invoice_date": "2026-01-15",
                "invoice_line_ids": [
                    Command.create({"product_id": self.product_a.id, "quantity": 1, "price_unit": 100.0})
                ],
            }
        )
        move.action_post()
        return move

    def _cii(self, move):
        xml, _errors = self.env["account.edi.xml.cii"]._export_invoice(move)
        tree = etree.fromstring(xml)
        seller = tree.find(".//ram:SellerTradeParty", NS)
        return {
            "bt10": tree.findtext(".//ram:ApplicableHeaderTradeAgreement/ram:BuyerReference", namespaces=NS),
            "bt29": [node.text for node in seller.findall("ram:ID", NS)],
            "seller_first_child": etree.QName(seller[0]).localname,
        }

    def _ubl(self, move, model):
        xml, _errors = self.env[model]._export_invoice(move)
        tree = etree.fromstring(xml)
        return {
            "bt10": tree.findtext("cbc:BuyerReference", namespaces=NS),
            "bt29": [
                node.text
                for node in tree.findall(
                    "cac:AccountingSupplierParty/cac:Party/cac:PartyIdentification/cbc:ID", NS
                )
            ],
        }

    def _invoice_address(self, partner):
        return self.env["res.partner"].browse(partner.address_get(["invoice"])["invoice"])

    # ------------------------------------------------------------------
    # value lookup
    # ------------------------------------------------------------------
    def test_lookup_walks_up_to_the_company(self):
        self.assertEqual(self.person_north._einvoice_values(), ("4711", "80001"))
        self.assertEqual(self.unit_south._einvoice_values(), ("4712", "80002"))
        self.assertEqual(self.purchaser._einvoice_values(), (False, False))
        self.assertEqual(self.plain_invoice_a._einvoice_values(), ("PLAIN-REF", "90001"))
        self.assertEqual(self.plain_person._einvoice_values(), ("PLAIN-REF", "90001"))

    def test_lookup_ignores_blank_values(self):
        self.unit_north.ref = "   "
        self.assertFalse(self.person_north._einvoice_value_from_contact_chain("ref"))

    def test_lookup_ends_at_the_top_level_company(self):
        # In Odoo 20 the commercial partner is always the top-level contact,
        # also for a company that sits below another company.
        subsidiary = self.env["res.partner"].create(
            {"name": "Subsidiary GmbH", "is_company": True, "parent_id": self.company_plain.id}
        )
        self.assertEqual(subsidiary.commercial_partner_id, self.company_plain)
        self.assertEqual(subsidiary._einvoice_values(), ("PLAIN-REF", "90001"))
        subsidiary.write({"ref": "SUB-REF"})
        self.assertEqual(subsidiary._einvoice_values(), ("SUB-REF", "90001"))

    def test_only_sale_documents(self):
        bill = self.env["account.move"].create({"move_type": "in_invoice", "partner_id": self.unit_north.id})
        self.assertFalse(bill._einvoice_buyer_reference())
        self.assertFalse(bill._einvoice_seller_identifier())

    # ------------------------------------------------------------------
    # invoice address
    # ------------------------------------------------------------------
    def test_invoice_address_multi_unit_customer(self):
        self.assertEqual(self._invoice_address(self.unit_north), self.unit_north)
        self.assertEqual(self._invoice_address(self.unit_south), self.unit_south)
        self.assertEqual(self._invoice_address(self.person_north), self.unit_north)
        self.assertEqual(self._invoice_address(self.company_multi), self.own_invoice_address)
        self.assertEqual(self._invoice_address(self.purchaser), self.own_invoice_address)

    def test_invoice_address_never_guesses_a_unit(self):
        self.own_invoice_address.active = False
        self.assertEqual(self._invoice_address(self.purchaser), self.purchaser)
        self.assertEqual(self._invoice_address(self.company_multi), self.company_multi)
        self.assertEqual(self._invoice_address(self.person_north), self.unit_north)

    def test_invoice_address_contact_moved_below_a_unit(self):
        self.purchaser.parent_id = self.unit_south
        self.assertEqual(self._invoice_address(self.purchaser), self.unit_south)

    def test_invoice_address_untouched_for_ordinary_customers(self):
        for partner in (self.company_plain, self.plain_person, self.plain_invoice_b, self.company_empty):
            core = BaseResPartner.address_get(partner, ["invoice"])
            self.assertEqual(partner.address_get(["invoice"]), core, partner.name)
            self.assertFalse(partner._einvoice_matching_invoice_address())

    def test_other_address_types_untouched(self):
        core = BaseResPartner.address_get(self.purchaser, ["delivery", "contact"])
        self.assertEqual(self.purchaser.address_get(["delivery", "contact"]), core)
        empty = self.env["res.partner"]
        self.assertEqual(empty.address_get(["invoice"]), BaseResPartner.address_get(empty, ["invoice"]))

    # ------------------------------------------------------------------
    # e-invoice export
    # ------------------------------------------------------------------
    def test_cii_unit_values(self):
        result = self._cii(self._invoice(self.unit_north))
        self.assertEqual(result["bt10"], "4711")
        self.assertEqual(result["bt29"], ["80001"])
        self.assertEqual(result["seller_first_child"], "ID")

    def test_cii_contact_below_unit_and_other_unit(self):
        self.assertEqual(self._cii(self._invoice(self.person_north))["bt10"], "4711")
        result = self._cii(self._invoice(self.unit_south))
        self.assertEqual((result["bt10"], result["bt29"]), ("4712", ["80002"]))

    def test_cii_values_from_the_company(self):
        result = self._cii(self._invoice(self.plain_invoice_a))
        self.assertEqual((result["bt10"], result["bt29"]), ("PLAIN-REF", ["90001"]))

    def test_cii_without_values(self):
        result = self._cii(self._invoice(self.company_empty))
        self.assertFalse(result["bt10"])
        self.assertEqual(result["bt29"], [])
        result = self._cii(self._invoice(self.own_invoice_address))
        self.assertFalse(result["bt10"])
        self.assertEqual(result["bt29"], [])

    def test_cii_credit_note(self):
        result = self._cii(self._invoice(self.unit_south, move_type="out_refund"))
        self.assertEqual((result["bt10"], result["bt29"]), ("4712", ["80002"]))

    def test_xrechnung(self):
        result = self._ubl(self._invoice(self.unit_north), "account.edi.xml.ubl_de")
        self.assertEqual(result["bt10"], "4711")
        self.assertIn("80001", result["bt29"])
        # BT-10 is mandatory in XRechnung: Odoo writes "N/A" when nothing is set
        result = self._ubl(self._invoice(self.company_empty), "account.edi.xml.ubl_de")
        self.assertEqual(result["bt10"], "N/A")
        self.assertEqual(result["bt29"], [])

    def test_xrechnung_leitweg_id_keeps_priority(self):
        self.company_plain.write({"routing_scheme": "0204", "routing_endpoint": "991-01484-64"})
        result = self._ubl(self._invoice(self.plain_invoice_a), "account.edi.xml.ubl_de")
        self.assertEqual(result["bt10"], "991-01484-64")
        self.assertIn("90001", result["bt29"])

    def test_peppol_bis3(self):
        result = self._ubl(self._invoice(self.person_north), "account.edi.xml.ubl_bis3")
        self.assertEqual(result["bt10"], "4711")
        self.assertIn("80001", result["bt29"])
        result = self._ubl(self._invoice(self.company_empty), "account.edi.xml.ubl_bis3")
        self.assertFalse(result["bt10"])
        self.assertEqual(result["bt29"], [])

    # ------------------------------------------------------------------
    # installation
    # ------------------------------------------------------------------
    def test_post_init_hook_archives_only_the_redundant_custom_view(self):
        view = self.env["ir.ui.view"]
        base_form = self.env.ref("base.view_partner_form")
        redundant = view.create(
            {
                "name": "res.partner.form.custom.supplier.number",
                "model": "res.partner",
                "inherit_id": base_form.id,
                "arch": """<xpath expr="//field[@name='vat']" position="after">
                               <field name="x_supplier_number"/>
                           </xpath>""",
            }
        )
        mixed = view.create(
            {
                "name": "res.partner.form.custom.mixed",
                "model": "res.partner",
                "inherit_id": base_form.id,
                "arch": """<xpath expr="//field[@name='vat']" position="after">
                               <field name="x_supplier_number"/>
                               <field name="comment"/>
                           </xpath>""",
            }
        )
        own = self.env.ref("account_einvoice_contact_refs.view_partner_form_einvoice_refs")
        post_init_hook(self.env)
        self.assertFalse(redundant.active)
        self.assertTrue(mixed.active)
        self.assertTrue(own.active)
