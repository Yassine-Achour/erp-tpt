"""Vente sur une page : commande, BL et facture qui se suivent.

Règles demandées par le gérant (maquette docs/maquettes/ventes.html, validée le 20/12/2026) :
- la confirmation crée le BL (standard Odoo) ; tant que le BL n'est pas livré, il suit la commande
  (standard Odoo) ;
- une facture en BROUILLON suit la commande : ses lignes sont recalculées à chaque modification ;
- une facture CONFIRMÉE ne se modifie jamais : « Mettre à jour la facture » crée l'avoir qui
  l'annule et la nouvelle facture au montant de la commande ;
- « Annuler la livraison » sur un BL livré : retour complet (le stock revient, les quantités
  livrées de la commande baissent), puis nouveau BL selon la commande actuelle.
"""
from odoo import Command, _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero

# Champs d'une ligne de commande dont la modification doit être reportée sur la facture brouillon.
TPT_SYNC_FIELDS = {"product_id", "product_uom_qty", "product_uom_id", "price_unit", "discount", "tax_ids", "name"}


class SaleOrder(models.Model):
    _inherit = "sale.order"

    tpt_picking_id = fields.Many2one("stock.picking", string="BL", compute="_compute_tpt_docs")
    tpt_picking_state = fields.Selection(
        lambda self: self.env["stock.picking"]._fields["state"].selection, string="État du BL",
        compute="_compute_tpt_docs")
    tpt_delivery_outdated = fields.Boolean(compute="_compute_tpt_docs")
    tpt_has_done_delivery = fields.Boolean(compute="_compute_tpt_docs")
    tpt_return_count = fields.Integer(compute="_compute_tpt_docs")
    tpt_invoice_id = fields.Many2one("account.move", string="Facture", compute="_compute_tpt_docs")
    tpt_invoice_state = fields.Selection(
        lambda self: self.env["account.move"]._fields["state"].selection, string="État de la facture",
        compute="_compute_tpt_docs")
    tpt_invoice_amount = fields.Monetary("Montant facturé", compute="_compute_tpt_docs")
    tpt_invoice_outdated = fields.Boolean(compute="_compute_tpt_docs")
    tpt_refund_count = fields.Integer(compute="_compute_tpt_docs")
    tpt_is_delivered = fields.Boolean("Livrée", compute="_compute_tpt_docs")
    tpt_is_invoiced = fields.Boolean("Facturée", compute="_compute_tpt_docs")
    tpt_global_discount = fields.Float(
        "Remise sur le total (%)", digits="Discount", compute="_compute_tpt_global_discount",
        inverse="_inverse_tpt_global_discount", readonly=False,
        help="Applique le même pourcentage de remise à toutes les lignes de la commande.")
    tpt_discount_amount = fields.Monetary("Remise accordée (TTC)", compute="_compute_tpt_global_discount")

    def _tpt_discountable_lines(self):
        return self.order_line.filtered(
            lambda l: not l.display_type and not l.is_downpayment and not l._is_global_discount())

    @api.depends("order_line.discount", "order_line.price_unit", "order_line.product_uom_qty",
                 "order_line.tax_ids", "order_line.price_total")
    def _compute_tpt_global_discount(self):
        for order in self:
            lines = order._tpt_discountable_lines()
            rates = set(lines.mapped("discount"))
            order.tpt_global_discount = rates.pop() if len(rates) == 1 else 0.0
            gross = 0.0
            for line in lines.filtered("discount"):
                gross += line.tax_ids.compute_all(
                    line.price_unit, line.currency_id, line.product_uom_qty,
                    product=line.product_id, partner=order.partner_shipping_id)["total_included"] - line.price_total
            order.tpt_discount_amount = gross

    def _inverse_tpt_global_discount(self):
        """Rien à écrire : le changement du champ remplit déjà la colonne « Rem.% » des lignes
        (et une remise changée ensuite sur une seule ligne doit rester)."""

    @api.onchange("tpt_global_discount")
    def _onchange_tpt_global_discount(self):
        lines = self._tpt_discountable_lines()
        rates = set(lines.mapped("discount"))
        if len(rates) > 1 and not self.tpt_global_discount:
            return  # remises différentes selon les lignes (le champ affiche 0) : on n'y touche pas
        if lines and rates != {self.tpt_global_discount}:
            lines.discount = self.tpt_global_discount


    @api.depends("picking_ids.state", "invoice_ids.state", "invoice_ids.amount_total", "order_line.qty_delivered",
                 "order_line.product_uom_qty", "order_line.qty_invoiced",
                 "order_line.untaxed_amount_to_invoice")
    def _compute_tpt_docs(self):
        for order in self:
            outgoing = order.picking_ids.filtered(
                lambda p: p.picking_type_code == "outgoing" and p.state != "cancel")
            order.tpt_picking_id = outgoing.sorted("id")[-1:] if outgoing else False
            order.tpt_picking_state = order.tpt_picking_id.state or False
            order.tpt_return_count = len(order.picking_ids.filtered(
                lambda p: p.picking_type_code == "incoming" and p.state == "done"))
            lines = order.order_line.filtered(lambda l: not l.display_type)
            # Livré « net » (les retours sont déduits) : un BL entièrement retourné ne compte plus.
            stock_lines = lines.filtered(lambda l: l.product_id.type == "consu")
            delivered = any(not float_is_zero(l.qty_delivered, precision_rounding=l.product_uom_id.rounding or 0.01)
                            for l in stock_lines)
            order.tpt_has_done_delivery = delivered
            order.tpt_delivery_outdated = bool(
                delivered and any(
                    not float_is_zero(l.product_uom_qty - l.qty_delivered,
                                      precision_rounding=l.product_uom_id.rounding or 0.01)
                    for l in stock_lines))
            invoices = order.invoice_ids.filtered(lambda m: m.move_type == "out_invoice" and m.state != "cancel")
            order.tpt_invoice_id = invoices.sorted("id")[-1:] if invoices else False
            order.tpt_invoice_state = order.tpt_invoice_id.state or False
            order.tpt_invoice_amount = order.tpt_invoice_id.amount_total
            order.tpt_refund_count = len(order.invoice_ids.filtered(
                lambda m: m.move_type == "out_refund" and m.state == "posted"))
            posted = invoices.filtered(lambda m: m.state == "posted")
            has_draft = bool(invoices.filtered(lambda m: m.state == "draft"))
            order.tpt_invoice_outdated = bool(posted and not has_draft and order.state == "sale" and any(
                not float_is_zero(l.qty_to_invoice, precision_rounding=l.product_uom_id.rounding or 0.01)
                or not order.currency_id.is_zero(l.untaxed_amount_to_invoice)
                for l in lines))
            # Étapes affichées en haut de la commande (Devis › Commande › Livrée › Facturée)
            order.tpt_is_delivered = order.state == "sale" and all(
                float_is_zero(l.product_uom_qty - l.qty_delivered,
                              precision_rounding=l.product_uom_id.rounding or 0.01) for l in stock_lines)
            order.tpt_is_invoiced = bool(
                order.state == "sale" and posted and not has_draft and not order.tpt_invoice_outdated)

    # --- Liste de prix modifiable, même après confirmation ------------------------------------

    @api.onchange("pricelist_id")
    def _onchange_pricelist_id_show_update_prices(self):
        """Changer la liste de prix recalcule tout de suite les prix des lignes (plus de bouton
        « Mettre à jour les prix ») ; chaque prix reste modifiable ensuite."""
        super()._onchange_pricelist_id_show_update_prices()
        # Odoo ne recalcule que si la liste diffère de celle enregistrée : Public → Interne → Public
        # sans enregistrer laissait les prix « Interne ». Ici, chaque changement de liste recalcule.
        if self.order_line and self.pricelist_id:
            self._tpt_reprice_lines()

    def _tpt_reprice_lines(self):
        """Comme « Mettre à jour les prix » d'Odoo, mais aussi pour les lignes déjà facturées : la
        facture brouillon suit, une facture confirmée se corrige par « Mettre à jour la facture »."""
        lines = self._get_update_prices_lines().filtered(lambda l: l.product_id and not l.is_downpayment)
        lines.invalidate_recordset(["pricelist_item_id"])
        for line in lines:
            line.with_context(sale_write_from_compute=True)._reset_price_unit()
        lines.discount = 0.0
        lines._compute_discount()
        self.show_update_pricelist = False

    def write(self, vals):
        if "pricelist_id" not in vals:
            return super().write(vals)
        confirmed = self.filtered(lambda o: o.state == "sale")
        if not confirmed:
            return super().write(vals)
        # Odoo interdit de changer la liste d'une commande confirmée ; ici le gérant le peut : les
        # nouveaux prix des lignes suivent (facture brouillon, BL avec prix), et une facture déjà
        # confirmée se corrige par « Mettre à jour la facture ».
        vals = dict(vals)
        pricelist = self.env["product.pricelist"].browse(vals.pop("pricelist_id"))
        res = super().write(vals) if vals else True
        if self - confirmed:
            super(SaleOrder, self - confirmed).write({"pricelist_id": pricelist.id})
        for order in confirmed.filtered(lambda o: o.pricelist_id != pricelist):
            old = order.pricelist_id
            models.BaseModel.write(order, {"pricelist_id": pricelist.id})
            order.message_post(body=_("Liste de prix changée : %(old)s → %(new)s.",
                                      old=old.display_name or "—", new=pricelist.display_name or "—"))
        return res

    # --- Facture brouillon qui suit la commande ------------------------------------------------

    def _tpt_posted_qty(self, line):
        qty = 0.0
        for inv_line in line.invoice_lines.filtered(lambda l: l.move_id.state == "posted"):
            sign = -1 if inv_line.move_id.move_type == "out_refund" else 1
            qty += sign * inv_line.product_uom_id._compute_quantity(inv_line.quantity, line.product_uom_id)
        return qty

    def _tpt_sync_draft_invoices(self):
        """Recalcule les lignes des factures brouillon de la commande d'après la commande actuelle."""
        for order in self.filtered(lambda o: o.state == "sale"):
            drafts = order.invoice_ids.filtered(lambda m: m.state == "draft" and m.move_type == "out_invoice")
            if not drafts:
                continue
            target = drafts.sorted("id")[0]
            for draft in drafts:
                old = draft.invoice_line_ids.filtered(lambda l: l.sale_line_ids & order.order_line)
                commands = [Command.delete(l.id) for l in old]
                if draft == target:
                    for line in order.order_line.filtered(lambda l: not l.display_type and not l.is_downpayment):
                        qty = line.product_uom_qty - order._tpt_posted_qty(line)
                        if not float_is_zero(qty, precision_rounding=line.product_uom_id.rounding or 0.01):
                            vals = line._prepare_invoice_line(quantity=qty)
                            vals.pop("move_id", None)
                            commands.append(Command.create(vals))
                if commands:
                    draft.with_context(tpt_no_invoice_sync=True).write({"invoice_line_ids": commands})
                    if hasattr(draft, "_tpt_sync_fiscal_stamp"):
                        draft._tpt_sync_fiscal_stamp()

    # --- Boutons des cadres « Livraison » et « Facture » --------------------------------------

    def tpt_action_open_picking(self):
        self.ensure_one()
        return self._get_action_view_picking(self.tpt_picking_id)

    def tpt_action_validate_delivery(self):
        self.ensure_one()
        picking = self.tpt_picking_id
        if not picking or picking.state in ("done", "cancel"):
            raise UserError(_("Aucune livraison à valider."))
        picking.action_assign()
        moves = picking.move_ids.filtered(lambda m: m.state not in ("done", "cancel"))
        missing = [
            _("%(product)s : il manque %(qty)s", product=m.product_id.display_name,
              qty=f"{m.product_uom_qty - m.quantity:g}")
            for m in moves if m.product_id.is_storable and float_compare(
                m.quantity, m.product_uom_qty, precision_rounding=m.product_uom.rounding) < 0]
        if missing:
            raise UserError(_(
                "Stock insuffisant dans %(company)s pour livrer :\n%(lines)s\n\nCorrigez le stock sur la fiche "
                "produit (colonne « Stock actuel ») si la marchandise est bien là, puis recommencez.",
                company=self.company_id.name, lines="\n".join(missing)))
        for move in moves:
            if not move.product_id.is_storable:
                move.quantity = move.product_uom_qty
            move.picked = True
        return picking.button_validate()

    def tpt_action_print_bl(self):
        self.ensure_one()
        picking = self.tpt_picking_id
        if not picking:
            raise UserError(_("Pas encore de BL : confirmez la commande."))
        picking.tpt_print_prices = bool(self.env.context.get("tpt_with_prices", True))
        return self.env.ref("stock.action_report_delivery").report_action(picking)

    def tpt_action_cancel_delivery(self):
        """Annule une livraison faite : retour complet, puis nouveau BL selon la commande actuelle."""
        self.ensure_one()
        outgoing = self.picking_ids.filtered(lambda p: p.picking_type_code == "outgoing")
        done = outgoing.filtered(lambda p: p.state == "done" and p._tpt_returnable_qty())
        if not done:
            raise UserError(_("Seule une livraison déjà validée peut être annulée."))
        for picking in done:
            picking._tpt_return_all()
        # BL complémentaires pas encore livrés : annulés (conservés), remplacés par un BL unique.
        outgoing.filtered(lambda p: p.state not in ("done", "cancel")).action_cancel()
        before = self.picking_ids
        self.order_line.filtered(lambda l: not l.display_type)._action_launch_stock_rule()
        new = (self.picking_ids - before).filtered(lambda p: p.picking_type_code == "outgoing")
        self.message_post(body=_(
            "Livraison %(old)s annulée : la marchandise est revenue en stock. Nouveau BL : %(new)s.",
            old=", ".join(done.mapped("name")), new=", ".join(new.mapped("name")) or _("aucun (rien à livrer)")))
        return True

    def tpt_action_create_invoice(self):
        self.ensure_one()
        draft = self.invoice_ids.filtered(lambda m: m.state == "draft" and m.move_type == "out_invoice")
        if draft:
            return self.action_view_invoice(draft[:1])
        if self.tpt_invoice_outdated:
            raise UserError(_(
                "La commande %(order)s est déjà facturée mais a changé depuis : ouvrez la commande et cliquez "
                "sur « Mettre à jour la facture ».", order=self.name))
        if self.tpt_invoice_id and self.invoice_status != "to invoice":
            return self.action_view_invoice(self.tpt_invoice_id)  # déjà facturée : on l'ouvre
        invoices = self._create_invoices(final=True)
        return self.action_view_invoice(invoices)

    def tpt_action_post_invoice(self):
        self.ensure_one()
        draft = self.invoice_ids.filtered(lambda m: m.state == "draft" and m.move_type == "out_invoice")
        if not draft:
            raise UserError(_("Aucune facture brouillon à confirmer."))
        draft.action_post()
        return True

    def tpt_action_open_invoice(self):
        self.ensure_one()
        return self.action_view_invoice(self.tpt_invoice_id)

    def tpt_action_view_invoice_pdf(self):
        """« Voir la facture » : le PDF s'ouvre en aperçu (avec « Imprimer »), sans quitter la commande."""
        self.ensure_one()
        if not self.tpt_invoice_id:
            raise UserError(_("Pas encore de facture : cliquez sur « Créer la facture »."))
        return self.env.ref("account.account_invoices").report_action(self.tpt_invoice_id)

    def tpt_action_update_invoice(self):
        """Facture confirmée et commande modifiée : avoir qui l'annule + nouvelle facture confirmée."""
        self.ensure_one()
        if not self.tpt_invoice_outdated:
            raise UserError(_("La facture correspond déjà à la commande."))
        posted = self.invoice_ids.filtered(
            lambda m: m.move_type == "out_invoice" and m.state == "posted" and m.payment_state != "reversed")
        refunds = self.env["account.move"]
        # Facture commune à plusieurs commandes (« Une facture pour ces commandes ») : l'avoir annule
        # toute la facture, la nouvelle facture reprend donc toutes ces commandes.
        orders = (posted.invoice_line_ids.sale_line_ids.order_id | self).sorted(lambda o: (o.date_order, o.id))
        for invoice in posted:
            refunds |= invoice._reverse_moves(
                [{"ref": _("Annule %s (commande %s modifiée)", invoice.name, self.name)}], cancel=True)
        new = orders.with_context(tpt_group_invoice=len(orders) > 1)._create_invoices(final=True)
        new.action_post()
        # Si l'ancienne facture était déjà payée, l'avoir laisse un crédit client : on l'impute sur
        # la nouvelle facture.
        receivable = (refunds | new).line_ids.filtered(
            lambda l: l.account_id.account_type == "asset_receivable" and not l.reconciled)
        if receivable.filtered(lambda l: l.balance > 0) and receivable.filtered(lambda l: l.balance < 0):
            receivable.reconcile()
        for order in orders:
            order.message_post(body=_(
                "Facture mise à jour (commande %(changed)s modifiée) : avoir %(refunds)s, nouvelle facture %(new)s.",
                changed=self.name, refunds=", ".join(refunds.mapped("name")), new=", ".join(new.mapped("name"))))
        return self.action_view_invoice(new)


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    tpt_price_unit_incl = fields.Float(
        "P.U. TTC", min_display_digits="Product Price", compute="_compute_tpt_price_unit_incl",
        inverse="_inverse_tpt_price_unit_incl",
        help="Prix unitaire TVA comprise. Tapez-le ici ou en HT : l'autre se calcule.")

    @api.depends("price_unit", "tax_ids", "currency_id")
    def _compute_tpt_price_unit_incl(self):
        for line in self:
            # Arrondi à la devise (3 décimales en dinars) : affichage propre, le HT ne bouge pas
            currency = line.currency_id or line.company_id.currency_id or self.env.company.currency_id
            line.tpt_price_unit_incl = currency.round(line._tpt_incl_ratio() * line.price_unit)

    def _tpt_incl_ratio(self):
        self.ensure_one()
        taxes = self.tax_ids.filtered(lambda t: t.amount_type == "percent" and not t.price_include)
        return 1 + sum(taxes.mapped("amount")) / 100.0

    def _tpt_apply_price_incl(self):
        """Reporte le P.U. TTC tapé sur le P.U. HT, seulement s'il a vraiment changé : le TTC
        affiché est arrondi, le recalcul ne doit pas déplacer le HT (18,500 → 18,504)."""
        for line in self:
            ratio = line._tpt_incl_ratio()
            digits = line.currency_id.decimal_places if line.currency_id else 3
            if float_compare(line.price_unit * ratio, line.tpt_price_unit_incl, precision_digits=digits) == 0:
                continue
            line.price_unit = line.tpt_price_unit_incl / ratio if ratio else line.tpt_price_unit_incl

    def _inverse_tpt_price_unit_incl(self):
        self._tpt_apply_price_incl()

    @api.onchange("tpt_price_unit_incl")
    def _onchange_tpt_price_unit_incl(self):
        self._tpt_apply_price_incl()

    def _update_line_quantity(self, values):
        """Odoo refuse de baisser une quantité déjà livrée ; on dit quoi faire, avec nos boutons."""
        precision = self.env["decimal.precision"].precision_get("Product Unit")
        delivered = self.filtered(lambda l: l.product_id.type == "consu").mapped("qty_delivered")
        if delivered and float_compare(values["product_uom_qty"], max(delivered), precision_digits=precision) < 0:
            raise UserError(_(
                "Déjà livré : %(qty)s. Pour livrer moins, cliquez d'abord sur « Annuler la livraison » "
                "(cadre Livraison) : la marchandise revient en stock, puis modifiez la quantité.",
                qty=f"{max(delivered):g}"))
        return super()._update_line_quantity(values)

    # Facture brouillon qui suit la commande

    def _tpt_sync_orders(self, orders):
        if not self.env.context.get("tpt_no_invoice_sync"):
            orders.with_context(tpt_no_invoice_sync=True)._tpt_sync_draft_invoices()

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        self._tpt_sync_orders(lines.order_id)
        return lines

    def write(self, vals):
        res = super().write(vals)
        if TPT_SYNC_FIELDS & set(vals):
            self._tpt_sync_orders(self.order_id)
        return res

    def unlink(self):
        orders = self.order_id
        res = super().unlink()
        self._tpt_sync_orders(orders.exists())
        return res


