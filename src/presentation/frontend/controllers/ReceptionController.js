/**
 * Réception : bon de commande (BC), livraison simulée du fournisseur, saisie à la main
 */
class ReceptionController {
    loadForm() {
        const input = $('bc-date');
        input.min = isoDay();
        if (!input.value) input.value = isoDay(7);
        this.showBidonCount();
    }

    showBidonCount() {
        const kg = Number($('bc-qty').value);
        const count = Math.ceil(kg / 30);
        setText('bc-count', kg > 0
            ? `Soit ${plural(count, 'bidon')} de 30 kg (${count * 30} kg, toujours des bidons entiers).`
            : 'Un bidon = 30 kg. La quantité est arrondie au bidon supérieur.');
    }

    async loadOrders(selected = this.lastOrder) {
        this.orders = await api.getBCList();
        const options = this.orders.map((o) => `<option value="${esc(o.commande_id)}">${esc(o.bc_reference)} — `
            + `${plural(o.quantity_expected_bidons, 'bidon')}, prévu le ${fmtDate(o.date_souhaitee, false)}</option>`).join('');
        for (const id of ['send-bc-ref', 'manual-bc-ref']) {
            $(id).innerHTML = options || '<option value="">Aucune commande en attente de livraison</option>';
            $(id).disabled = !options;
            if (this.orders.some((o) => o.commande_id === selected)) $(id).value = selected;
        }
        $('bl-date').value ||= isoDay();
        this.fillManualCount();
    }

    fillManualCount() {
        const order = this.orders.find((o) => o.commande_id === $('manual-bc-ref').value);
        $('manual-count').value = order ? order.quantity_expected_bidons : '';
        this.showCheck('');
    }

    manualBody() {
        const order = $('manual-bc-ref').value;
        const count = Number($('manual-count').value);
        if (!order) throw new Error('Aucune commande en attente de livraison');
        if (!(count >= 1 && count <= 1000)) throw new Error('Le nombre de bidons doit être entre 1 et 1000');
        return [order, $('bl-date').value, Array.from({ length: count }, () => ({ poids_declare_kg: 30 }))];
    }

    showCheck(text, kind = 'success') {
        $('manual-check').textContent = text;
        $('manual-check').className = text ? `response-message ${kind}` : '';
    }

    showDelivery(result) {
        const { date_comparison: date, bidon_comparison: count } = result;
        this.file = result.filename;
        $('bl-comparison').style.display = 'block';
        setText('comp-bc-ref', result.bc_reference);
        setText('comp-bc-date', fmtDate(`${date.bc_expected}T00:00`, false));
        setText('comp-bc-count', count.bc_expected_count);
        setText('comp-bl-ref', result.bl_reference);
        setText('comp-bl-date', fmtDate(`${date.bl_actual}T00:00`, false));
        setText('comp-bl-count', count.bl_received_count);
        $('delivery-status').textContent = date.display;
        $('delivery-status').className = `delivery-line ${date.color}`;
        $('bidon-status').textContent = count.display;
        $('bidon-status').className = `delivery-line ${count.status === 'match' ? 'green' : 'red'}`;
    }
}

const receptionController = new ReceptionController();
$('bc-qty').addEventListener('input', () => receptionController.showBidonCount());
$('manual-bc-ref').addEventListener('change', () => receptionController.fillManualCount());

ACTIONS.createOrder = async () => {
    const result = await api.createBC($('bc-date').value, Number($('bc-qty').value));
    receptionController.lastOrder = result.commande_id;
    $('create-bc-success-actions').style.display = 'block';
    setText('created-bc', `Bon de commande ${result.bc_reference} créé : ${fmtNumber(result.quantity_expected_kg)} kg.`);
    $('bc-qty').value = '';
    receptionController.showBidonCount();
    toast('Bon de commande créé');
};

ACTIONS.sendOrder = async () => {
    const id = $('send-bc-ref').value;
    if (!id) throw new Error('Aucune commande en attente de livraison : créez d\'abord un bon de commande');
    const result = await api.sendBCToSupplier(id);
    receptionController.showDelivery(result);
    toast(`Livraison ${result.bl_reference} reçue`);
    await receptionController.loadOrders();
};

ACTIONS.downloadBL = async () => {
    await api.download(`/api/v1/reception/download-bl/${encodeURIComponent(receptionController.file)}`, receptionController.file);
    toast('Bon de livraison téléchargé');
};

ACTIONS.downloadTemplate = async () => {
    const id = $('manual-bc-ref').value;
    if (!id) throw new Error('Aucune commande en attente de livraison');
    const { download_url: url, filename } = await api.generateBLExcel(id);
    await api.download(url, filename);
    toast('Modèle Excel téléchargé');
};

ACTIONS.checkDelivery = async () => {
    const result = await api.validateBL(...receptionController.manualBody());
    const text = `${result.date_validation.display}. ${result.bidon_validation.display}.`;
    receptionController.showCheck(
        result.is_valid ? text : `${text} À vérifier avant d'enregistrer : ${result.warnings.join(' ; ')}`,
        result.is_valid ? 'success' : 'error'
    );
};

ACTIONS.saveDelivery = async () => {
    const body = receptionController.manualBody();
    const check = await api.validateBL(...body);
    if (check.warnings.length) {
        const sure = await dialog({
            title: 'Enregistrer cette livraison ?', ok: 'Enregistrer',
            html: `<p>Différences avec la commande :</p><ul>${check.warnings.map((w) => `<li>${esc(w)}</li>`).join('')}</ul>`
        });
        if (!sure) return;
    }
    const result = await api.uploadBL(...body);
    toast(`Livraison ${result.bl_reference} enregistrée : ${plural(body[2].length, 'bidon')} à peser`);
    await receptionController.loadOrders();
};
