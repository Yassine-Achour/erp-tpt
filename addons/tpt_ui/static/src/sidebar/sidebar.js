import { Component, onMounted, onWillStart, onWillUnmount, useState } from "@odoo/owl";
import { browser } from "@web/core/browser/browser";
import { user } from "@web/core/user";
import { useService } from "@web/core/utils/hooks";
import { WebClient } from "@web/webclient/webclient";

const COLLAPSED_KEY = "tpt_sidebar_collapsed";

/** Menu latéral TPT : rubriques filtrées par rôle côté serveur (tpt.ui.get_sidebar). */
export class TptSidebar extends Component {
    static template = "tpt_ui.Sidebar";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.menuService = useService("menu");
        this.state = useState({
            sections: [],
            active: "dashboard",
            canAddCompany: false,
            collapsed: browser.localStorage.getItem(COLLAPSED_KEY) === "1",
        });
        onWillStart(async () => {
            const [sections, canAddCompany] = await Promise.all([
                this.orm.call("tpt.ui", "get_sidebar", []),
                user.checkAccessRight("res.company", "create"),
            ]);
            this.state.sections = sections;
            this.state.canAddCompany = canAddCompany;
        });
        onMounted(() => this.applyBodyClasses());
        onWillUnmount(() => document.body.classList.remove("o_tpt_has_sidebar", "o_tpt_sidebar_collapsed"));
    }

    applyBodyClasses() {
        document.body.classList.add("o_tpt_has_sidebar");
        document.body.classList.toggle("o_tpt_sidebar_collapsed", this.state.collapsed);
    }

    toggleCollapsed() {
        this.state.collapsed = !this.state.collapsed;
        browser.localStorage.setItem(COLLAPSED_KEY, this.state.collapsed ? "1" : "0");
        this.applyBodyClasses();
    }

    // --- Sociétés -------------------------------------------------------------
    get companies() {
        return user.allowedCompanies;
    }

    get activeIds() {
        return user.activeCompanies.map((c) => c.id);
    }

    get allActive() {
        return this.companies.length > 1 && this.activeIds.length === this.companies.length;
    }

    isOnly(company) {
        return this.activeIds.length === 1 && this.activeIds[0] === company.id;
    }

    switchTo(company) {
        user.activateCompanies([company.id], { includeChildCompanies: true, reload: true });
    }

    switchAll() {
        // La société par défaut reste en premier : c'est elle qui reçoit les nouveaux documents.
        const ids = [user.activeCompany.id, ...this.companies.map((c) => c.id).filter((id) => id !== user.activeCompany.id)];
        user.activateCompanies(ids, { includeChildCompanies: true, reload: true });
    }

    addCompany() {
        this.state.active = null;
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Nouvelle société",
            res_model: "res.company",
            views: [[false, "form"]],
            target: "current",
        });
    }

    // --- Navigation -------------------------------------------------------------
    async open(item) {
        this.state.active = item.key;
        await this.menuService.selectMenu(item.menu_id);
    }
}

WebClient.components = { ...WebClient.components, TptSidebar };
