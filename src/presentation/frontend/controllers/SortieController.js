/**
 * Sortie : choix FIFO, tableau Kanban (à sortir → en préparation → sorti), dommages
 */
const STOCK_SHOWN = 100;

class SortieController {
    selected = new Set();

    async load() {
        const [board, report, damages] = await Promise.all([api.getKanbanBoard(), api.getSortieReport(), api.listDamages()]);
        this.available = board.available;
        this.columns = board.columns;
        const ids = new Set(this.available.map((b) => b.bidon_id));
        this.selected = new Set([...this.selected].filter((id) => ids.has(id)));
        this.renderStock();
        this.renderBoard();
        this.renderReport(report);
        this.renderDamages(damages);
        $('stock-ids').innerHTML = [...this.available, ...board.columns.exited].map((b) => `<option value="${esc(b.bidon_id)}">`).join('');
        $('damage-operator-id').value = api.getUser().username;
    }

    renderStock() {
        const shown = this.available.slice(0, STOCK_SHOWN);
        $('empty-sortie-message').style.display = shown.length ? 'none' : 'block';
        $('kanban-table').style.display = shown.length ? '' : 'none';
        setText('stock-shown', this.available.length > STOCK_SHOWN
            ? `${STOCK_SHOWN} plus anciens sur ${this.available.length}` : plural(this.available.length, 'bidon'));
        $('tbody-sortie').innerHTML = shown.map((b) => `<tr>
            <td class="check-cell"><input type="checkbox" data-pick="${esc(b.bidon_id)}" aria-label="Choisir ${esc(b.bidon_id)}" ${this.selected.has(b.bidon_id) ? 'checked' : ''}></td>
            <td class="text-mono">${esc(b.bidon_id)}</td><td>${esc(b.bc_reference)}</td><td>${esc(b.zone_id)}</td>
            <td>${fmtNumber(b.poids_reel_kg, 2)} kg</td><td>${fmtDate(b.date_placement)}</td>
        </tr>`).join('');
        this.renderSelection();
    }

    renderSelection() {
        const chosen = this.available.filter((b) => this.selected.has(b.bidon_id));
        setText('selected-count', chosen.length);
        setText('selected-kg', fmtNumber(chosen.reduce((sum, b) => sum + b.poids_reel_kg, 0)));
        for (const id of ['btn-to-board', 'btn-clear']) $(id).disabled = !chosen.length;
        $('select-all-sortie').checked = !!chosen.length && chosen.length === Math.min(this.available.length, STOCK_SHOWN);
    }

    renderBoard() {
        const step = {
            pending_exit: ['kanban-pending', [['prepare', 'Préparer'], ['putBack', 'Retirer']]],
            in_preparation: ['kanban-prep', [['exit', 'Sortir'], ['putBack', 'Retirer']]],
            exited: ['kanban-done', []],
        };
        for (const [name, [target, buttons]] of Object.entries(step)) {
            const items = this.columns[name];
            const kg = items.reduce((sum, b) => sum + b.poids_reel_kg, 0);
            setText(`${target}-total`, `${items.length} · ${fmtNumber(kg)} kg`);
            const all = $(`${target}-all`);
            if (all) all.disabled = !items.length;
            $(target).innerHTML = items.slice(0, STOCK_SHOWN).map((b) => `<div class="kanban-item">
                <div class="text-mono">${esc(b.bidon_id)}</div>
                <div class="text-xs text-muted">${esc(b.zone_id)} · ${fmtNumber(b.poids_reel_kg, 2)} kg${b.exited_at ? ` · ${fmtDate(b.exited_at)}` : ''}</div>
                ${buttons.length ? `<div class="flex gap-sm mt-sm">${buttons.map(([act, label]) =>
                    `<button class="btn btn-xs" data-act="${act}" data-id="${esc(b.bidon_id)}">${label}</button>`).join('')}</div>` : ''}
            </div>`).join('') || '<div class="empty-state">Vide</div>';
        }
    }

    renderReport(report) {
        setText('report-total', `${plural(report.total, 'bidon')}, ${fmtNumber(report.total_kg)} kg au total`);
        $('sortie-report-container').innerHTML = report.items.length ? `<table class="table"><thead><tr>
            <th>Bidon</th><th>Commande</th><th>Zone</th><th>Poids</th><th>Sorti le</th><th></th></tr></thead><tbody>
            ${report.items.map((b) => `<tr><td class="text-mono">${esc(b.bidon_id)}</td><td>${esc(b.bc_reference)}</td>
                <td>${esc(b.zone_id)}</td><td>${fmtNumber(b.poids_reel_kg, 2)} kg</td><td>${fmtDate(b.exited_at)}</td>
                <td><button class="btn btn-xs" data-act="bidonHistory" data-id="${esc(b.bidon_id)}">Parcours</button></td></tr>`).join('')}
            </tbody></table>` : '<div class="empty-state">Aucune sortie</div>';
    }

