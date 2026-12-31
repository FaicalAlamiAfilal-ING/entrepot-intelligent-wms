/**
 * Pesée : balance simulée ou poids saisi à la main, puis décision
 */
const RESULTS_SHOWN = 100;

class WeighingController {
    async load() {
        const [pending, history] = await Promise.all([api.getPendingWeighing(), api.getWeighingHistory()]);
        this.pending = pending;
        this.history = history;
        this.renderPending();
        this.renderResults();
    }

    renderPending() {
        setText('pending-count', this.pending.length);
        $('start-weighing-btn').disabled = !this.running && !this.pending.length;
        $('pending-bidons-body').innerHTML = this.pending.map((b) => `<tr>
            <td class="text-mono">${esc(b.bidon_id)}</td><td>${esc(b.bc_id)}</td>
            <td>${fmtNumber(b.poids_declare_kg)}</td><td>${badge(b.status)}</td>
            <td><button class="btn btn-xs" data-act="weighOne" data-id="${esc(b.bidon_id)}">Saisir le poids</button></td>
        </tr>`).join('') || emptyRow(5, 'Aucun bidon à peser');
    }

    renderResults() {
        const onlyBad = $('results-filter').value === 'bad';
        const rows = this.history.filter((b) => !onlyBad || !b.is_conforme);
        const waiting = this.history.filter((b) => b.statut === 'non_conforming').length;
        $('red-zone-hint').hidden = !waiting;
        setText('red-zone-hint-text', `${plural(waiting, 'bidon')} hors tolérance à déplacer en zone rouge.`);
        setText('results-count', rows.length > RESULTS_SHOWN ? `${RESULTS_SHOWN} derniers sur ${rows.length}` : plural(rows.length, 'bidon'));
        $('weighing-results-body').innerHTML = rows.slice(0, RESULTS_SHOWN).map((b) => {
            const undecided = ['conforming', 'non_conforming', 'conforming_override'].includes(b.statut);
            const manual = b.conformity_source && b.conformity_source !== 'auto';
            const gap = b.poids_reel_kg - b.poids_declare_kg;
            return `<tr>
                <td class="text-mono">${esc(b.bidon_id)}</td>
                <td>${fmtNumber(b.poids_declare_kg)}</td>
                <td><strong>${fmtNumber(b.poids_reel_kg, 2)}</strong></td>
                <td class="${b.is_conforme ? '' : 'text-red'}">${gap > 0 ? '+' : ''}${fmtNumber(gap, 2)}</td>
                <td>${badge(b.statut)}${manual ? ` <span class="text-xs text-muted" title="${esc(b.conformity_reason)}">décision manuelle</span>` : ''}</td>
                <td>${undecided ? `<button class="btn btn-xs" data-act="decide" data-id="${esc(b.bidon_id)}">Décider</button>` : ''}</td>
            </tr>`;
        }).join('') || emptyRow(6, 'Aucun résultat');
    }

    /** Balance simulée : environ 6 bidons sur 100 sont hors tolérance */
    simulatedWeight(declared) {
        const gap = Math.random() < 0.06
            ? (Math.random() < 0.5 ? -1 : 1) * (0.03 + Math.random() * 0.04)
            : (Math.random() - 0.5) * 0.036;
        return Math.round(declared * (1 + gap) * 100) / 100;
    }

    progress(done, total) {
        $('weighing-progress-container').style.display = total ? 'block' : 'none';
        $('progress-text').style.display = total ? 'block' : 'none';
        $('progress-bar').style.width = total ? `${100 * done / total}%` : '0';
        setText('progress-text', `${done} / ${total} bidons pesés`);
    }

    /** Valide les commandes dont tous les bidons sont pesés */
    async confirmFinished(orderIds) {
        const left = new Set((await api.getPendingWeighing()).map((b) => b.cmd_id));
        for (const id of new Set(orderIds)) {
            if (!left.has(id)) await api.confirmWeighingResults(id);
        }
    }
}

const weighingController = new WeighingController();
$('results-filter').addEventListener('change', () => weighingController.renderResults());

// Le bouton sert à démarrer puis à arrêter : il ne doit pas rester bloqué
$('start-weighing-btn').addEventListener('click', async (e) => {
    const c = weighingController;
    if (c.running) { c.running = false; return; }
    const button = e.currentTarget;
    const queue = [...c.pending];
    let done = 0;
    c.running = true;
    button.textContent = 'Arrêter la pesée';
    try {
        c.progress(0, queue.length);
        for (const bidon of queue) {
            if (!c.running) break;
            await api.simulateWeight(bidon.bidon_id, c.simulatedWeight(bidon.poids_declare_kg));
            c.progress(++done, queue.length);
        }
        await c.confirmFinished(queue.slice(0, done).map((b) => b.cmd_id));
        toast(`Pesée ${done < queue.length ? 'arrêtée' : 'terminée'} : ${plural(done, 'bidon')}`);
    } catch (error) {
        toast(error.message, 'error');
    } finally {
        c.running = false;
        button.textContent = 'Peser tous les bidons (balance simulée)';
        c.progress(0, 0);
        await loadCurrentSection();
    }
});

ACTIONS.weighOne = async ({ id }) => {
    const bidon = weighingController.pending.find((b) => b.bidon_id === id);
    const answer = await dialog({
        title: `Poids du bidon ${id}`, ok: 'Enregistrer',
        html: `<label for="weight-input">Poids mesuré (kg)</label>
            <input type="number" id="weight-input" name="weight" step="0.01" min="0.01" max="100" required value="${bidon.poids_declare_kg}">
            <p class="text-xs text-muted mt-sm">Accepté entre ${fmtNumber(bidon.poids_declare_kg * 0.975, 2)} et ${fmtNumber(bidon.poids_declare_kg * 1.025, 2)} kg.</p>`
    });
    if (!answer) return;
    await api.simulateWeight(id, Number(answer.weight));
    await weighingController.confirmFinished([bidon.cmd_id]);
    toast(`Bidon ${id} pesé`);
    await weighingController.load();
};

ACTIONS.decide = async ({ id }) => {
    const bidon = weighingController.history.find((b) => b.bidon_id === id);
    const answer = await dialog({
        title: `Décision sur ${id}`, ok: 'Enregistrer',
        html: `<p>Poids réel : <strong>${fmtNumber(bidon.poids_reel_kg, 2)} kg</strong> pour ${fmtNumber(bidon.poids_declare_kg)} kg déclarés.</p>
            <label for="decision">Décision</label>
            <select id="decision" name="status">
                <option value="conforming" ${bidon.is_conforme ? '' : 'selected'}>Accepter le bidon</option>
                <option value="non_conforming" ${bidon.is_conforme ? 'selected' : ''}>Refuser le bidon</option>
            </select>
            <label for="decision-reason" class="mt-sm">Raison (20 caractères minimum)</label>
            <textarea id="decision-reason" name="reason" maxlength="500"></textarea>`,
        check: ({ reason }) => reason.trim().length < 20 && 'La raison doit contenir au moins 20 caractères.'
    });
    if (!answer) return;
    toast((await api.overrideWeighing(id, answer.status, answer.reason.trim())).message);
    await weighingController.load();
};
