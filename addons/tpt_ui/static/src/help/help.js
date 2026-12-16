import { Component, onWillStart, useState } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

// Contenu chargé une fois par page (changer de société recharge la page).
let helpPromise = null;
function loadHelp(orm) {
    helpPromise ||= orm.call("tpt.ui", "get_help", []).catch((e) => {
        helpPromise = null;
        throw e;
    });
    return helpPromise;
}

/** Une fiche : à quoi sert l'écran, étapes, astuces, points d'attention. */
export class HelpTopic extends Component {
    static template = "tpt_ui.HelpTopic";
    static props = { topic: Object, number: { type: Number, optional: true } };
}

/** Fenêtre ouverte par le bouton « ? » : la fiche de l'écran affiché. */
export class HelpDialog extends Component {
    static template = "tpt_ui.HelpDialog";
    static components = { Dialog, HelpTopic };
    static props = { help: Object, topicKey: { optional: true }, close: Function };

    setup() {
        this.action = useService("action");
        this.state = useState({ key: this.props.topicKey || null });
    }
    get topic() {
        return this.state.key && this.props.help.topics[this.state.key];
    }
    get others() {
        return Object.values(this.props.help.topics);
    }
    show(key) {
        this.state.key = key;
    }
    openGuides() {
        this.props.close();
        this.action.doAction("tpt_ui.action_help");
    }
}

/** Bouton « ? » dans la barre du haut, sur tous les écrans. */
export class HelpButton extends Component {
    static template = "tpt_ui.HelpButton";
    static props = {};

    setup() {
        this.orm = useService("orm");
        this.dialog = useService("dialog");
        this.action = useService("action");
    }

    currentKey(help) {
        const action = this.action.currentController?.action;
        if (!action) {
            return null;
        }
        if (action.tag === "tpt_ui.dashboard") {
            return "dashboard";
        }
        return help.by_action[String(action.id)] || help.by_model[action.res_model] || null;
    }

    async open() {
        const help = await loadHelp(this.orm);
        this.dialog.add(HelpDialog, { help, topicKey: this.currentKey(help) });
    }
}

registry.category("systray").add("tpt_ui.help", { Component: HelpButton }, { sequence: 100 });

/** Page « Guides d'utilisation » : un cours par métier, imprimable. */
export class HelpPage extends Component {
    static template = "tpt_ui.HelpPage";
    static components = { HelpTopic };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.state = useState({ help: null, guide: null, all: false });
        onWillStart(async () => {
            this.state.help = await loadHelp(this.orm);
            this.state.guide = this.state.help.guides[0]?.key || null;
            this.state.all = !this.state.guide;
        });
    }
    get guide() {
        return this.state.help.guides.find((g) => g.key === this.state.guide);
    }
    get lessons() {
        const { topics } = this.state.help;
        const keys = this.state.all ? Object.keys(topics) : this.guide.lessons;
        return keys.map((k) => topics[k]);
    }
    pick(key) {
        this.state.guide = key;
        this.state.all = false;
    }
    pickAll() {
        this.state.all = true;
    }
    goto(key) {
        document.getElementById(`tpt-help-${key}`)?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    print() {
        window.print();
    }
}

registry.category("actions").add("tpt_ui.help", HelpPage);
