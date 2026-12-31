/**
 * PIQ WMS v2 - API Client
 * Handles all communication with the FastAPI backend
 * Includes JWT authentication
 */

class APIClient {
    constructor(baseURL = '') {
        this.baseURL = baseURL;
        this.tokenKey = 'wms_auth_token';
        this.userKey = 'wms_user';
        this.defaultHeaders = {
            'Content-Type': 'application/json',
        };
    }

    /**
     * Get stored token
     */
    getToken() {
        return localStorage.getItem(this.tokenKey);
    }

    /**
     * Get stored user info
     */
    getUser() {
        const userData = localStorage.getItem(this.userKey);
        return userData ? JSON.parse(userData) : null;
    }

    /**
     * Save token and user to localStorage
     */
    saveAuth(token, user) {
        localStorage.setItem(this.tokenKey, token);
        localStorage.setItem(this.userKey, JSON.stringify(user));
    }

    /**
     * Clear auth data (logout)
     */
    clearAuth() {
        localStorage.removeItem(this.tokenKey);
        localStorage.removeItem(this.userKey);
    }

    /**
     * Check if user is authenticated
     */
    isAuthenticated() {
        return !!this.getToken();
    }

    /**
     * Login user
     */
    async login(username, password) {
        const url = `${this.baseURL}/api/v1/auth/login`;
        const response = await fetch(url, {
            method: 'POST',
            headers: this.defaultHeaders,
            body: JSON.stringify({ username, password })
        });

        const data = await response.json();

        if (!response.ok) {
            throw {
                status: response.status,
                message: data.detail || 'Connexion impossible',
                data: data
            };
        }

        // Save token and user
        this.saveAuth(data.access_token, data.user);
        
        return data;
    }

    /**
     * Logout user (noted in the journal, then the token is forgotten)
     */
    async logout() {
        try {
            await this.request('/api/v1/auth/logout', 'POST');
        } catch { /* session déjà expirée : on sort quand même */ }
        this.clearAuth();
    }

    /**
     * Make HTTP request with authentication. Returns the Response object.
     */
    async send(endpoint, method = 'GET', data = null) {
        const options = { method, headers: { ...this.defaultHeaders } };
        const token = this.getToken();
        if (token) options.headers['Authorization'] = `Bearer ${token}`;
        if (method !== 'GET') options.body = JSON.stringify(data || {});

        let response;
        try {
            response = await fetch(`${this.baseURL}${endpoint}`, options);
        } catch {
            throw { status: 0, message: 'Serveur injoignable : vérifiez que l\'application est démarrée' };
        }
        if (!response.ok) {
            if (response.status === 401) {
                this.clearAuth();
                window.dispatchEvent(new CustomEvent('auth:logout'));
            }
            const body = await response.json().catch(() => ({}));
            const detail = Array.isArray(body.detail) ? body.detail.map((d) => d.msg).join(' ; ') : body.detail;
            throw { status: response.status, message: detail || `Erreur ${response.status}`, data: body };
        }
        return response;
    }

    async request(endpoint, method = 'GET', data = null) {
        return (await this.send(endpoint, method, data)).json();
    }

    get(path, params = {}) {
        const query = new URLSearchParams(params).toString();
        return this.request(`/api/v1${path}${query ? `?${query}` : ''}`);
    }

    post(path, data) {
        return this.request(`/api/v1${path}`, 'POST', data);
    }