    renderDamages(damages) {
        $('damage-list-container').innerHTML = damages.items.map((d) => `<div class="damage-list-item">
            <div class="damage-list-item-header"><span class="damage-bidon-id">${esc(d.bidon_id)}</span>
                <span class="damage-status-badge">${d.after_exit ? 'Endommagé après sortie' : 'Endommagé en stock'}</span></div>
            <div class="damage-reason">${esc(d.reason)}</div>
            <div class="damage-meta"><span>Zone : ${esc(d.zone_id || '—')}</span><span>${fmtDate(d.updated_at)}</span>
                <button class="btn btn-xs" data-act="bidonHistory" data-id="${esc(d.bidon_id)}">Parcours</button></div>
        </div>`).join('') || '<div class="empty-state">Aucun dommage signalé</div>';
    }

    async move(ids, status) {
        toast((await api.updateKanbanStatus(ids, status)).message);
        await this.load();
    }

    async leave(ids) {
        const sure = await dialog({
            title: `Confirmer la sortie de ${plural(ids.length, 'bidon')} ?`, ok: 'Confirmer la sortie',
            html: '<p>Les bidons quittent l\'entrepôt et leurs places deviennent libres.</p>'
        });
        if (!sure) return;
        toast((await api.confirmSortie(ids)).message);
        await this.load();
    }

    columnIds(name) {
        return this.columns[name].map((b) => b.bidon_id);
    }
}

const sortieController = new SortieController();

$('tbody-sortie').addEventListener('change', (e) => {
    const id = e.target.dataset.pick;
    if (!id) return;
    sortieController.selected[e.target.checked ? 'add' : 'delete'](id);
    sortieController.renderSelection();
});
$('select-all-sortie').addEventListener('change', (e) => {
    sortieController.selected = new Set(e.target.checked
        ? sortieController.available.slice(0, STOCK_SHOWN).map((b) => b.bidon_id) : []);
    sortieController.renderStock();
});
document.querySelectorAll('.sub-tab-btn').forEach((btn) => btn.addEventListener('click', () => {
    document.querySelectorAll('.sub-tab-btn').forEach((b) => b.classList.toggle('active', b === btn));
    document.querySelectorAll('.sub-section').forEach((s) =>
        s.classList.toggle('active', s.id === `sortie-${btn.dataset.subtab}-subsection`));
}));

ACTIONS.selectFifo = async () => {
    const result = await api.selectBidonsFifo(Number($('sortie-target-kg').value), $('sortie-atelier').value.trim() || 'Production');
    await sortieController.load();
    sortieController.selected = new Set(result.selected_bidon_ids);
    sortieController.renderStock();
    $('fifo-selection-info').style.display = 'block';
    setText('fifo-selection-info', `${result.message}. Vérifiez la sélection puis mettez-la dans « À sortir ».`);
};
ACTIONS.toBoard = async () => {
    await sortieController.move([...sortieController.selected], 'pending_exit');
    $('fifo-selection-info').style.display = 'none';
};
ACTIONS.clearSelection = () => {
    sortieController.selected.clear();
    sortieController.renderStock();
    $('fifo-selection-info').style.display = 'none';
};
ACTIONS.prepare = ({ id }) => sortieController.move([id], 'in_preparation');
ACTIONS.prepareAll = () => sortieController.move(sortieController.columnIds('pending_exit'), 'in_preparation');
ACTIONS.putBack = ({ id }) => sortieController.move([id], 'available');
ACTIONS.exit = ({ id }) => sortieController.leave([id]);
ACTIONS.exitAll = () => sortieController.leave(sortieController.columnIds('in_preparation'));

ACTIONS.reportDamage = async () => {
    const result = await api.reportDamage($('damage-bidon-id-manual').value.trim(), $('damage-reason').value.trim());
    toast(result.message);
    $('damage-bidon-id-manual').value = '';
    $('damage-reason').value = '';
    await sortieController.load();
};
ACTIONS.bidonHistory = async ({ id }) => {
    const { steps } = await api.getBidonHistory(id);
    await dialog({
        title: `Parcours de ${id}`, ok: 'Fermer', cancel: null,
        html: `<ol class="bidon-steps">${steps.map((s) => `<li><strong>${esc(s.step)}</strong> le ${fmtDate(s.date)}
            <span class="text-muted">${esc(s.detail || '')}</span></li>`).join('')}</ol>`
    });
};
