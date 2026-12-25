"""Client exonéré de TVA à la caisse (demande du gérant, 25/12/2026).

Aucune règle fiscale propre : on applique la position fiscale « Exonération » du plan comptable
tunisien officiel (l10n_tn), qui remplace la TVA par la taxe « 0% Exonération ». L'ERP exige
seulement un client, une attestation en cours de validité et une facture.
Conditions exactes et mention légale : à valider par l'expert-comptable (docs/phases/phase-1.md).
"""
from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain

EXEMPTION_XMLID = "fiscal_position_template_exo"  # « Exonération » du plan comptable l10n_tn


class AccountFiscalPosition(models.Model):
    _inherit = "account.fiscal.position"

    tpt_is_exemption = fields.Boolean("Exonération de TVA (l10n_tn)", compute="_compute_tpt_is_exemption")

    @api.model
    def _tpt_exemption(self, company):
        return self.env["account.chart.template"].sudo().with_company(company).ref(
            EXEMPTION_XMLID, raise_if_not_found=False
        ) or self.browse()

    @api.depends("company_id")
    def _compute_tpt_is_exemption(self):
        for position in self:
            position.tpt_is_exemption = position == self._tpt_exemption(position.company_id)

    @api.model
    def _load_pos_data_domain(self, data, config):
        # Chargée à la caisse pour le bouton « Client exonéré », sans l'ajouter au bouton « Taxe ».
        domain = super()._load_pos_data_domain(data, config)
        return Domain(domain) | Domain("id", "in", self._tpt_exemption(config.company_id).ids)

    @api.model
    def _load_pos_data_fields(self, config):
        return [*super()._load_pos_data_fields(config), "tpt_is_exemption"]


class ResPartner(models.Model):
    _inherit = "res.partner"

    tpt_vat_exempt = fields.Boolean("Exonéré de TVA", tracking=True)
    tpt_vat_exempt_number = fields.Char("N° d'attestation", tracking=True)
    tpt_vat_exempt_from = fields.Date("Valable du", tracking=True)
    tpt_vat_exempt_until = fields.Date("Valable jusqu'au", tracking=True)
    tpt_vat_exempt_file = fields.Binary("Attestation (scan)", attachment=True)
    tpt_vat_exempt_filename = fields.Char()

    def _tpt_vat_exemption_problems(self):
        """Ce qui empêche une vente exonérée pour ce client (liste vide = possible)."""
        partner = self.commercial_partner_id.sudo()
        today = fields.Date.context_today(self)
        if not partner.tpt_vat_exempt:
            return [_("la case « Exonéré de TVA » n'est pas cochée")]
        problems = []
        if not partner.tpt_vat_exempt_number:
            problems.append(_("le numéro d'attestation manque"))
        if not partner.with_context(bin_size=True).tpt_vat_exempt_file:
            problems.append(_("le scan de l'attestation manque"))
        if not partner.tpt_vat_exempt_until:
            problems.append(_("la date de fin de validité manque"))
        elif partner.tpt_vat_exempt_until < today:
            problems.append(_("l'attestation a expiré le %s", partner.tpt_vat_exempt_until.strftime("%d/%m/%Y")))
        if partner.tpt_vat_exempt_from and partner.tpt_vat_exempt_from > today:
            problems.append(
                _("l'attestation ne commence que le %s", partner.tpt_vat_exempt_from.strftime("%d/%m/%Y"))
            )
        return problems

    def tpt_check_vat_exemption(self):
        """Appelé par la caisse : relit la fiche au moment de la vente."""
        self.ensure_one()
        self.check_access("read")
        return self._tpt_vat_exemption_problems()


class PosOrder(models.Model):
    _inherit = "pos.order"

    def _tpt_is_exempt_sale(self):
        """Vente (pas un retour) passée avec la position « Exonération »."""
        self.ensure_one()
        return bool(
            self.fiscal_position_id
            and self.fiscal_position_id.sudo().tpt_is_exemption
            and self.lines.filtered(lambda line: not line.refunded_orderline_id)
        )

    @api.constrains("fiscal_position_id", "partner_id", "to_invoice", "state")
    def _check_tpt_vat_exemption(self):
        # Garde-fou côté serveur ; la caisse fait le même contrôle avant l'encaissement.
        for order in self.filtered(lambda o: o.state == "paid"):
            if not order._tpt_is_exempt_sale():
                continue
            if not order.partner_id:
                raise ValidationError(_("Vente exonérée de TVA : choisissez le client."))
            if not order.to_invoice:
                raise ValidationError(_("Vente exonérée de TVA : la facture est obligatoire."))
            problems = order.partner_id._tpt_vat_exemption_problems()
            if problems:
                raise ValidationError(_(
                    "Vente exonérée de TVA impossible pour %(name)s : %(why)s.",
                    name=order.partner_id.display_name, why=", ".join(problems),
                ))

    def _create_invoice(self, move_vals):
        invoice = super()._create_invoice(move_vals)
        exempt = self.filtered(lambda o: o._tpt_is_exempt_sale())
        partner = exempt.partner_id.commercial_partner_id[:1].sudo()
        if partner:
            # Mention factuelle ; la formulation légale est à confirmer par l'expert-comptable.
            note = Markup("<p>%s</p>") % _(
                "Exonération de TVA : attestation n° %(number)s, valable jusqu'au %(until)s.",
                number=partner.tpt_vat_exempt_number or "",
                until=partner.tpt_vat_exempt_until.strftime("%d/%m/%Y") if partner.tpt_vat_exempt_until else "",
            )
            # Ajoutée après les conditions de vente de la société, sans les remplacer.
            invoice.narration = Markup(invoice.narration or "") + note
        return invoice
