import { registry } from "@web/core/registry";
import { ListRenderer } from "@web/views/list/list_renderer";
import { listView } from "@web/views/list/list_view";

/** Liste Produits : un clic sur le nom ouvre la fiche produit ; les autres cases se modifient sur place. */
export class TptProductListRenderer extends ListRenderer {
    async onCellClicked(record, column, ev, newWindow) {
        if (column.name === "display_name" && record.resId) {
            ev.stopPropagation();
            if (record.dirty && !(await record.save())) {
                return;
            }
            const action = await this.env.services.orm.call("product.product", "tpt_open_sheet", [[record.resId]]);
            return this.env.services.action.doAction(action);
        }
        return super.onCellClicked(record, column, ev, newWindow);
    }
}

registry.category("views").add("tpt_product_list", { ...listView, Renderer: TptProductListRenderer });
