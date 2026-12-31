/**
 * Surveillance : capteurs simulés, alertes, déplacement des bidons, zone temporaire Z00
 */
const ZONES = ['Z01', 'Z02', 'Z03', 'Z04', 'Z05', 'Z06'];
const SENSORS = [
    ['temperature_c', 'temperature_ok', 'Temp.', '°C', '18 à 23'],
    ['humidity_percent', 'humidity_ok', 'Humidité', '%', '45 à 55'],
    ['luminosity_lux', 'luminosity_ok', 'Lumière', 'lux', '300 à 700'],
];
const SEVERITY = { low: ['Faible', 'neutral'], medium: ['Moyenne', 'warning'], high: ['Haute', 'danger'], critical: ['Critique', 'danger'] };
const isNormal = (r) => r.temperature_ok && r.humidity_ok && r.luminosity_ok;

class MonitoringController {
    async load() {
        const [latest, active, recent, z00, simulator] = await Promise.all([
            api.getLatestReadings(), api.getAlerts(), api.getAlerts(false),
            api.getTempZoneStatus(), api.getSimulatorStatus(), this.loadHistory()
        ]);
        this.renderZones(latest.readings);
        this.renderAlerts(active.alerts);
        this.renderClosed(recent.alerts.filter((a) => a.status === 'resolved').slice(0, 5));
        this.renderTempZone(z00);
        this.renderSimulator(simulator);
    }

    renderZones(readings) {
        setText('realtime-normal-zones', `${Object.values(readings).filter((r) => r && isNormal(r)).length}/6`);
        for (const zone of ZONES) {
            const r = readings[zone];
            const state = !r ? '' : isNormal(r) ? 'normal' : 'anomaly';
            $(`zone-${zone}-card`).innerHTML = `<div class="monitor-zone-card ${state}">
                <div class="monitor-zone-header"><span class="monitor-zone-name">${zone}</span>
                    <span class="monitor-status ${state}">${!r ? 'Pas de mesure' : state === 'normal' ? 'Normal' : 'Anomalie'}</span></div>
                <div class="monitor-readings">${SENSORS.map(([key, ok, label, unit, range]) => `
                    <div class="reading-box ${r ? (r[ok] ? 'ok' : 'bad') : ''}">
                        <div class="reading-label">${label}</div>
                        <div class="reading-value">${r ? fmtNumber(r[key]) : '—'}</div>
                        <div class="reading-range">${range} ${unit}</div>
                    </div>`).join('')}</div>
                <div class="monitor-zone-footer"><span class="monitor-timestamp">${r ? fmtDate(r.timestamp) : ''}</span>
                    <button class="btn btn-xs" data-act="measure" data-zone="${zone}">Mesurer</button></div>
            </div>`;
        }
    }

    renderAlerts(alerts) {
        this.alerts = alerts;
        setText('realtime-active-alerts', alerts.length);
        $('active-alerts-container').innerHTML = alerts.map((a) => {
            const [label, kind] = SEVERITY[a.severity] || [a.severity, 'neutral'];
            const id = esc(a.alert_id);
            const buttons = a.sheltered_in_z00
                ? '<span class="text-xs">Bidons à l\'abri en Z00</span>'
                : `${a.bidon_count ? `<button class="btn btn-primary btn-sm" data-act="relocate" data-id="${id}">Déplacer ${plural(a.bidon_count, 'bidon')}</button>` : ''}
                   <button class="btn btn-sm" data-act="closeAlert" data-id="${id}">Clôturer</button>`;
            return `<div class="alert-item ${['high', 'critical'].includes(a.severity) ? 'critical' : ''}">
                <div><div class="alert-zone">${esc(a.zone_id)} <span class="badge badge-${kind}">${esc(label)}</span></div>
                    <div class="alert-type">${esc(a.message || a.alert_type)}</div>
                    <div class="alert-time">Depuis le ${fmtDate(a.created_at)}</div></div>
                <div class="alert-buttons">${buttons}</div>
            </div>`;
        }).join('') || '<div class="empty-state">Aucune alerte en cours</div>';
    }

    renderClosed(alerts) {
        $('closed-alerts').innerHTML = alerts.map((a) => `<div class="incident-item">${fmtDate(a.resolved_at)} — `
            + `<strong>${esc(a.zone_id)}</strong> ${esc(a.message || '')} → ${esc(a.resolution || 'clôturée')}</div>`).join('') || 'Aucune';
    }

    async loadHistory() {
        const { readings } = await api.getSensorHistory($('sensor-zone-select').value, 20);
        const cell = (r, key, ok) => `<td class="${r[ok] ? '' : 'text-red font-bold'}">${fmtNumber(r[key])}</td>`;
        $('sensor-history-body').innerHTML = readings.map((r) => `<tr><td>${fmtDate(r.timestamp)}</td>
            ${SENSORS.map(([key, ok]) => cell(r, key, ok)).join('')}
            <td><span class="badge badge-${isNormal(r) ? 'success' : 'danger'}">${isNormal(r) ? 'Normal' : 'Anomalie'}</span></td></tr>`
        ).join('') || emptyRow(5, 'Pas encore de mesure pour cette zone');
    }

