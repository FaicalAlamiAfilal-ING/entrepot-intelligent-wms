"""
Use Case: Dashboard

Rassemble tous les chiffres du tableau de bord en une seule lecture.
Tout est calculé à partir de la base : aucune valeur n'est écrite en dur.
"""

from collections import Counter
from datetime import datetime, timedelta

from src.application.use_cases.monitoring.get_temp_zone_status_use_case import GetTempZoneStatusUseCase
from src.application.use_cases.monitoring.simulate_sensor_data_use_case import reading_flags
from src.application.use_cases.placement.get_warehouse_status_use_case import GetWarehouseStatusUseCase
from src.domain.services.fifo_selector import FIFOSelector
from src.infrastructure.persistence.repositories.return_repository_impl import ReturnRepositoryImpl
from src.shared.constants import BidonStatus, KanbanStep, ZONE_CAPACITY, ZONE_LAYOUT

DAY = 86400


def latest_readings(sensor_repo) -> dict:
    """Last reading of each storage zone (None when never measured)"""
    result = {}
    for zone_id in ZONE_LAYOUT:
        rows = sensor_repo.history_by_zone(zone_id, limit=1)
        result[zone_id] = {
            "temperature_c": rows[0].temperature_celsius,
            "humidity_percent": rows[0].humidity_percent,
            "luminosity_lux": rows[0].luminosity_lux,
            "timestamp": rows[0].timestamp.isoformat(),
            **reading_flags(rows[0].temperature_celsius, rows[0].humidity_percent, rows[0].luminosity_lux)
        } if rows else None
    return result


