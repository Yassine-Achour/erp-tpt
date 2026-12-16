import { Component } from "@odoo/owl";
import { Dialog } from "@web/core/dialog/dialog";
import { registry } from "@web/core/registry";
import { user } from "@web/core/user";
import { getReportUrl } from "@web/webclient/actions/reports/utils";

/**
 * « Imprimer » (factures, devis, bons…) : le PDF s'ouvre d'abord en aperçu dans l'ERP.
 * La barre de l'aperçu propose ensuite d'imprimer ou de télécharger.
 * Le PDF est lu en ligne (/report/pdf, sans en-tête de téléchargement) : les gestionnaires
 * de téléchargement (IDM…) ne l'interceptent pas.
 */
export class TptPdfPreviewDialog extends Component {
    static template = "tpt_ui.PdfPreviewDialog";
    static components = { Dialog };
    static props = { title: String, url: String, close: Function };

    get viewerUrl() {
        return `/web/static/lib/pdfjs/web/viewer.html?file=${encodeURIComponent(this.props.url)}`;
    }
}

export function tptPdfUrl(action) {
    let url = getReportUrl(action, "pdf", user.context);
    if (!url.includes("?")) {
        url += `?context=${encodeURIComponent(JSON.stringify(user.context))}`;
    }
    return url;
}

async function pdfPreviewHandler(action, options, env) {
    if (action.report_type !== "qweb-pdf" || options?.tptNoPreview) {
        return false;
    }
    env.services.dialog.add(TptPdfPreviewDialog, {
        title: action.name || "Aperçu",
        url: tptPdfUrl(action),
    });
    return true;
}

registry.category("ir.actions.report handlers").add("tpt_pdf_preview", pdfPreviewHandler, { sequence: 1 });
