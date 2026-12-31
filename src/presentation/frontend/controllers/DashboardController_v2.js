/**
 * Tableau de bord : une seule lecture (/dashboard/summary) remplit toutes les cartes
 */
class DashboardController {
    async load() {
        const data = await api.getDashboard();
        this.activity = data.activity;
        this.renderKpis(data.kpi);
        this.renderZones(data.zones);
        this.renderRedZone(data.red_zone);
        this.renderFifo(data.fifo);
        this.renderPipeline(data);
        this.renderDamages(data.damages);
        this.renderSensors(data);
        this.renderActivity();
    }

    renderKpis(kpi) {
        setText('kpi-stock', kpi.stock_count);
        setText('kpi-stock-kg', `${fmtNumber(kpi.stock_kg, 0)} kg`);
        setText('kpi-nc', kpi.red_zone_count);
        setText('kpi-damaged', kpi.damaged_count);
        setText('kpi-occupancy', `${fmtNumber(kpi.occupancy_percent)} %`);
        setText('overview-capacity-used', kpi.capacity_used);
        setText('overview-capacity-total', kpi.capacity_total);
        setText('kpi-exit-today', kpi.exits_today);
        setText('exit-lead-time', kpi.average_days_in_stock === null ? '—' : `${fmtNumber(kpi.average_days_in_stock)} j`);
        setText('todo-weighing', kpi.waiting_weighing);
        setText('todo-placement', kpi.waiting_placement);
        setText('todo-conformity', kpi.conformity_percent === null ? '—' : `${fmtNumber(kpi.conformity_percent)} %`);
    }

    renderZones(zones) {
        const rows = zones.filter((z) => z.zone_id !== 'Z07').sort((a, b) => a.zone_id.localeCompare(b.zone_id));
        $('stock-zones-body').innerHTML = rows.map((z) => {
            const percent = Math.round(100 * z.capacity_used / z.capacity_total);
            const color = occupancyColor(percent);
            const [label, kind] = percent >= 100 ? ['Pleine', 'danger'] : percent >= 70 ? ['Presque pleine', 'warning']
                : percent ? ['Disponible', 'success'] : ['Vide', 'neutral'];
            return `<tr>
                <td><strong>${esc(z.zone_id)}</strong></td>
                <td>${z.bidon_count}</td>
                <td>${fmtNumber(z.total_weight_real)}</td>
                <td><div class="flex items-center gap-sm">
                    <div class="occupancy-bar-track"><div class="occupancy-bar-fill" style="width:${percent}%;background:${color}"></div></div>
                    <span>${percent} %</span></div></td>
                <td>${esc(PROXIMITY[z.proximity] || z.proximity)}</td>
                <td><span class="badge badge-${kind}">${label}</span></td>
            </tr>`;
        }).join('');
    }

    list(id, items, empty) {
        $(id).innerHTML = items.length ? items.join('') : `<li class="no-bullet">${esc(empty)}</li>`;
    }

    renderRedZone(red) {
        setText('z07-count', red.count);
        setText('z07-avg-days', red.average_days === null ? '—' : fmtNumber(red.average_days));
        this.list('z07-top-reasons', red.top_reasons.map((r) => `<li>${esc(r.reason)} (${r.count})</li>`), 'Zone rouge vide');
    }

    renderFifo(fifo) {
        const line = (b) => `<div class="fifo-line"><span class="text-mono">${esc(b.bidon_id)}</span>
            <span>${esc(b.zone_id)}</span><span>${fmtNumber(b.poids_kg)} kg</span><span>${b.days} j</span></div>`;
        const empty = '<div class="empty-state">Aucun bidon en stock</div>';
        $('fifo-oldest-by-zone').innerHTML = fifo.oldest_by_zone.map(line).join('') || empty;
        $('fifo-next-10').innerHTML = fifo.next.map(line).join('') || empty;
    }

    renderPipeline({ pipeline, kpi }) {
        const columns = { 'a-sortir': pipeline.pending_exit, 'en-prep': pipeline.in_preparation, sorti: pipeline.exited_today };
        for (const [name, column] of Object.entries(columns)) {
            setText(`kanban-${name}-count`, column.count);
            setText(`kanban-${name}-weight`, fmtNumber(column.kg));
        }
        setText('exit-today', kpi.exits_today);
        setText('exit-week', kpi.exits_week);
    }

    renderDamages(damages) {
        setText('damage-endommage-count', damages.in_warehouse);
        setText('damage-sorti-endommage-count', damages.after_exit);
        const max = Math.max(1, ...damages.trend.map((d) => d.count));
        $('damage-sparkline').innerHTML = damages.trend.map((d) =>
            `<div class="sparkline-bar" style="height:${d.count ? 100 * d.count / max : 5}%" title="${fmtDate(`${d.date}T00:00`, false)} : ${d.count}"></div>`
        ).join('');
        $('damage-recent-list').innerHTML = damages.recent.map((d) => `<div class="incident-item">
            <strong class="text-mono">${esc(d.bidon_id)}</strong> — ${esc(d.reason)} <span class="text-muted">(${fmtDate(d.date)})</span></div>`
        ).join('') || 'Aucun dommage';
        this.list('damage-top-causes', damages.top_reasons.map((r) => `<li>${esc(r.reason)} (${r.count})</li>`), 'Aucun dommage');
    }

    renderSensors({ sensors, temp_zone: z00, active_alerts: alerts }) {
        for (const [zone, reading] of Object.entries(sensors)) {
            const chip = $(`sensor-${zone.toLowerCase()}-chip`);
            const ok = reading && reading.temperature_ok && reading.humidity_ok && reading.luminosity_ok;
            chip.className = `sensor-chip ${reading ? (ok ? 'ok' : 'bad') : ''}`;
            chip.textContent = reading ? `${zone} : ${fmtNumber(reading.temperature_c)} °C` : `${zone} : —`;
            chip.title = reading ? `${reading.humidity_percent} % d'humidité, ${reading.luminosity_lux} lux` : 'Pas encore de mesure';
        }
        setText('dashboard-alerts', alerts ? `${plural(alerts, 'alerte')} en cours` : 'Aucune alerte');
        $('z00-status-pill').style.display = z00.is_active ? 'block' : 'none';
        setText('z00-pill-count', z00.bidon_count);
        setText('z00-pill-time', z00.expired ? 'temps écoulé' : `${Math.ceil((z00.remaining_seconds || 0) / 60)} min restante(s)`);
    }

    renderActivity() {
        const filter = $('activity-filter').value;
        const icons = { weighing: '⚖', reception: '⬇', placement: '▦', sortie: '⬆', damage: '✖', alert: '!' };
        const lines = (this.activity || []).filter((a) => filter === 'all' || a.type === filter).slice(0, 15);
        $('activity-timeline').innerHTML = lines.map((a) => `<div class="activity-item">
            <div class="activity-icon ${a.ok ? '' : 'text-red'}">${icons[a.type] || '•'}</div>
            <div><div class="activity-time">${fmtDate(a.timestamp)}</div><div class="activity-desc">${esc(a.text)}</div></div>
        </div>`).join('') || '<div class="empty-state">Aucune activité</div>';
    }
}

const dashboardController = new DashboardController();
$('activity-filter').addEventListener('change', () => dashboardController.renderActivity());