class GetDashboardUseCase:
    def __init__(self, bidon_repo, zone_repo, commande_repo, alert_repo, sensor_repo, temp_state_repo):
        self.bidon_repo = bidon_repo
        self.zone_repo = zone_repo
        self.commande_repo = commande_repo
        self.alert_repo = alert_repo
        self.sensor_repo = sensor_repo
        self.temp_state_repo = temp_state_repo
    
    def execute(self) -> dict:
        now = datetime.now()
        bidons = self.bidon_repo.find_all()
        by_status = {s: [b for b in bidons if b.statut == s] for s in BidonStatus}
        stock = by_status[BidonStatus.IN_STOCK]
        red = by_status[BidonStatus.NON_CONFORMING_PENDING_RETURN]
        damaged = by_status[BidonStatus.DAMAGED]
        left = [b for b in bidons if b.date_sortie]
        weighed = [b for b in bidons if b.is_weighed]
        
        def kg(items):
            return round(sum(b.poids_reel_kg or b.poids_declare_kg for b in items), 1)
        
        def average_days(durations):
            days = [d.total_seconds() / DAY for d in durations]
            return round(sum(days) / len(days), 1) if days else None
        
        today = [b for b in left if b.date_sortie.date() == now.date()]
        week = [b for b in left if b.date_sortie >= now - timedelta(days=7)]
        in_storage = [b for b in stock if b.zone_id in ZONE_LAYOUT]
        capacity = ZONE_CAPACITY * len(ZONE_LAYOUT)
        accepted_by_scale = [b for b in weighed if b.status_at_weighing == "conforme"]
        
        return {
            "generated_at": now.isoformat(),
            "kpi": {
                "stock_count": len(stock),
                "stock_kg": kg(stock),
                "red_zone_count": len(red),
                "damaged_count": len(damaged),
                "capacity_used": len(in_storage),
                "capacity_total": capacity,
                "occupancy_percent": round(100 * len(in_storage) / capacity, 1),
                "exits_today": len(today),
                "exits_week": len(week),
                "average_days_in_stock": average_days([b.date_sortie - b.fifo_date for b in left]),
                "waiting_weighing": len(by_status[BidonStatus.PENDING_WEIGHING]),
                "waiting_placement": len(by_status[BidonStatus.CONFORMING]),
                "conformity_percent": round(100 * len(accepted_by_scale) / len(weighed), 1) if weighed else None
            },
            "zones": list(GetWarehouseStatusUseCase(self.bidon_repo, self.zone_repo).execute()["zones"].values()),
            "red_zone": {
                "count": len(red),
                "average_days": average_days([now - (b.placement_timestamp or b.created_at) for b in red]),
                "top_reasons": self._top(ReturnRepositoryImpl.reason_of(b) for b in red)
            },
            "fifo": self._fifo(stock, now),
            "pipeline": {
                "pending_exit": self._column([b for b in stock if b.kanban_status == KanbanStep.PENDING_EXIT.value], kg),
                "in_preparation": self._column([b for b in stock if b.kanban_status == KanbanStep.IN_PREPARATION.value], kg),
                "exited_today": self._column(today, kg)
            },
            "damages": self._damages(damaged, now),
            "sensors": latest_readings(self.sensor_repo),
            "temp_zone": GetTempZoneStatusUseCase(self.temp_state_repo, self.bidon_repo).execute(),
            "active_alerts": self.alert_repo.count_open_alerts(),
            "activity": self._activity(bidons)
        }
    
    @staticmethod
    def _top(reasons) -> list:
        return [{"reason": r, "count": n} for r, n in Counter(reasons).most_common(3)]
    
    @staticmethod
    def _column(items: list, kg) -> dict:
        return {"count": len(items), "kg": kg(items)}
    
    @staticmethod
    def _fifo(stock: list, now: datetime) -> dict:
        def item(b):
            return {
                "bidon_id": b.bidon_id, "zone_id": b.zone_id,
                "poids_kg": b.poids_reel_kg or b.poids_declare_kg,
                "days": (now - b.fifo_date).days
            }
        
        ordered = FIFOSelector.sort_bidons([b for b in stock if not b.kanban_status])
        oldest = {}
        for bidon in ordered:
            oldest.setdefault(bidon.zone_id, item(bidon))
        return {"next": [item(b) for b in ordered[:10]], "oldest_by_zone": [oldest[z] for z in sorted(oldest)]}
    
    def _damages(self, damaged: list, now: datetime) -> dict:
        dated = sorted(damaged, key=lambda b: b.date_dommage or datetime.min, reverse=True)
        per_day = Counter(b.date_dommage.date() for b in damaged if b.date_dommage)
        days = [(now - timedelta(days=n)).date() for n in range(6, -1, -1)]
        return {
            "in_warehouse": sum(1 for b in damaged if not b.date_sortie),
            "after_exit": sum(1 for b in damaged if b.date_sortie),
            "trend": [{"date": d.isoformat(), "count": per_day.get(d, 0)} for d in days],
            "recent": [
                {
                    "bidon_id": b.bidon_id, "reason": b.damage_reason or b.conformity_reason,
                    "date": b.date_dommage.isoformat() if b.date_dommage else None
                }
                for b in dated[:10]
            ],
            "top_reasons": self._top((b.damage_reason or b.conformity_reason or "Non précisé") for b in damaged)
        }
    
    def _activity(self, bidons: list, limit: int = 12) -> list:
        """Latest actions, `limit` per type so that the filter always has content"""
        def grouped(kind, date_of, text):
            """One line per delivery and per minute instead of one line per bidon"""
            groups = {}
            for b in bidons:
                when = date_of(b)
                if when:
                    groups.setdefault((when.replace(second=0, microsecond=0), b.bl_id), []).append((when, b))
            newest = sorted(groups.items(), key=lambda g: g[0], reverse=True)[:limit]
            return [
                {"type": kind, "timestamp": max(w for w, _ in items).isoformat(),
                 "text": text(bl_id, [b for _, b in items]), "ok": True}
                for (_, bl_id), items in newest
            ]
        
        lines = []
        for b in sorted((b for b in bidons if b.date_pesee), key=lambda b: b.date_pesee, reverse=True)[:limit]:
            ok = b.status_at_weighing == "conforme"
            lines.append({
                "type": "weighing", "timestamp": b.date_pesee.isoformat(), "ok": ok,
                "text": f"Pesée {b.bidon_id} : {b.poids_reel_kg:g} kg, {'conforme' if ok else 'non conforme'}"
            })
        lines += grouped("reception", lambda b: b.created_at,
                         lambda bl, items: f"Livraison {bl} : {len(items)} bidon(s)")
        lines += grouped("placement", lambda b: b.date_placement,
                         lambda bl, items: f"Rangement {bl} : {len(items)} bidon(s)")
        lines += grouped("sortie", lambda b: b.date_sortie,
                         lambda bl, items: f"Sortie de {len(items)} bidon(s) du {bl}")
        for b in sorted((b for b in bidons if b.date_dommage), key=lambda b: b.date_dommage, reverse=True)[:limit]:
            lines.append({"type": "damage", "timestamp": b.date_dommage.isoformat(), "ok": False,
                          "text": f"Dommage {b.bidon_id} : {b.damage_reason or ''}"})
        for a in self.alert_repo.find_recent(limit):
            lines.append({"type": "alert", "timestamp": a.created_at.isoformat(), "ok": False,
                          "text": f"Alerte {a.zone_id} : {getattr(a, '_message', None) or a.alert_type}"})
        return sorted(lines, key=lambda line: line["timestamp"], reverse=True)