    renderTempZone(z00) {
        clearInterval(this.countdown);
        $('temp-zone-card').style.display = z00.is_active ? 'block' : 'none';
        if (!z00.is_active) return;
        setText('z00-bidon-count', z00.bidon_count);
        setText('z00-extensions', `${z00.extensions_used} / ${z00.extensions_limit}`);
        setText('z00-original-zone', z00.original_zone_id);
        $('extend-z00-btn').disabled = z00.limit_reached;
        const end = Date.now() + z00.remaining_seconds * 1000;
        const tick = () => {
            const left = Math.max(0, Math.round((end - Date.now()) / 1000));
            setText('z00-remaining-time', `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`);
            setText('z00-message', left ? 'Vérifiez la lumière dans la zone, puis ramenez les bidons.'
                : `Temps écoulé : ramenez les bidons en ${z00.original_zone_id}.`);
            if (!left) clearInterval(this.countdown);
        };
        this.countdown = setInterval(tick, 1000);
        tick();
    }

    renderSimulator({ running, interval_seconds: seconds }) {
        $('start-simulator-btn').style.display = running ? 'none' : '';
        $('stop-simulator-btn').style.display = running ? '' : 'none';
        $('simulator-interval').disabled = running;
        setText('simulator-state', running ? `En marche : une mesure toutes les ${seconds} s.` : 'Arrêté.');
    }

    async measure(zones) {
        const problems = [];
        for (const zone of zones) {
            const result = await api.detectAnomalies(await api.simulateSensor(zone));
            problems.push(...result.anomalies.map((a) => `${zone} : ${a.message}`));
        }
        if (problems.length) toast(problems.join(' ; '), 'warning');
        else toast(zones.length > 1 ? 'Les 6 zones sont normales' : `${zones[0]} : mesure normale`);
        await this.load();
    }
}

const monitoringController = new MonitoringController();
$('sensor-zone-select').addEventListener('change', () =>
    monitoringController.loadHistory().catch((e) => toast(e.message, 'error')));

ACTIONS.measure = ({ zone }) => monitoringController.measure([zone]);
ACTIONS.measureAll = () => monitoringController.measure(ZONES);

ACTIONS.relocate = async ({ id }) => {
    const p = await api.proposeTarget(id);
    const answer = await dialog({
        title: `Déplacer ${plural(p.bidon_count, 'bidon')} de ${p.source_zone_id}`, ok: 'Déplacer',
        html: `<p>L'alerte sera clôturée après le déplacement.</p>
            <label for="target-zone">Zone d'arrivée (sans alerte, avec assez de place)</label>
            <select id="target-zone" name="zone">${p.zones_available.map((z) =>
                `<option value="${esc(z.zone_id)}">${esc(z.zone_id)} — places libres : ${z.available_capacity}${z.zone_id === p.proposed_zone ? ' (conseillée)' : ''}</option>`).join('')}</select>`
    });
    if (!answer) return;
    toast((await api.confirmRelocation(id, p.source_zone_id, answer.zone)).message);
    await monitoringController.load();
};

ACTIONS.closeAlert = async ({ id }) => {
    const alert = monitoringController.alerts.find((a) => a.alert_id === id);
    const answer = await dialog({
        title: 'Clôturer cette alerte ?', ok: 'Clôturer',
        html: `<p>${esc(alert.zone_id)} : ${esc(alert.message)}</p>
            <label for="close-note">Ce qui a été fait (facultatif)</label>
            <input type="text" id="close-note" name="note" maxlength="500" placeholder="Climatisation réglée">`
    });
    if (!answer) return;
    toast((await api.resolveAlert(id, answer.note.trim())).message);
    await monitoringController.load();
};

ACTIONS.startSimulator = async () => {
    toast((await api.startSimulator(Number($('simulator-interval').value))).message);
    setTimeout(() => { if (currentSection === 'monitoring') loadCurrentSection(); }, 1500);
};
ACTIONS.stopSimulator = async () => {
    toast((await api.stopSimulator()).message);
    await monitoringController.load();
};

ACTIONS.triggerLux = async () => {
    const result = await api.triggerLuxAnomaly($('trigger-zone-id').value, Number($('trigger-lux-value').value));
    toast(result.message, result.created ? 'success' : 'warning');
    await monitoringController.load();
    if (result.created) $('temp-zone-card').scrollIntoView({ behavior: 'smooth', block: 'center' });
};
ACTIONS.extendTemp = async () => {
    toast((await api.extendTempZone()).message);
    await monitoringController.load();
};
ACTIONS.resolveTemp = async () => {
    toast((await api.resolveTempZone()).message);
    await monitoringController.load();
};