class StockPicking(models.Model):
    _inherit = "stock.picking"

    def _tpt_returnable_qty(self):
        self.ensure_one()
        return sum(
            move.quantity - sum(m.quantity for m in move.move_dest_ids
                                if m.origin_returned_move_id == move and m.state != "cancel")
            for move in self.move_ids.filtered(lambda m: m.state == "done"))

    def _tpt_return_all(self):
        """Retour complet d'une livraison faite, validé tout de suite (le stock revient)."""
        self.ensure_one()
        wizard = self.env["stock.return.picking"].with_context(
            active_id=self.id, active_ids=self.ids, active_model="stock.picking").create({"picking_id": self.id})
        for line in wizard.product_return_moves:
            move = line.move_id
            qty = move.quantity - sum(
                m.quantity for m in move.move_dest_ids
                if m.origin_returned_move_id == move and m.state != "cancel")
            line.quantity = max(qty, 0.0)
            if "to_refund" in line._fields:
                line.to_refund = True
        if not any(not float_is_zero(l.quantity, precision_digits=6) for l in wizard.product_return_moves):
            raise UserError(_("Tout a déjà été retourné pour cette livraison."))
        returned = wizard._create_return()
        for move in returned.move_ids:
            move.quantity = move.product_uom_qty
            move.picked = True
        returned.with_context(skip_backorder=True, skip_sms=True).button_validate()
        return returned

    def tpt_action_invoice(self):
        """Bouton « Facturer » du BL : la facture de la commande liée (brouillon existant ou nouvelle)."""
        self.ensure_one()
        order = self.sale_id
        if not order:
            raise UserError(_("Ce BL n'est lié à aucune commande."))
        return order.tpt_action_create_invoice()
