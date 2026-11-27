"""System, inventory and key-event state models (PROGRAMMING-ENGINE §2)."""

from __future__ import annotations

from enum import StrEnum

from pydantic import StrictInt, field_validator, model_validator

from hermes_homemanager.domain.canonical import sha256_hex
from hermes_homemanager.domain.types import (
    ActionCode,
    DisplayName,
    FrozenModel,
    HttpsOrigin,
    Identifier,
)

__all__ = [
    "Action",
    "ActionList",
    "Device",
    "DeviceType",
    "Environment",
    "InputType",
    "KeyEvent",
    "KeyEventKind",
    "KeyEventState",
    "Module",
    "ModuleInput",
    "SystemIdentity",
    "SystemInventory",
]

MAX_ACTIONS_PER_EVENT = 32


class KeyEventKind(StrEnum):
    CLICK = "click"
    HOLD = "hold"

    @property
    def complement(self) -> KeyEventKind:
        return KeyEventKind.HOLD if self is KeyEventKind.CLICK else KeyEventKind.CLICK


class DeviceType(StrEnum):
    RELAY = "relay"
    DIMMER = "dimmer"
    SHADE = "shade"
    CLIMATE_IR = "climate_ir"
    VIDEO_IR = "video_ir"
    AUDIO_ZONE = "audio_zone"
    OTHER = "other"


class InputType(StrEnum):
    PUSHBUTTON = "pushbutton"
    SWITCH = "switch"
    SENSOR = "sensor"
    DISABLED = "disabled"


class SystemIdentity(FrozenModel):
    """Everything that identifies a target system. A friendly name is never enough (T-09)."""

    system_code: Identifier
    login: Identifier
    origin: HttpsOrigin
    interface_version: Identifier
    integrator_account: Identifier | None = None

    @property
    def digest(self) -> str:
        return sha256_hex(self.model_dump(mode="json"))


class Environment(FrozenModel):
    environment_id: Identifier
    name: DisplayName


class Device(FrozenModel):
    device_id: Identifier
    name: DisplayName
    type: DeviceType
    environment_id: Identifier
    allowed_actions: tuple[ActionCode, ...]

    @field_validator("allowed_actions")
    @classmethod
    def _unique_actions(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(value)) != len(value):
            raise ValueError("allowed_actions must be unique")
        return value


class ModuleInput(FrozenModel):
    index: StrictInt
    input_type: InputType

    @field_validator("index")
    @classmethod
    def _positive(cls, value: int) -> int:
        if value < 1 or value > 64:
            raise ValueError("input index must be between 1 and 64")
        return value


class Module(FrozenModel):
    module_id: Identifier
    family: Identifier
    name: DisplayName
    inputs: tuple[ModuleInput, ...]
    outputs: StrictInt = 0

    @model_validator(mode="after")
    def _unique_inputs(self) -> Module:
        idx = [i.index for i in self.inputs]
        if len(set(idx)) != len(idx):
            raise ValueError("duplicate input index in module")
        if self.outputs < 0 or self.outputs > 64:
            raise ValueError("outputs must be between 0 and 64")
        return self


class KeyEvent(FrozenModel):
    """One programmable position: (module input, click|hold). The unit of a write."""

    module_id: Identifier
    input_index: StrictInt
    event: KeyEventKind

    @field_validator("input_index")
    @classmethod
    def _positive(cls, value: int) -> int:
        if value < 1 or value > 64:
            raise ValueError("input index must be between 1 and 64")
        return value

    @property
    def key(self) -> str:
        return f"{self.module_id}/{self.input_index}/{self.event.value}"

    def complement(self) -> KeyEvent:
        return KeyEvent(module_id=self.module_id, input_index=self.input_index, event=self.event.complement)


class Action(FrozenModel):
    device_id: Identifier
    action_code: ActionCode
    environment_id: Identifier


class ActionList(FrozenModel):
    """Ordered list of actions bound to one key event. A write replaces the whole list."""

    actions: tuple[Action, ...] = ()

    @field_validator("actions")
    @classmethod
    def _bounded(cls, value: tuple[Action, ...]) -> tuple[Action, ...]:
        if len(value) > MAX_ACTIONS_PER_EVENT:
            raise ValueError(f"at most {MAX_ACTIONS_PER_EVENT} actions per key event")
        return value

    @property
    def is_empty(self) -> bool:
        return not self.actions

    @property
    def digest(self) -> str:
        return sha256_hex(self.model_dump(mode="json"))


class KeyEventState(FrozenModel):
    key_event: KeyEvent
    actions: ActionList


class SystemInventory(FrozenModel):
    system: SystemIdentity
    environments: tuple[Environment, ...]
    modules: tuple[Module, ...]
    devices: tuple[Device, ...]

    @model_validator(mode="after")
    def _referential_integrity(self) -> SystemInventory:
        env_ids = [e.environment_id for e in self.environments]
        if len(set(env_ids)) != len(env_ids):
            raise ValueError("duplicate environment_id")
        mod_ids = [m.module_id for m in self.modules]
        if len(set(mod_ids)) != len(mod_ids):
            raise ValueError("duplicate module_id")
        dev_ids = [d.device_id for d in self.devices]
        if len(set(dev_ids)) != len(dev_ids):
            raise ValueError("duplicate device_id")
        envs = set(env_ids)
        for d in self.devices:
            if d.environment_id not in envs:
                raise ValueError(f"device {d.device_id} references an unknown environment")
        return self

    def device(self, device_id: str) -> Device | None:
        return next((d for d in self.devices if d.device_id == device_id), None)

    def has_input(self, module_id: str, index: int) -> bool:
        return any(m.module_id == module_id and any(i.index == index for i in m.inputs) for m in self.modules)

    def key_events(self) -> tuple[KeyEvent, ...]:
        out = []
        for m in sorted(self.modules, key=lambda x: x.module_id):
            for i in sorted(m.inputs, key=lambda x: x.index):
                if i.input_type is InputType.DISABLED:
                    continue
                for kind in (KeyEventKind.CLICK, KeyEventKind.HOLD):
                    out.append(KeyEvent(module_id=m.module_id, input_index=i.index, event=kind))
        return tuple(out)
