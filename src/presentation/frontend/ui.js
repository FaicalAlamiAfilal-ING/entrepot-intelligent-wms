/**
 * PIQ WMS v2 — Outils d'affichage partagés
 *
 * - esc()        : protège tout texte affiché dans la page
 * - toast()      : petit message en bas de l'écran
 * - dialog()     : fenêtre de confirmation dans la page (remplace alert/confirm)
 * - ACTIONS      : tout bouton <button data-act="nom"> lance ACTIONS.nom
 */

const ACTIONS = {};

const $ = (id) => document.getElementById(id);

function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (c) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    }[c]));
}

function setText(id, value) {
    const el = $(id);
    if (el) el.textContent = value;
}

function fmtDate(iso, withTime = true) {
    if (!iso) return '—';
    const options = { day: '2-digit', month: '2-digit' };
    if (withTime) Object.assign(options, { hour: '2-digit', minute: '2-digit' });
    else options.year = 'numeric';
    return new Date(iso).toLocaleString('fr-FR', options);
}

function fmtNumber(value, digits = 1) {
    return Number(value ?? 0).toLocaleString('fr-FR', { maximumFractionDigits: digits });
}

function plural(count, word) {
    return `${count} ${word}${count > 1 ? 's' : ''}`;
}

/** Date du jour + n jours au format AAAA-MM-JJ (heure locale) */
function isoDay(offset = 0) {
    const d = new Date();
    d.setDate(d.getDate() + offset);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

const STATUS = {
    pending_weighing: ['À peser', 'neutral'],
    conforming: ['Conforme', 'success'],
    conforming_override: ['Conforme', 'success'],
    non_conforming: ['Non conforme', 'danger'],
    non_conforming_pending_return: ['Zone rouge', 'danger'],
    in_stock: ['En stock', 'info'],
    exited: ['Sorti', 'neutral'],
    damaged: ['Endommagé', 'warning'],
    rejected: ['Renvoyé', 'neutral'],
};

function badge(status) {
    const [label, kind] = STATUS[status] || [status, 'neutral'];
    return `<span class="badge badge-${kind}">${esc(label)}</span>`;
}

const PROXIMITY = { LEFT: 'Loin', MIDDLE: 'Milieu', RIGHT: 'Près de la sortie', TEMP: 'Temporaire', RED_ZONE: 'Zone rouge' };

function occupancyColor(percent) {
    return percent >= 90 ? 'var(--red)' : percent >= 70 ? 'var(--yellow)' : 'var(--green)';
}

function emptyRow(columns, text) {
    return `<tr><td colspan="${columns}" class="empty-state">${esc(text)}</td></tr>`;
}

function toast(message, kind = 'success') {
    const el = document.createElement('div');
    el.className = `toast ${kind}`;
    el.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    el.textContent = message;
    $('toast-area').appendChild(el);
    while ($('toast-area').children.length > 3) $('toast-area').firstChild.remove();
    setTimeout(() => el.remove(), kind === 'error' ? 8000 : 5000);
}

/**
 * Fenêtre dans la page. `html` doit déjà être protégé avec esc().
 * Renvoie null si on annule, sinon les valeurs des champs (par leur attribut name).
 */
function dialog({ title, html = '', ok = 'Confirmer', cancel = 'Annuler', danger = false, onOpen, check }) {
    return new Promise((resolve) => {
        const previous = document.activeElement;
        const back = document.createElement('div');
        back.className = 'dialog-back';
        back.innerHTML = `
            <form class="dialog" role="dialog" aria-modal="true" aria-label="${esc(title)}">
                <h3>${esc(title)}</h3>
                <div class="dialog-body">${html}</div>
                <p class="dialog-error" role="alert"></p>
                <div class="dialog-actions">
                    ${cancel ? `<button type="button" class="btn" data-close>${esc(cancel)}</button>` : ''}
                    <button type="submit" class="btn ${danger ? 'btn-danger' : 'btn-primary'}">${esc(ok)}</button>
                </div>
            </form>`;
        const form = back.querySelector('form');
        const close = (value) => {
            document.removeEventListener('keydown', onKey);
            back.remove();
            previous?.focus?.();
            resolve(value);
        };
        const onKey = (e) => { if (e.key === 'Escape') close(null); };
        form.addEventListener('submit', (e) => {
            e.preventDefault();
            const values = Object.fromEntries(new FormData(form));
            const problem = check?.(values);
            if (problem) form.querySelector('.dialog-error').textContent = problem;
            else close(values);
        });
        back.addEventListener('click', (e) => {
            if (e.target === back || e.target.closest('[data-close]')) close(null);
        });
        document.addEventListener('keydown', onKey);
        document.body.appendChild(back);
        onOpen?.(form);
        (form.querySelector('input, select, textarea') || form.querySelector('[type=submit]')).focus();
    });
}

/** Lance une action de bouton : bouton bloqué pendant le travail, erreur affichée */
async function runAction(name, element) {
    if (element.dataset.busy) return;
    element.dataset.busy = '1';
    element.classList.add('busy');
    try {
        await ACTIONS[name](element.dataset, element);
    } catch (error) {
        console.error(name, error);
        toast(error.message || 'Erreur inattendue', 'error');
    } finally {
        delete element.dataset.busy;
        element.classList.remove('busy');
    }
}

document.addEventListener('click', (e) => {
    const element = e.target.closest('[data-act]');
    if (!element) return;
    e.preventDefault();
    runAction(element.dataset.act, element);
});

document.addEventListener('submit', (e) => {
    const name = e.target.dataset?.submit;
    if (!name) return;
    e.preventDefault();
    runAction(name, e.target);
});
