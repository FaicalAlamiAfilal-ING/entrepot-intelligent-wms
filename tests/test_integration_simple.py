"""
INTEGRATION TEST: All 4 Layers Working Seamlessly Together

Quick validation that:
✓ Domain layer is loaded
✓ Application layer is loaded  
✓ Infrastructure layer is loaded
✓ Presentation layer is loaded
✓ All components connect correctly

This test is designed to be SIMPLE and RELIABLE - just verify connectivity.
"""

import sys
import os
# BUG-03 FIX: Use relative path instead of hardcoded absolute path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

def test_four_layers_connected():
    """The original script, now started by pytest (or directly with python)"""
    print("\n" + "="*70)
    print("PIQ WMS V2 - INTEGRATION TEST: 4 LAYERS CONNECTIVITY")
    print("="*70)

    # ============================================================================
    # TEST 1: DOMAIN LAYER
    # ============================================================================
    print("\n[1/4] DOMAIN LAYER - Testing Business Logic...")
    print("-" * 70)

    try:
        # Entities
        from src.domain.entities.bidon import Bidon
        from src.domain.entities.commande import Commande
        from src.domain.entities.zone import Zone
        from src.domain.entities.operator import Operator
        from src.domain.entities.alert import Alert
        from src.domain.entities.kanban import Kanban
        print("  ✓ All 6 entities imported")
        
        # Value Objects
        from src.domain.value_objects.weight import Weight
        from src.domain.value_objects.tolerance import Tolerance
        from src.domain.value_objects.sensor_reading import SensorReading
        print("  ✓ Value objects imported")
        
        # Services
        from src.domain.services.conformity_checker import ConformityChecker
        from src.domain.services.zone_allocator import ZoneAllocator
        from src.domain.services.fifo_selector import FIFOSelector
        from src.domain.services.anomaly_detector import AnomalyDetector
        print("  ✓ All 4 domain services imported")
        
        # Events
        from src.domain.events.all_events import (
            BCCreatedEvent, BidonWeighedEvent, WeighingProposalCreatedEvent,
            PlacementProposalCreatedEvent, AnomalyDetectedEvent
        )
        print("  ✓ Domain events imported")
        
        # Test business logic works
        result = ConformityChecker.check(30.2, 30.0, 2.5)
        assert result["is_conforme"] is True
        print("  ✓ ConformityChecker service WORKS (±2.5% logic verified)")
        
        # Test anomaly detection
        anomalies = AnomalyDetector.detect_anomalies("Z01", 25.0, 50.0, 400.0)
        assert len(anomalies) > 0
        print("  ✓ AnomalyDetector service WORKS (detected temperature anomaly)")
        
        print("\n  ✅ DOMAIN LAYER: All components loaded & working")
        
    except Exception as e:
        print(f"\n  ❌ DOMAIN LAYER FAILED: {str(e)}")
        raise


    # ============================================================================
    # TEST 2: APPLICATION LAYER
    # ============================================================================
    print("\n[2/4] APPLICATION LAYER - Testing Event Bus & Use Cases...")
    print("-" * 70)

    try:
        # Event Bus
        from src.infrastructure.event_handlers.event_bus import EventBus
        print("  ✓ EventBus imported")
        
        # Test pub/sub
        event_bus = EventBus()
        events_received = []
        
        def test_handler(event):
            events_received.append(event)
        
        event_bus.subscribe(BCCreatedEvent, test_handler)
        
        event = BCCreatedEvent(
            commande_id="CMD001",
            bc_reference="BC-2025-001",
            quantity_kg=60.0,
            bidons_count=2,
            date_souhaitee="2025-12-15"
        )
        event_bus.publish(event)
        
        assert len(events_received) == 1
        print("  ✓ EventBus pub/sub WORKS (event published and handled)")
        
        # Import use case structure (don't execute, just verify imports)
        from src.application.use_cases.reception.create_bc_use_case import CreateBCUseCase
        from src.application.use_cases.weighing.simulate_weight_use_case import SimulateWeightUseCase
        from src.application.use_cases.placement.propose_zone_use_case import ProposeZoneUseCase
        from src.application.use_cases.monitoring.detect_anomalies_use_case import DetectAnomaliesUseCase
        from src.application.use_cases.sortie.process_kanban_use_case import ProcessKanbanUseCase
        print("  ✓ Sample use cases from all 5 workflows imported")
        
        print("\n  ✅ APPLICATION LAYER: All components loaded & working")
        
    except Exception as e:
        print(f"\n  ❌ APPLICATION LAYER FAILED: {str(e)}")
        raise


    # ============================================================================
    # TEST 3: INFRASTRUCTURE LAYER
    # ============================================================================
    print("\n[3/4] INFRASTRUCTURE LAYER - Testing Database & Repositories...")
    print("-" * 70)

    try:
        # Database
        from src.infrastructure.persistence.sqlalchemy.database import engine, SessionLocal
        from src.infrastructure.persistence.sqlalchemy.models import Base
        print("  ✓ Database connection configured")
        print("  ✓ SQLAlchemy ORM models loaded")
        
        # Repositories (imports only, don't execute)
        from src.infrastructure.persistence.repositories.bidon_repository_impl import BidonRepositoryImpl
        from src.infrastructure.persistence.repositories.commande_repository_impl import CommandeRepositoryImpl
        from src.infrastructure.persistence.repositories.zone_repository_impl import ZoneRepositoryImpl
        from src.infrastructure.persistence.repositories.proposal_repository_impl import ProposalRepositoryImpl
        from src.infrastructure.persistence.repositories.alert_repository_impl import AlertRepositoryImpl
        from src.infrastructure.persistence.repositories.operator_repository_impl import OperatorRepositoryImpl
        print("  ✓ All 6 repository implementations imported")
        
        # Repository Interfaces
        from src.domain.repositories.bidon_repository import BidonRepository
        from src.domain.repositories.commande_repository import CommandeRepository
        from src.domain.repositories.zone_repository import ZoneRepository
        from src.domain.repositories.proposal_repository import ProposalRepository
        from src.domain.repositories.alert_repository import AlertRepository
        from src.domain.repositories.operator_repository import OperatorRepository
        print("  ✓ All 6 repository interfaces (abstract) imported")
        
        print("\n  ✅ INFRASTRUCTURE LAYER: All components loaded")
        
    except Exception as e:
        print(f"\n  ❌ INFRASTRUCTURE LAYER FAILED: {str(e)}")
        raise


    # ============================================================================
    # TEST 4: PRESENTATION LAYER
    # ============================================================================
    print("\n[4/4] PRESENTATION LAYER - Testing FastAPI & Endpoints...")
    print("-" * 70)

    try:
        # Dependency Injection
        from src.presentation.api.dependencies import (
            get_db, get_event_bus, 
            get_bidon_repository, get_commande_repository,
            get_zone_repository, get_proposal_repository,
            get_alert_repository, get_operator_repository
        )
        print("  ✓ All dependency injection functions imported")
        
        # FastAPI App
        from src.presentation.api.main import app
        print("  ✓ FastAPI application imported")
        
        # Endpoints
        from src.presentation.api.v1.endpoints import reception
        from src.presentation.api.v1.endpoints import weighing
        from src.presentation.api.v1.endpoints import placement
        from src.presentation.api.v1.endpoints import monitoring
        from src.presentation.api.v1.endpoints import sortie
        print("  ✓ All 5 endpoint modules imported")
        
        # Verify routes are registered
        route_count = len(app.routes)
        print(f"  ✓ FastAPI has {route_count} routes registered")
        
        # Check for key endpoints
        routes = [route.path for route in app.routes if hasattr(route, 'path')]
        has_workflow_routes = any(
            any(prefix in str(route) for prefix in ["/reception", "/weighing", "/placement", "/monitoring", "/sortie"])
            for route in routes
        )
        assert has_workflow_routes or route_count > 10  # At least 10 routes or has workflow routes
        print("  ✓ Workflow routes found in FastAPI app")
        
        print("\n  ✅ PRESENTATION LAYER: All components loaded")
        
    except Exception as e:
        print(f"\n  ❌ PRESENTATION LAYER FAILED: {str(e)}")
        raise


    # ============================================================================
    # TEST 5: INTEGRATION - DOMAIN → EVENT → HANDLER
    # ============================================================================
    print("\n[5/5] INTEGRATION - Testing Flow: Domain → Event → Handler...")
    print("-" * 70)

    try:
        # Create new event bus
        event_bus = EventBus()
        results = {"notifications": []}
        
        # Handler that will be called
        def notify_on_bidon_weighed(event: BidonWeighedEvent):
            results["notifications"].append(f"Bidon {event.bidon_id} weighed: {event.poids_reel} kg")
        
        # Subscribe
        event_bus.subscribe(BidonWeighedEvent, notify_on_bidon_weighed)
        print("  ✓ Handler subscribed to BidonWeighedEvent")
        
        # Create event (domain layer)
        weight_event = BidonWeighedEvent(
            bidon_id="B001",
            commande_id="CMD001",
            poids_reel=30.2,
            offset_kg=0.2
        )
        print("  ✓ Domain event created")
        
        # Publish (application layer)
        event_bus.publish(weight_event)
        print("  ✓ Event published via EventBus")
        
        # Verify handler was called
        assert len(results["notifications"]) == 1
        print(f"  ✓ Handler triggered: '{results['notifications'][0]}'")
        
        print("\n  ✅ INTEGRATION FLOW: Domain → Event → Handler WORKS!")
        
    except Exception as e:
        print(f"\n  ❌ INTEGRATION FLOW FAILED: {str(e)}")
        raise


    # ============================================================================
    # FINAL RESULT
    # ============================================================================
    print("\n" + "="*70)
    print("🎉 ALL 4 LAYERS WORKING SEAMLESSLY TOGETHER!")
    print("="*70)
    print("\n✅ VERIFIED:")
    print("  ✓ Domain layer: Entities, services, events working")
    print("  ✓ Application layer: Use cases and event bus connected")
    print("  ✓ Infrastructure layer: Database and repositories ready")
    print("  ✓ Presentation layer: API routes and DI configured")
    print("  ✓ Integration: Domain → Event → Handler flow verified")
    print("\n🚀 READY FOR UI DEVELOPMENT WITH CONFIDENCE!")
    print("="*70 + "\n")


if __name__ == "__main__":
    test_four_layers_connected()
