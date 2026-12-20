import { Component, useState } from "@odoo/owl";
import { _t } from "@web/core/l10n/translation";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { formatFloat } from "@web/views/fields/formatters";
import { parseFloat } from "@web/views/fields/parsers";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

/**
 * Tableau des variantes de la fiche produit, modifiable comme un tableur.
 * Les colonnes sont les attributs (Couleur, Contenance…), chaque ligne une variante avec sa
 * référence, son prix, son stock et son stock minimum. Tout passe par le champ JSON
 * `tpt_variant_grid` : le bouton « Enregistrer » de la fiche enregistre le produit, les
 * variantes et le stock en une fois (voir models/product_sheet.py).
 */
export class TptVariantGrid extends Component {
    static template = "tpt_ui.VariantGrid";
    static props = { ...standardFieldProps };

    setup() {
        this.orm = useService("orm");
        this.history = useState({ open: {}, lines: {} });
    }

    get grid() {
        const value = this.props.record.data[this.props.name];
        const grid = value && typeof value === "object" ? value : {};
        const attributes = grid.attributes || [];
        let rows = grid.rows || [];
        if (!rows.length && !attributes.length) {
            rows = [{ id: false, values: [], code: "", price: this.props.record.data.list_price || 0, qty: 0, min: 0 }];
        }
        return { ...grid, attributes, rows };
    }

    get stockable() {
        return this.props.record.data.type === "consu";
    }

    commit(mutator) {
        const grid = JSON.parse(JSON.stringify(this.grid));
        mutator(grid);
        this.props.record.update({ [this.props.name]: grid });
    }

    // --- Colonnes ---
    addColumn() {
        this.commit((g) => {
            g.attributes.push("");
            g.rows.forEach((r) => r.values.push(""));
        });
    }
    renameColumn(index, value) {
        this.commit((g) => (g.attributes[index] = value.trim()));
    }
    removeColumn(index) {
        this.commit((g) => {
            g.attributes.splice(index, 1);
            g.rows.forEach((r) => r.values.splice(index, 1));
            if (!g.attributes.length) {
                g.rows = g.rows.slice(0, 1);
            }
        });
    }

    // --- Lignes ---
    addRow() {
        this.commit((g) => {
            if (!g.attributes.length) {
                g.attributes.push("");
                g.rows.forEach((r) => (r.values = [""]));
            }
            g.rows.push({
                id: false,
                values: g.attributes.map(() => ""),
                code: "",
                price: this.props.record.data.list_price || 0,
                qty: 0,
                min: g.rows.length ? g.rows[g.rows.length - 1].min : 0,
            });
        });
    }
    removeRow(index) {
        this.commit((g) => g.rows.splice(index, 1));
    }
    setValue(rowIndex, colIndex, value) {
        this.commit((g) => (g.rows[rowIndex].values[colIndex] = value.trim()));
    }
    setListPrice(rowIndex, key, value) {
        let parsed = null;
        if (value !== null && String(value).trim() !== "") {
            try {
                parsed = parseFloat(value);
            } catch {
                this.env.services.notification.add(_t("« %s » n'est pas un nombre.", value), { type: "danger" });
                return;
            }
        }
        this.commit((g) => {
            const row = g.rows[rowIndex];
            row.pl = row.pl || {};
            row.pl_set = row.pl_set || {};
            row.pl[key] = { price: parsed ?? (row.pl[key] || {}).price ?? 0, manual: parsed !== null };
            row.pl_set[key] = parsed;
        });
    }
    setField(rowIndex, key, value) {
        let parsed = value;
        if (["price", "qty", "min"].includes(key)) {
            try {
                parsed = parseFloat(value || "0");
            } catch {
                this.env.services.notification.add(_t("« %s » n'est pas un nombre.", value), { type: "danger" });
                return;
            }
        }
        this.commit((g) => (g.rows[rowIndex][key] = parsed));
    }

    // --- Affichage ---
    fmt(value, digits = 3) {
        return formatFloat(value || 0, { digits: [16, digits] });
    }
    state(row) {
        if (!this.stockable) {
            return ["text-bg-light", _t("Non suivi")];
        }
        if ((row.qty || 0) <= 0) {
            return ["text-bg-danger", _t("Rupture")];
        }
        if (row.min && row.qty <= row.min) {
            return ["text-bg-warning", _t("Stock faible")];
        }
        return ["text-bg-success", _t("En stock")];
    }
    async toggleHistory(id) {
        if (this.history.open[id]) {
            this.history.open[id] = false;
            return;
        }
        this.history.lines[id] = await this.orm.call("product.product", "tpt_stock_history", [[id]]);
        this.history.open[id] = true;
    }
}

registry.category("fields").add("tpt_variant_grid", {
    component: TptVariantGrid,
    supportedTypes: ["json"],
});
