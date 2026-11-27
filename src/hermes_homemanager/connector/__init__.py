"""Connector contract and adapters. SP01 ships only the in-memory simulator."""

from hermes_homemanager.connector.port import CONNECTOR_CONTRACT_VERSION, ConnectorPort, TargetRef, WriteResult
from hermes_homemanager.connector.simulator import Fault, PhysicalEffects, Simulator

__all__ = [
    "CONNECTOR_CONTRACT_VERSION",
    "ConnectorPort",
    "Fault",
    "PhysicalEffects",
    "Simulator",
    "TargetRef",
    "WriteResult",
]
