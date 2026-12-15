import { Component, onWillStart, useState } from "@odoo/owl";
import { formatCurrency } from "@web/core/currency";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const MONTHS = ["Janv", "Févr", "Mars", "Avr", "Mai", "Juin", "Juil", "Août", "Sept", "Oct", "Nov", "Déc"];

/** Tableau de bord TPT : chiffres calculés côté serveur (tpt.ui.get_dashboard). */
export class TptDashboard extends Component {
    static template = "tpt_ui.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: null });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.data = await this.orm.call("tpt.ui", "get_dashboard", []);
    }

    money(amount) {
        return formatCurrency(amount || 0, this.state.data.currency_id);
    }

    monthName(isoDate, withYear = false) {
        const [y, m] = isoDate.split("-").map(Number);
        return MONTHS[m - 1] + (withYear ? " " + y : "");
    }

    frDate(isoDate) {
        const [y, m, d] = isoDate.split("-");
        return `${d}/${m}/${y}`;
    }

    get bars() {
        const rows = this.state.data.sales_6_months || [];
        const max = Math.max(1, ...rows.map((r) => Math.abs(r.amount)));
        return rows.map((r) => ({ ...r, height: Math.round((Math.max(0, r.amount) / max) * 100) }));
    }

    open(action) {
        if (action) {
            this.action.doAction(action);
        }
    }

    openInvoice(id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "account.move",
            res_id: id,
            views: [[false, "form"]],
        });
    }
}

registry.category("actions").add("tpt_ui.dashboard", TptDashboard);