    /**
     * Download a protected file (a simple link could not send the token)
     */
    async download(endpoint, fallbackName) {
        const response = await this.send(endpoint);
        const match = /filename="?([^";]+)"?/.exec(response.headers.get('Content-Disposition') || '');
        const url = URL.createObjectURL(await response.blob());
        const link = document.createElement('a');
        link.href = url;
        link.download = match ? match[1] : fallbackName;
        document.body.appendChild(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
        return link.download;
    }

    // ------------------------------------------------------------ Tableau de bord
    getDashboard() { return this.get('/dashboard/summary'); }

    // ------------------------------------------------------------ Réception
    createBC(expectedDate, quantity) {
        return this.post('/reception/create-bc', { quantity_kg: quantity, date_souhaitee: expectedDate });
    }
    sendBCToSupplier(commandeId) {
        return this.post('/reception/send-bc-to-supplier', { commande_id: commandeId });
    }
    uploadBL(commandeId, deliveryDate, bidonsData) {
        return this.post('/reception/upload-bl', {
            commande_id: commandeId, bl_date: deliveryDate, bidons_data: bidonsData
        });
    }
    validateBL(commandeId, blDate, bidonsData) {
        return this.post('/reception/validate-bl', {
            commande_id: commandeId, bl_date: blDate, bidons_data: bidonsData
        });
    }
    generateBLExcel(commandeId) {
        return this.post('/reception/generate-bl-excel', { commande_id: commandeId });
    }
    getBCList() { return this.get('/reception/bc-list'); }

    // ------------------------------------------------------------ Pesée
    simulateWeight(bidonId, realWeight) {
        return this.post('/weighing/simulate-weight', { bidon_id: bidonId, weight_kg: realWeight });
    }
    confirmWeighingResults(commandeId) {
        return this.post(`/weighing/operator-confirm-results?commande_id=${encodeURIComponent(commandeId)}`);
    }
    overrideWeighing(bidonId, status, reason) {
        return this.post('/weighing/override', { bidon_id: bidonId, status, reason });
    }
    getPendingWeighing() { return this.get('/weighing/pending'); }
    getWeighingHistory() { return this.get('/weighing/history'); }

    // ------------------------------------------------------------ Placement
    proposeZoneByBL(blId) { return this.post('/placement/propose-zone-by-bl', { bl_id: blId }); }
    confirmPlacementByBL(blId, zoneId, proposalId) {
        return this.post('/placement/confirm-placement-by-bl', {
            bl_id: blId, zone_id: zoneId, proposal_id: proposalId, allow_split: true
        });
    }
    moveToRedZone() { return this.post('/placement/initiate-return-procedure'); }
    returnToSupplier(blId, reason) {
        return this.post('/placement/return-to-supplier', { bl_id: blId || null, reason: reason || null });
    }
    getReturns() { return this.get('/placement/returns', { limit: 5 }); }
    getZoneStatus() { return this.get('/placement/warehouse-status'); }
    getUnplacedBidons() { return this.get('/placement/unplaced-by-bl'); }
    getPlacedBidons() { return this.get('/placement/placed-by-bl'); }
    getZ07NonConformes() { return this.get('/placement/z07-non-conformes'); }
    getQrPreview(bidonId) { return this.get('/placement/qr-preview', { bidon_id: bidonId }); }
    downloadQRCodes(blId) {
        return this.download(`/api/v1/placement/download-qr-codes?bl_id=${encodeURIComponent(blId)}`, `QR_${blId}.zip`);
    }

    // ------------------------------------------------------------ Surveillance
    simulateSensor(zoneId) { return this.post('/monitoring/simulate-sensor', { zone_id: zoneId }); }
    detectAnomalies(reading) {
        return this.post('/monitoring/detect-anomalies', {
            zone_id: reading.zone_id,
            temperature_c: reading.temperature_c,
            humidity_percent: reading.humidity_percent,
            luminosity_lux: reading.luminosity_lux,
            reading_id: reading.reading_id
        });
    }
    getLatestReadings() { return this.get('/monitoring/latest'); }
    getSensorHistory(zoneId, limit = 50) { return this.get('/monitoring/history', { zone_id: zoneId, limit }); }
    getAlerts(activeOnly = true) { return this.get('/monitoring/alerts', { active_only: activeOnly, limit: 30 }); }
    proposeTarget(alertId) { return this.get(`/monitoring/alerts/${encodeURIComponent(alertId)}/propose-target`); }
    resolveAlert(alertId, note) {
        return this.post(`/monitoring/alerts/${encodeURIComponent(alertId)}/resolve`, { note });
    }
    confirmRelocation(alertId, sourceZoneId, targetZoneId) {
        return this.post('/monitoring/confirm-relocation', {
            alert_id: alertId, source_zone_id: sourceZoneId, target_zone_id: targetZoneId
        });
    }
    triggerLuxAnomaly(zoneId, lux) {
        return this.post('/monitoring/trigger-lux-anomaly', { zone_id: zoneId, luminosity_lux: lux });
    }
    getTempZoneStatus() { return this.get('/monitoring/temp-zone/status'); }
    extendTempZone() { return this.post('/monitoring/temp-zone/extend'); }
    resolveTempZone() { return this.post('/monitoring/temp-zone/resolve'); }
    startSimulator(interval) { return this.post('/monitoring/start-simulator', { interval }); }
    stopSimulator() { return this.post('/monitoring/stop-simulator'); }
    getSimulatorStatus() { return this.get('/monitoring/simulator-status'); }

    // ------------------------------------------------------------ Sortie
    selectBidonsFifo(targetKg, atelier) {
        return this.post('/sortie/kanban/select-bidons-fifo-by-kg', { target_kg: targetKg, atelier });
    }
    updateKanbanStatus(bidonIds, newStatus) {
        return this.post('/sortie/kanban/update-status', { bidon_ids: bidonIds, new_status: newStatus });
    }
    confirmSortie(bidonIds) { return this.post('/sortie/kanban/confirm-sortie', { bidon_ids: bidonIds }); }
    getKanbanBoard() { return this.get('/sortie/kanban/board'); }
    getSortieReport(limit = 50) { return this.get('/sortie/kanban/report', { limit }); }
    reportDamage(bidonId, reason) {
        return this.post('/sortie/damage/report', { bidon_id: bidonId, damage_reason: reason });
    }
    listDamages(limit = 50) { return this.get('/sortie/damage/list', { limit }); }
    getBidonHistory(bidonId) { return this.get('/sortie/damage/history', { bidon_id: bidonId }); }

    // ------------------------------------------------------------ État du serveur
    async checkHealth() {
        try {
            return (await fetch(`${this.baseURL}/health`)).ok;
        } catch {
            return false;
        }
    }
}

const api = new APIClient();