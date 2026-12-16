from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

METHODS = [
    ("traite", "Traite"),
    ("cheque", "Chèque"),
    ("especes", "Espèces"),
    ("virement", "Virement"),
    ("carte", "Carte"),
    ("autre", "Autre"),
]


class TptPaymentInstallment(models.Model):
    """Une échéance d'un paiement par facilité : montant, date, moyen, garantie scannée, état."""

    _name = "tpt.payment.installment"
    _description = "Échéance de paiement"
    _order = "due_date, move_id, sequence, id"
    _rec_name = "name"

    move_id = fields.Many2one(
        "account.move", "Facture", required=True, ondelete="cascade", index=True,
        domain="[('move_type', '=', 'out_invoice'), ('state', '!=', 'cancel')]",
    )
    partner_id = fields.Many2one(related="move_id.commercial_partner_id", string="Client", store=True, index=True)
    company_id = fields.Many2one(related="move_id.company_id", store=True, index=True)
    currency_id = fields.Many2one(related="move_id.currency_id", store=True)
    invoice_user_id = fields.Many2one(related="move_id.invoice_user_id", string="Vendeur", store=True)
    sequence = fields.Integer(default=10)
    name = fields.Char("Échéance", compute="_compute_name", store=True)

    due_date = fields.Date("Date d'échéance", required=True, index=True)
    amount = fields.Monetary("Montant", required=True)
    method = fields.Selection(METHODS, "Moyen de paiement", default="traite", required=True)
    reference = fields.Char("N° de traite / chèque")
    bank = fields.Char("Banque")
    guarantee_attachment_ids = fields.Many2many(
        "ir.attachment", "tpt_installment_attachment_rel", "installment_id", "attachment_id",
        string="Scan de la garantie",
        help="Photo ou scan de la traite ou du chèque remis en garantie (recto, verso…).",
    )
    has_guarantee = fields.Boolean("Garantie scannée", compute="_compute_has_guarantee", store=True)

    state = fields.Selection(
        [("todo", "À encaisser"), ("paid", "Payée"), ("unpaid", "Impayée")],
        "État", default="todo", required=True, index=True,
        help="Impayée : traite ou chèque rejeté, ou client qui n'a pas payé. À relancer.",
    )
    is_late = fields.Boolean("En retard", compute="_compute_is_late", search="_search_is_late")
    days_late = fields.Integer("Jours de retard", compute="_compute_is_late")
    paid_date = fields.Date("Payée le")
    payment_id = fields.Many2one("account.payment", "Paiement enregistré", readonly=True, copy=False)
    note = fields.Text("Note")
    reminder_done = fields.Boolean("Rappel fait", copy=False)

    _amount_positive = models.Constraint("CHECK(amount > 0)", "Le montant d'une échéance doit être positif.")

    @api.depends("move_id.name", "sequence", "due_date", "move_id.tpt_installment_ids.due_date")
    def _compute_name(self):
        for inst in self:
            siblings = inst.move_id.tpt_installment_ids.sorted(lambda l: (l.due_date or fields.Date.today(), l.sequence, l.id))
            position = (list(siblings).index(inst) + 1) if inst in siblings else 0
            inst.name = _("%(invoice)s – %(pos)s/%(total)s", invoice=inst.move_id.name or "",
                          pos=position or "?", total=len(siblings) or "?")

    @api.depends("guarantee_attachment_ids")
    def _compute_has_guarantee(self):
        for inst in self:
            inst.has_guarantee = bool(inst.guarantee_attachment_ids)

    @api.depends("due_date", "state")
    def _compute_is_late(self):
        today = fields.Date.context_today(self)
        for inst in self:
            late = inst.state == "todo" and inst.due_date and inst.due_date < today
            inst.is_late = bool(late)
            inst.days_late = (today - inst.due_date).days if late else 0

    def _search_is_late(self, operator, value):
        today = fields.Date.context_today(self)
        late_domain = [("state", "=", "todo"), ("due_date", "<", today)]
        not_late_domain = ["|", ("state", "!=", "todo"), ("due_date", ">=", today)]
        # Odoo 19 normalise « = True » en « in {True} »
        if operator in ("in", "not in"):
            wanted = True in value
            positive = wanted if operator == "in" else not wanted
        else:
            positive = bool(value) if operator == "=" else not bool(value)
        return late_domain if positive else not_late_domain

    # --- Actions ------------------------------------------------------------------------------

    def action_register_payment(self):
        """Ouvre l'enregistrement de paiement standard de la facture, pré-rempli avec cette échéance."""
        self.ensure_one()
        if self.move_id.state != "posted":
            raise UserError(_("Validez d'abord la facture %s avant d'encaisser une échéance.", self.move_id.name or ""))
        action = self.move_id.action_register_payment()
        action["context"] = {
            **action.get("context", {}),
            "default_amount": self.amount,
            "default_communication": f"{self.move_id.name} – {dict(METHODS)[self.method]}"
                                     + (f" {self.reference}" if self.reference else ""),
            "tpt_installment_id": self.id,
        }
        return action

    def action_mark_paid(self):
        self.write({"state": "paid", "paid_date": fields.Date.context_today(self)})

    def action_mark_unpaid(self):
        self.write({"state": "unpaid"})
        for inst in self:
            inst.move_id.message_post(body=_(
                "Échéance %(name)s marquée impayée (%(method)s %(ref)s, %(amount)s).",
                name=inst.name, method=dict(METHODS)[inst.method], ref=inst.reference or "",
                amount=inst.currency_id.format(inst.amount)))

    def action_reset_todo(self):
        self.write({"state": "todo", "paid_date": False, "reminder_done": False})

    def action_open_invoice(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "account.move",
            "res_id": self.move_id.id,
            "view_mode": "form",
        }

    # --- Rappels (tâche planifiée quotidienne) ---------------------------------------------------

    @api.model
    def _cron_installment_reminders(self):
        """Crée une activité « À encaisser » sur la facture quelques jours avant chaque échéance."""
        today = fields.Date.context_today(self)
        todo_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)
        for company in self.env["res.company"].search([]):
            limit = today + relativedelta(days=company.tpt_installment_reminder_days or 0)
            due = self.search([
                ("company_id", "=", company.id),
                ("state", "=", "todo"),
                ("reminder_done", "=", False),
                ("due_date", "<=", limit),
            ])
            for inst in due:
                user = inst.invoice_user_id or inst.move_id.create_uid or self.env.user
                inst.move_id.activity_schedule(
                    activity_type_id=todo_type.id if todo_type else False,
                    date_deadline=inst.due_date,
                    summary=_("Encaisser l'échéance %s", inst.name),
                    note=_(
                        "%(client)s : %(amount)s par %(method)s %(ref)s, à encaisser le %(date)s.",
                        client=inst.partner_id.display_name, amount=inst.currency_id.format(inst.amount),
                        method=dict(METHODS)[inst.method], ref=inst.reference or "",
                        date=fields.Date.to_string(inst.due_date),
                    ),
                    user_id=user.id,
                )
                inst.reminder_done = True


