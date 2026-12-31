/**
 * PIQ WMS v2 — Main Application Orchestrator
 * Sidebar navigation, connected user, section loading
 */

const ROLE_LABELS = { admin: 'Administration', warehouse: 'Entrepôt', purchasing: 'Achats' };

// Titre et chargement de chaque page ; role = qui peut agir (l'admin peut tout)
const SECTIONS = {
    'dashboard':     { title: 'Tableau de bord', load: () => dashboardController.load() },
    'reception':     { title: 'Réception — Bon de commande', role: 'purchasing', load: () => receptionController.loadForm() },
    'bl-management': { title: 'Gestion BL — Livraison', role: 'purchasing', load: () => receptionController.loadOrders() },
    'weighing':      { title: 'Pesée — Vérification', role: 'warehouse', load: () => weighingController.load() },
    'placement':     { title: 'Placement — Zones', role: 'warehouse', load: () => placementController.load() },
    'monitoring':    { title: 'Surveillance — Capteurs', role: 'warehouse', load: () => monitoringController.load() },
    'sortie':        { title: 'Sortie — Expédition', role: 'warehouse', load: () => sortieController.load() },
};
const REFRESH_SECONDS = { dashboard: 30, monitoring: 15 };

let currentSection = 'dashboard';
let refreshTimer = null;

async function loadCurrentSection() {
    const name = currentSection;
    try {
        await SECTIONS[name].load();
    } catch (error) {
        console.error(name, error);
        if (error.status !== 401) toast(error.message || 'Chargement impossible', 'error');
    }
}

async function switchSection(name) {
    if (!SECTIONS[name]) name = 'dashboard';
    currentSection = name;
    document.querySelectorAll('.nav-btn').forEach((btn) => btn.classList.toggle('active', btn.dataset.section === name));
    document.querySelectorAll('.main-section').forEach((s) => s.classList.toggle('active', s.id === `${name}-section`));
    setText('page-title', SECTIONS[name].title);
    document.querySelector('.content').scrollTop = 0;
    if (location.hash !== `#${name}`) history.replaceState(null, '', `#${name}`);

    const role = SECTIONS[name].role;
    const mine = api.getUser()?.role;
    const readOnly = role && mine !== 'admin' && mine !== role;
    $('role-notice').hidden = !readOnly;
    if (readOnly) {
        $('role-notice').textContent =
            `Consultation seulement : les actions de cette page sont réservées au rôle « ${ROLE_LABELS[role]} ».`;
    }

    clearInterval(refreshTimer);
    if (REFRESH_SECONDS[name]) {
        refreshTimer = setInterval(() => { if (!document.hidden) loadCurrentSection(); }, REFRESH_SECONDS[name] * 1000);
    }
    await loadCurrentSection();
}

ACTIONS.go = ({ section }) => switchSection(section);
ACTIONS.refresh = loadCurrentSection;
ACTIONS.logout = async () => {
    await api.logout();
    location.href = '/login';
};

async function checkAPIHealth() {
    const ok = await api.checkHealth();
    const el = $('api-status');
    el.textContent = ok ? 'Connecté' : 'Hors ligne';
    el.className = `topbar-status ${ok ? 'connected' : 'disconnected'}`;
}

window.addEventListener('auth:logout', () => { location.href = '/login'; });

document.addEventListener('DOMContentLoaded', () => {
    const user = api.getUser();
    if (!api.isAuthenticated() || !user) {
        location.href = '/login';
        return;
    }
    setText('user-name', `${user.username} · ${ROLE_LABELS[user.role] || user.role}`);
    document.querySelectorAll('.nav-btn').forEach((btn) => {
        btn.title = btn.textContent.trim();
        btn.addEventListener('click', (e) => {
            e.preventDefault();
            switchSection(btn.dataset.section);
        });
    });
    checkAPIHealth();
    setInterval(checkAPIHealth, 30000);
    switchSection(location.hash.slice(1) || 'dashboard');
});
