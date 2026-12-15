import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { WebClient } from "@web/webclient/webclient";

/** Menu latéral TPT : rubriques filtrées par rôle côté serveur (tpt.ui.get_sidebar). */
export class TptSidebar extends Component {
    static template = "tpt_ui.Sidebar";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.menuService = useService("menu");
        this.state = useState({ sections: [], active: "dashboard" });
        onWillStart(async () => {
            this.state.sections = await this.orm.call("tpt.ui", "get_sidebar", []);
        });
        onMounted(() => document.body.classList.add("o_tpt_has_sidebar"));
        onWillUnmount(() => document.body.classList.remove("o_tpt_has_sidebar"));
    }

    async open(item) {
        this.state.active = item.key;
        await this.menuService.selectMenu(item.menu_id);
    }
}

WebClient.components = { ...WebClient.components, TptSidebar };
