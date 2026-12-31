"""
Abstract Alert Repository Interface

Defines the contract for Alert (Sensor Anomalies) persistence operations.
"""

from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime

from src.domain.entities.alert import Alert, AlertSeverity
from src.shared.constants import AlertStatus


class AlertRepository(ABC):
    """Abstract repository for Alert persistence"""
    
    @abstractmethod
    def save(self, alert: Alert) -> Alert:
        """
        Persist an alert to database
        
        Args:
            alert: Alert entity to save
            
        Returns:
            Saved alert
        """
        pass
    
    @abstractmethod
    def get_by_id(self, alert_id: str) -> Optional[Alert]:
        """
        Retrieve alert by ID
        
        Args:
            alert_id: Unique alert identifier
            
        Returns:
            Alert entity or None if not found
        """
        pass
    
    @abstractmethod
    def find_by_zone(self, zone_id: str) -> List[Alert]:
        """
        Find all alerts for a specific zone
        
        Args:
            zone_id: Zone identifier
            
        Returns:
            List of alerts in that zone
        """
        pass
    
    @abstractmethod
    def find_by_status(self, status: AlertStatus) -> List[Alert]:
        """
        Find alerts by status (OPEN, RESOLVED, ACKNOWLEDGED)
        
        Args:
            status: Alert status to filter by
            
        Returns:
            List of alerts with that status
        """
        pass
    
    @abstractmethod
    def find_by_severity(self, severity: AlertSeverity) -> List[Alert]:
        """
        Find alerts by severity level
        
        Args:
            severity: CRITICAL, HIGH, MEDIUM, LOW
            
        Returns:
            List of alerts with that severity
        """
        pass
    
    @abstractmethod
    def find_open_alerts(self) -> List[Alert]:
        """
        Find all currently open alerts (OPEN or ACKNOWLEDGED)
        
        Returns:
            List of open alerts
        """
        pass
    
    @abstractmethod
    def find_critical_alerts(self) -> List[Alert]:
        """
        Find all CRITICAL severity alerts
        
        Returns:
            List of critical alerts
        """
        pass
    
    @abstractmethod
    def find_by_date_range(self, start_date: datetime, end_date: datetime) -> List[Alert]:
        """
        Find alerts within a date range
        
        Args:
            start_date: Start of range
            end_date: End of range
            
        Returns:
            List of alerts in date range
        """
        pass
    
    @abstractmethod
    def update_status(self, alert_id: str, new_status: AlertStatus) -> bool:
        """
        Update alert status
        
        Args:
            alert_id: Alert ID
            new_status: New status
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def acknowledge(self, alert_id: str, operator_id: str) -> bool:
        """
        Acknowledge an alert (operator saw it, taking action)
        
        Args:
            alert_id: Alert ID
            operator_id: Operator acknowledging
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def resolve(self, alert_id: str, operator_id: str, resolution_action: str) -> bool:
        """
        Resolve an alert (problem fixed)
        
        Args:
            alert_id: Alert ID
            operator_id: Operator resolving
            resolution_action: What action was taken
            
        Returns:
            True if successful, False if not found
        """
        pass
    
    @abstractmethod
    def count_open_alerts(self) -> int:
        """
        Count total open/acknowledged alerts
        
        Returns:
            Number of open alerts
        """
        pass
    
    @abstractmethod
    def count_critical_alerts(self) -> int:
        """
        Count total critical alerts
        
        Returns:
            Number of critical alerts
        """
        pass