class TptInstallmentWizard(models.TransientModel):
    _name = "tpt.installment.wizard"
    _description = "Générer un échéancier de paiement"

    move_id = fields.Many2one("account.move", required=True, ondelete="cascade")
    currency_id = fields.Many2one(related="move_id.currency_id")
    amount_to_split = fields.Monetary(
        "Montant à étaler", required=True,
        default=lambda self: self._default_amount(),
        help="Par défaut : le reste à payer de la facture (ou son total si elle est en brouillon).",
    )
    count = fields.Integer("Nombre d'échéances", default=3, required=True)
    first_date = fields.Date("Première échéance", required=True,
                             default=lambda self: fields.Date.context_today(self) + relativedelta(months=1))
    interval_months = fields.Integer("Intervalle (mois)", default=1, required=True)
    method = fields.Selection(METHODS, "Moyen de paiement", default="traite", required=True)
    replace = fields.Boolean("Remplacer les échéances à encaisser existantes", default=True)

    def _default_amount(self):
        move = self.env["account.move"].browse(self.env.context.get("default_move_id"))
        if not move:
            return 0.0
        return move.amount_residual if move.state == "posted" else move.amount_total

    def action_generate(self):
        self.ensure_one()
        if self.count < 1 or self.interval_months < 0 or self.amount_to_split <= 0:
            raise UserError(_("Indiquez un montant positif et au moins une échéance."))
        move = self.move_id
        if self.replace:
            move.tpt_installment_ids.filtered(lambda l: l.state == "todo").unlink()
        currency = move.currency_id
        part = currency.round(self.amount_to_split / self.count)
        vals = []
        for i in range(self.count):
            amount = part if i < self.count - 1 else currency.round(self.amount_to_split - part * (self.count - 1))
            vals.append({
                "move_id": move.id,
                "sequence": (i + 1) * 10,
                "due_date": self.first_date + relativedelta(months=self.interval_months * i),
                "amount": amount,
                "method": self.method,
            })
        self.env["tpt.payment.installment"].create(vals)
        return {"type": "ir.actions.act_window_close"}
