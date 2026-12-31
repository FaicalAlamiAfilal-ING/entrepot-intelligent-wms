/**
 * Placement : carte de l'entrepôt, rangement par livraison, zone rouge et retours
 */
class PlacementController {
    async load() {
        const [status, unplaced, placed, red, returns] = await Promise.all([
            api.getZoneStatus(), api.getUnplacedBidons(), api.getPlacedBidons(), api.getZ07NonConformes(), api.getReturns()
        ]);
        this.renderMap(status);
        this.renderUnplaced(Object.values(unplaced.bidons_by_bl), Object.values(status.zones));
        this.renderPlaced(Object.values(placed.bidons_by_bl));
        this.renderRedZone(red, returns.items);
    }

    renderMap({ zones: { Z07: red, ...zones } }) {
        const cards = Object.values(zones).sort((a, b) => a.zone_id.localeCompare(b.zone_id)).map((z) => {
            const percent = Math.round(100 * z.capacity_used / z.capacity_total);
            return `<div class="zone-card">
                <div class="zone-id">${esc(z.zone_id)}</div>
                <div class="zone-pct" style="color:${occupancyColor(percent)}">${percent} %</div>
                <div class="zone-detail">${z.bidon_count} / ${z.capacity_total} places</div>
                <div class="zone-detail">${fmtNumber(z.total_weight_real)} kg · ${esc(PROXIMITY[z.proximity] || '')}</div>
                <div class="zone-bar"><div class="zone-bar-fill" style="width:${percent}%;background:${occupancyColor(percent)}"></div></div>
            </div>`;
        });
        cards.push(`<div class="zone-card red">
            <div class="zone-id text-red">Z07</div>
            <div class="zone-pct text-red">${red.bidon_count}</div>
            <div class="zone-detail">zone rouge</div>
            <div class="zone-detail">${fmtNumber(red.total_weight_real)} kg non conformes</div>
        </div>`);
        $('warehouse-map').innerHTML = cards.join('');
    }

    renderUnplaced(groups, zones) {
        const free = zones.filter((z) => !['Z00', 'Z07'].includes(z.zone_id)).reduce((sum, z) => sum + z.capacity_left, 0);
        $('no-zone-available-card').style.display = groups.length && !free ? 'block' : 'none';
        $('unplaced-bidons-list').innerHTML = groups.map((g) => `<div class="bl-group">
            <div class="bl-group-header"><span class="bl-tag">${esc(g.bl_id)}</span>
                <button class="btn btn-primary btn-sm" data-act="place" data-bl="${esc(g.bl_id)}">Ranger</button></div>
            <div class="text-sm">${plural(g.total_bidons, 'bidon')} · ${fmtNumber(g.total_weight_real)} kg</div>
            <div class="text-xs text-muted">Commande ${esc(g.bc_id)}</div>
        </div>`).join('') || '<div class="empty-state">Tous les bidons acceptés sont rangés</div>';
    }

    renderPlaced(groups) {
        $('placed-bidons-list').innerHTML = groups.map((g) => `<div class="bl-group bl-placed">
            <div class="bl-group-header"><span class="bl-tag">${esc(g.bl_id)}</span>
                <button class="btn btn-sm" data-act="downloadQr" data-bl="${esc(g.bl_id)}">QR codes (ZIP)</button></div>
            <div class="text-sm">${plural(g.total_count, 'bidon')} · ${fmtNumber(g.total_weight)} kg · ${esc(g.zone)}</div>
            <details><summary class="text-xs">Voir les bidons</summary>
                ${g.bidons.map((b) => `<div class="fifo-line"><span class="text-mono">${esc(b.bidon_id)}</span>
                    <span>${esc(b.zone_id)}</span><span>${fmtNumber(b.poids_reel, 2)} kg</span>
                    <button class="btn btn-xs" data-act="showQr" data-id="${esc(b.bidon_id)}">QR</button></div>`).join('')}
            </details>
        </div>`).join('') || '<div class="empty-state">Aucun bidon rangé</div>';
    }

