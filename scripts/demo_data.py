"""
Remplit une base vide avec trois semaines d'activité fictive.

    python scripts/demo_data.py

Les données passent par les vraies règles de l'application (mêmes fonctions que
les boutons) ; seules les dates sont ensuite reculées pour donner un historique.
Le script refuse de toucher à une base qui contient déjà des bidons.
"""

import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import DateTime

from scripts.seed_operators_with_passwords import seed_operators
from src.application.use_cases.dashboard.get_dashboard_use_case import GetDashboardUseCase
from src.application.use_cases.monitoring.confirm_relocation_use_case import ConfirmRelocationUseCase
from src.application.use_cases.monitoring.detect_anomalies_use_case import DetectAnomaliesUseCase
from src.application.use_cases.monitoring.manage_alerts_use_case import ManageAlertsUseCase
from src.application.use_cases.monitoring.resolve_temp_zone_use_case import ResolveTempZoneUseCase
from src.application.use_cases.monitoring.trigger_lux_anomaly_use_case import TriggerLuxAnomalyUseCase
from src.application.use_cases.placement.confirm_placement_by_bl_use_case import ConfirmPlacementByBLUseCase
from src.application.use_cases.placement.initiate_return_procedure_use_case import InitiateReturnProcedureUseCase
from src.application.use_cases.placement.move_non_conformes_to_z07_use_case import MoveNonConformesToZ07UseCase
from src.application.use_cases.reception.create_bc_use_case import CreateBCUseCase
from src.application.use_cases.reception.send_bc_to_supplier_use_case import SendBCToSupplierUseCase
from src.application.use_cases.sortie.confirm_sortie_use_case import ConfirmSortieUseCase
from src.application.use_cases.sortie.handle_damage_use_case import HandleDamageUseCase
from src.application.use_cases.sortie.select_bidons_fifo_use_case import SelectBidonsFIFOUseCase
from src.application.use_cases.sortie.update_kanban_use_case import UpdateKanbanUseCase
from src.application.use_cases.weighing.operator_confirm_results_use_case import OperatorConfirmResultsUseCase
from src.application.use_cases.weighing.simulate_weight_use_case import SimulateWeightUseCase
from src.domain.services.fifo_selector import FIFOSelector
from src.infrastructure.event_handlers.event_bus import EventBus
from src.infrastructure.persistence.repositories.alert_repository_impl import AlertRepositoryImpl
from src.infrastructure.persistence.repositories.bidon_repository_impl import BidonRepositoryImpl
from src.infrastructure.persistence.repositories.commande_repository_impl import CommandeRepositoryImpl
from src.infrastructure.persistence.repositories.proposal_repository_impl import ProposalRepositoryImpl
from src.infrastructure.persistence.repositories.return_repository_impl import ReturnRepositoryImpl
from src.infrastructure.persistence.repositories.sensor_reading_repository_impl import SensorReadingRepositoryImpl
from src.infrastructure.persistence.repositories.temp_zone_state_repository_impl import TempZoneStateRepositoryImpl
from src.infrastructure.persistence.repositories.zone_repository_impl import ZoneRepositoryImpl
from src.infrastructure.persistence.sqlalchemy.database import SessionLocal
from src.infrastructure.persistence.sqlalchemy.models import Base, BidonModel
from src.infrastructure.reference_generator import ReferenceGenerator
from src.infrastructure.startup import prepare_database
from src.shared.constants import ZONE_LAYOUT

OPERATOR = "OP-002"  # compte « entrepôt » de démonstration
DATE_COLUMNS = [
    (mapper.class_, column.key)
    for mapper in Base.registry.mappers
    for column in mapper.column_attrs
    if isinstance(column.columns[0].type, DateTime)
]