    renderRedZone(red, returns) {
        $('move-red-btn').disabled = !red.waiting_move;
        $('move-red-btn').textContent = red.waiting_move
            ? `Déplacer ${plural(red.waiting_move, 'bidon')} en zone rouge` : 'Rien à déplacer';
        $('z07-bidons-list').innerHTML = Object.values(red.grouped_by_bl).map((g) => `<div class="bl-group">
            <div class="bl-group-header"><span class="bl-tag">${esc(g.bl_id)}</span>
                <button class="btn btn-danger btn-sm" data-act="returnSupplier" data-bl="${esc(g.bl_id)}" data-count="${g.total_bidons}">Renvoyer au fournisseur</button></div>
            ${g.bidons.map((b) => `<div class="fifo-line"><span class="text-mono">${esc(b.bidon_id)}</span>
                <span>${fmtNumber(b.poids_reel, 2)} kg</span><span class="text-red">${b.offset_kg > 0 ? '+' : ''}${fmtNumber(b.offset_kg, 2)} kg</span>
                <span>${esc(b.conformity_reason || 'Poids hors tolérance')}</span></div>`).join('')}
        </div>`).join('') || '<div class="empty-state">Zone rouge vide</div>';
        $('returns-list').innerHTML = returns.map((r) => `<div class="incident-item">${fmtDate(r.date)} — `
            + `${plural(r.bidon_ids.length, 'bidon')} — ${esc(r.reason)}</div>`).join('') || 'Aucun retour';
    }
}

const placementController = new PlacementController();

ACTIONS.place = async ({ bl }) => {
    const p = await api.proposeZoneByBL(bl);
    const planText = p.allocation.map((a) => `${a.bidon_count} en ${a.zone_id}`).join(', ');
    const explain = (form) => {
        const zone = p.zones_available.find((z) => z.zone_id === form.zone.value);
        const rest = p.bidon_count - zone.available_capacity;
        const lines = [];
        if (zone.zone_id === p.proposed_zone) lines.push(`Proposition : ${planText}.`);
        else if (rest > 0) lines.push(`${zone.zone_id} n'a que ${plural(zone.available_capacity, 'place')} : le reste (${plural(rest, 'bidon')}) ira dans les autres zones.`);
        if (zone.open_alerts) lines.push(`Attention : ${plural(zone.open_alerts, 'alerte')} en cours dans ${zone.zone_id}.`);
        form.querySelector('#zone-explain').textContent = lines.join(' ');
    };
    const answer = await dialog({
        title: `Ranger ${plural(p.bidon_count, 'bidon')} de ${bl}`, ok: 'Ranger',
        html: `<label for="zone-choice">Zone (la plus proche de la sortie d'abord)</label>
            <select id="zone-choice" name="zone">${p.zones_available.filter((z) => z.available_capacity > 0).map((z) =>
                `<option value="${esc(z.zone_id)}" ${z.zone_id === p.proposed_zone ? 'selected' : ''}>${esc(z.zone_id)} — places libres : ${z.available_capacity}${z.zone_id === p.proposed_zone ? ' (conseillée)' : ''}</option>`).join('')}</select>
            <p id="zone-explain" class="text-sm mt-sm"></p>`,
        onOpen: (form) => {
            form.zone.addEventListener('change', () => explain(form));
            explain(form);
        }
    });
    if (!answer) return;
    toast((await api.confirmPlacementByBL(bl, answer.zone, p.proposal_id)).message);
    await placementController.load();
};

ACTIONS.downloadQr = async ({ bl }) => {
    await api.downloadQRCodes(bl);
    toast('QR codes téléchargés');
};

ACTIONS.showQr = async ({ id }) => {
    const qr = await api.getQrPreview(id);
    const answer = await dialog({
        title: `QR code ${id}`, ok: 'Télécharger', cancel: 'Fermer',
        html: `<img class="qr-image" src="${esc(qr.qr_code_data)}" alt="QR code du bidon ${esc(id)}">
            <p class="text-xs text-muted qr-text">${esc(qr.qr_content)}</p>`
    });
    if (!answer) return;
    const link = document.createElement('a');
    link.href = qr.qr_code_data;
    link.download = qr.qr_filename;
    link.click();
};

ACTIONS.moveRed = async () => {
    toast((await api.moveToRedZone()).message);
    await loadCurrentSection();
};

ACTIONS.returnSupplier = async ({ bl, count }) => {
    const answer = await dialog({
        title: `Renvoyer ${plural(Number(count), 'bidon')} au fournisseur ?`, ok: 'Renvoyer', danger: true,
        html: `<p>Les bidons de ${esc(bl)} quitteront la zone rouge.</p>
            <label for="return-reason">Raison (facultatif)</label>
            <input type="text" id="return-reason" name="reason" maxlength="500" placeholder="Poids hors tolérance">`
    });
    if (!answer) return;
    toast((await api.returnToSupplier(bl, answer.reason.trim())).message);
    await placementController.load();
};