class Demo:
    """Each method plays one event of the warehouse at a chosen date"""
    
    def __init__(self, db):
        self.db = db
        self.bus = EventBus()
        self.bidons = BidonRepositoryImpl(db)
        self.zones = ZoneRepositoryImpl(db)
        self.commandes = CommandeRepositoryImpl(db)
        self.proposals = ProposalRepositoryImpl(db)
        self.alerts = AlertRepositoryImpl(db)
        self.sensors = SensorReadingRepositoryImpl(db)
        self.temp = TempZoneStateRepositoryImpl(db)
        self.returns = ReturnRepositoryImpl(db)
        self.now = datetime.now()
        self.started = None
        self.target = None
    
    # ------------------------------------------------------------ dates
    
    def at(self, days_ago: int, hour: int, minute: int = 0):
        """The next event happens at this date (never in the future)"""
        date = (self.now - timedelta(days=days_ago)).replace(hour=hour, minute=minute, second=0)
        self.target = min(date, self.now - timedelta(minutes=5))
        return self
    
    def __enter__(self):
        self.started = datetime.now()
        return self
    
    def __exit__(self, error, *_):
        """Move every date written during the event back to its target"""
        if error:
            return
        ended, shift = datetime.now(), self.started - self.target
        for model, name in DATE_COLUMNS:
            column = getattr(model, name)
            for row in self.db.query(model).filter(column >= self.started, column <= ended):
                setattr(row, name, getattr(row, name) - shift)
        self.db.commit()
        self.db.expire_all()
    
    # ------------------------------------------------------------ événements
    
    def order(self, kg: float) -> dict:
        reference = ReferenceGenerator.generate_bc_reference(self.db, self.target)
        wanted = (self.target + timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
        return CreateBCUseCase(self.commandes, self.bus).execute(reference, kg, wanted)
    
    def receive(self, order: dict) -> dict:
        return SendBCToSupplierUseCase(
            self.commandes, self.bidons, self.db, self.bus
        ).execute(order["commande_id"])
    
    def weigh(self, delivery: dict, bad_weights=(), limit: int = None):
        """Normal weights, except for the given bad ones"""
        ids = sorted(delivery["bidon_ids"])[:limit]
        bad = dict(zip(random.sample(ids, len(bad_weights)), bad_weights))
        for bidon_id in ids:
            weight = bad.get(bidon_id) or round(min(30.6, max(29.4, random.gauss(30, 0.22))), 2)
            SimulateWeightUseCase(self.bidons, self.bus, self.commandes).execute(bidon_id, weight)
    
    def confirm_weighing(self, order: dict):
        OperatorConfirmResultsUseCase(self.bidons, self.commandes, self.bus).execute(order["commande_id"], OPERATOR)
    
    def red_zone(self):
        MoveNonConformesToZ07UseCase(
            self.bidons, self.zones, self.commandes, self.returns, OPERATOR
        ).execute()
    
    def store(self, delivery: dict, zone_id: str = None):
        ConfirmPlacementByBLUseCase(
            self.bidons, self.zones, self.commandes, self.proposals, OPERATOR, self.bus
        ).execute(delivery["bl_reference"], zone_id, allow_split=True)
    
    def return_to_supplier(self, reason: str):
        InitiateReturnProcedureUseCase(
            self.bidons, self.zones, self.commandes, self.returns
        ).execute(OPERATOR, reason=reason)
    
    def choose(self, kg: float) -> list:
        return SelectBidonsFIFOUseCase(self.bidons, self.proposals, self.bus).execute(
            f"KANBAN-{random.randrange(16**6):06X}", FIFOSelector.bidons_needed(kg)
        )["selected_bidon_ids"]
    
    def board(self, bidon_ids: list, *steps):
        for step in steps:
            UpdateKanbanUseCase(self.bidons).execute(bidon_ids, step)
    
    def leave(self, kg: float) -> list:
        ids = self.choose(kg)
        self.board(ids, "pending_exit", "in_preparation")
        ConfirmSortieUseCase(
            self.bidons, self.zones, self.commandes, self.proposals, self.bus
        ).execute(ids, OPERATOR)
        return ids
    
    def damage(self, bidon_id: str, reason: str):
        HandleDamageUseCase(self.bidons, self.zones, self.commandes, self.bus).execute(bidon_id, reason, OPERATOR)
    
    def stored_in(self, zone_id: str) -> str:
        return self.bidons.find_by_zone(zone_id)[-1].bidon_id
    
    def measure(self, **abnormal):
        """One normal reading per zone; abnormal={'Z05': (temperature, humidity, lux)}"""
        alerts = []
        for zone_id in ZONE_LAYOUT:
            values = abnormal.get(zone_id) or (
                round(random.gauss(20.5, 0.6), 1), round(random.gauss(50, 1.3), 1), round(random.gauss(500, 50))
            )
            alerts += DetectAnomaliesUseCase(
                self.zones, self.alerts, self.sensors, self.bus
            ).execute(zone_id, *values)["alerts_created"]
        return alerts
    
    def manage_alerts(self) -> ManageAlertsUseCase:
        return ManageAlertsUseCase(self.alerts, self.zones, self.bidons, self.temp)


def play(demo: Demo) -> None:
    """The story: 8 orders over three weeks"""
    at = demo.at
    
    # Semaine 1 : deux livraisons, dont une avec des bidons trop légers
    with at(21, 9): first = demo.order(1500)
    with at(19, 10): delivery = demo.receive(first)
    with at(19, 14): demo.weigh(delivery, [28.7, 28.9]); demo.confirm_weighing(first)
    with at(19, 16): demo.red_zone(); demo.store(delivery)
    with at(18, 9): second = demo.order(900)
    with at(16, 10): delivery = demo.receive(second)
    with at(16, 11): demo.weigh(delivery); demo.confirm_weighing(second)
    with at(16, 15): demo.store(delivery)
    with at(15, 11): demo.return_to_supplier("Bidons trop légers, avoir demandé au fournisseur")
    with at(14, 10): demo.leave(300)
    
    # Semaine 2 : grosse livraison, une alerte de température avec déplacement
    with at(13, 9): third = demo.order(1800)
    with at(12, 11): demo.leave(240)
    with at(11, 10): delivery = demo.receive(third)
    with at(11, 14): demo.weigh(delivery, [31.4]); demo.confirm_weighing(third)
    with at(11, 16): demo.red_zone(); demo.store(delivery)
    with at(10, 9, 30): alert = demo.measure(Z03=(25.2, 50.8, 510))[0]
    with at(10, 10):
        target = demo.manage_alerts().propose_target(alert)
        ConfirmRelocationUseCase(demo.bidons, demo.zones, demo.alerts, demo.bus).execute(
            alert, "Z03", target["proposed_zone"], OPERATOR
        )
    with at(9, 10): fourth = demo.order(1050)
    with at(9, 15): exited = demo.leave(360)
    with at(7, 10): delivery = demo.receive(fourth)
    with at(7, 14): demo.weigh(delivery, [28.2]); demo.confirm_weighing(fourth)
    with at(7, 16): demo.red_zone(); demo.store(delivery)
    
    # Semaine 3
    with at(6, 9): demo.damage(exited[0], "Bidon percé pendant le transport vers l'atelier")
    with at(6, 11): fifth = demo.order(1350)
    with at(6, 14): demo.leave(270)
    with at(5, 9): sixth = demo.order(600)
    with at(5, 10): alert = demo.measure(Z04=(20.4, 57.5, 480))[0]
    with at(5, 13): demo.manage_alerts().close(alert, OPERATOR, "Porte refermée, humidité revenue à la normale")
    with at(4, 9): delivery = demo.receive(fifth)
    with at(4, 11): demo.weigh(delivery, [29.1, 31.0]); demo.confirm_weighing(fifth)
    with at(4, 15): demo.red_zone(); demo.store(delivery)
    with at(4, 16): demo.damage(demo.stored_in("Z02"), "Bouchon cassé, fuite d'huile constatée au contrôle")
    with at(4, 17): seventh = demo.order(450)
    with at(3, 11):
        TriggerLuxAnomalyUseCase(
            demo.zones, demo.alerts, demo.temp, demo.sensors, demo.bidons, demo.bus
        ).execute("Z06", 780)
    with at(3, 11, 2):
        ResolveTempZoneUseCase(demo.temp, demo.alerts, demo.bidons, demo.zones).execute(OPERATOR)
    with at(3, 15): demo.leave(330)
    with at(2, 10): demo.damage(demo.stored_in("Z06"), "Bidon percé par la fourche du chariot")
    
    # Derniers jours : du travail en attente dans chaque page
    with at(1, 10): delivery = demo.receive(sixth)
    with at(1, 11): demo.weigh(delivery, [28.95]); demo.confirm_weighing(sixth)
    with at(1, 15): demo.leave(210)
    with at(1, 16): demo.order(750)  # pas encore livrée
    with at(0, 8): delivery = demo.receive(seventh)
    with at(0, 8, 30): demo.weigh(delivery, [28.6], limit=6)
    with at(0, 9): demo.leave(120)
    with at(0, 9, 15): demo.board(demo.choose(60), "pending_exit", "in_preparation")
    with at(0, 9, 30): demo.board(demo.choose(90), "pending_exit")
    
    # Capteurs : une mesure toutes les deux heures depuis deux jours
    for hours in range(48, 0, -2):
        demo.target = demo.now - timedelta(hours=hours)
        with demo: demo.measure()
    demo.target = demo.now - timedelta(minutes=10)
    with demo: demo.measure(Z02=(20.6, 56.4, 505), Z05=(24.6, 51.0, 520))


def fill() -> dict:
    """Prepare the database, play the story, return the dashboard figures"""
    prepare_database()
    seed_operators()
    random.seed(2026)
    db = SessionLocal()
    try:
        if db.query(BidonModel).count():
            raise SystemExit(
                "Cette base contient déjà des bidons : rien n'a été changé.\n"
                "Pour repartir de zéro : python scripts/reset_environment.py --demo"
            )
        demo = Demo(db)
        play(demo)
        demo.zones.recount()
        return GetDashboardUseCase(
            demo.bidons, demo.zones, demo.commandes, demo.alerts, demo.sensors, demo.temp
        ).execute()
    finally:
        db.close()


def print_summary(summary: dict) -> None:
    kpi = summary["kpi"]
    print("Données de démonstration prêtes :")
    print(f"  {kpi['stock_count']} bidons en stock ({kpi['stock_kg']:g} kg), "
          f"{kpi['occupancy_percent']} % des places")
    print(f"  {kpi['red_zone_count']} en zone rouge, {kpi['damaged_count']} endommagés, "
          f"{summary['active_alerts']} alertes actives")
    print("Lancer l'application : python launch_wms.py")


if __name__ == "__main__":
    print_summary(fill())