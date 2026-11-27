"""Deterministic generator of synthetic Home Manager systems (BL-110).

Everything produced here is invented: system codes start with ``SYS-DEMO``, origins use the
reserved ``.invalid`` TLD, names are generic ("Sala", "Suite A"), device and module ids have a
format that does not resemble real platform identifiers. The same seed always produces the
same system, byte for byte (asserted by tests).
"""

from __future__ import annotations

import random

from hermes_homemanager.domain.system import (
    Action,
    ActionList,
    Device,
    DeviceType,
    Environment,
    InputType,
    KeyEvent,
    KeyEventKind,
    Module,
    ModuleInput,
    SystemIdentity,
    SystemInventory,
)

__all__ = ["ACTIONS_BY_TYPE", "generate_system", "synthetic_identity"]

# Synthetic action vocabulary. Deliberately NOT the vendor's real codes (those stay in the
# private interface map until LEGAL-01 authorizes publication).
ACTIONS_BY_TYPE: dict[DeviceType, tuple[str, ...]] = {
    DeviceType.RELAY: ("TOGGLE", "ON", "OFF"),
    DeviceType.DIMMER: ("TOGGLE", "LEVEL_100", "LEVEL_50", "LEVEL_0"),
    DeviceType.SHADE: ("TOGGLE", "OPEN", "CLOSE", "STOP"),
    DeviceType.CLIMATE_IR: ("POWER_LAST", "POWER_OFF"),
    DeviceType.VIDEO_IR: ("POWER_OFF",),
    DeviceType.AUDIO_ZONE: ("ZONE_OFF",),
    DeviceType.OTHER: ("TOGGLE",),
}

_ENV_NAMES = ("Sala", "Cozinha", "Suite A", "Suite B", "Escritorio", "Varanda", "Hall", "Lavabo", "Quarto C", "Area")


def synthetic_identity(letter: str = "A") -> SystemIdentity:
    code = f"SYS-DEMO-{letter}"
    return SystemIdentity(
        system_code=code,
        login=f"demo-{letter.lower()}",
        origin=f"https://hm-{letter.lower()}.example.invalid:9443",
        interface_version="SIM-1",
        integrator_account="integrator-demo",
    )


def generate_system(
    seed: int,
    *,
    letter: str = "A",
    modules: int = 3,
    inputs_per_module: int = 12,
    environments: int = 6,
) -> tuple[SystemInventory, dict[KeyEvent, ActionList]]:
    """Return ``(inventory, initial_state)``.

    Initial state reproduces a typical first programming: factory defaults (input n -> output
    device n, action TOGGLE, click only) on most inputs and some empty positions (~15%).
    """
    rng = random.Random(seed)  # noqa: S311 - deterministic synthetic data, not security  # nosec B311
    envs = tuple(
        Environment(environment_id=f"env-{i:02d}", name=_ENV_NAMES[i % len(_ENV_NAMES)]) for i in range(environments)
    )
    mods: list[Module] = []
    devices: list[Device] = []
    for m in range(1, modules + 1):
        mid = f"mod-{letter.lower()}{m:02d}"
        ins = tuple(
            ModuleInput(index=i, input_type=InputType.PUSHBUTTON if i < inputs_per_module else InputType.DISABLED)
            for i in range(1, inputs_per_module + 1)
        )
        mods.append(Module(module_id=mid, family="relay-12", name=f"Modulo {m}", inputs=ins, outputs=inputs_per_module))
        for o in range(1, inputs_per_module + 1):
            dtype = rng.choice((DeviceType.RELAY, DeviceType.RELAY, DeviceType.DIMMER, DeviceType.SHADE))
            env = envs[rng.randrange(environments)]
            devices.append(
                Device(
                    device_id=f"dev-{letter.lower()}{m:02d}{o:02d}",
                    name=f"Carga {m}.{o}",
                    type=dtype,
                    environment_id=env.environment_id,
                    allowed_actions=ACTIONS_BY_TYPE[dtype],
                )
            )
    env0 = envs[0].environment_id
    for name, dtype in (("Ar Sala", DeviceType.CLIMATE_IR), ("TV Sala", DeviceType.VIDEO_IR)):
        devices.append(
            Device(
                device_id=f"dev-{letter.lower()}ir{len(devices):03d}",
                name=name,
                type=dtype,
                environment_id=env0,
                allowed_actions=ACTIONS_BY_TYPE[dtype],
            )
        )
    inv = SystemInventory(
        system=synthetic_identity(letter), environments=envs, modules=tuple(mods), devices=tuple(devices)
    )

    state: dict[KeyEvent, ActionList] = {}
    by_id = {d.device_id: d for d in devices}
    for mod in mods:
        m = int(mod.module_id[-2:])
        for i in mod.inputs:
            if i.input_type is InputType.DISABLED:
                continue
            if rng.random() < 0.15:
                continue  # empty position
            dev = by_id[f"dev-{letter.lower()}{m:02d}{i.index:02d}"]
            state[KeyEvent(module_id=mod.module_id, input_index=i.index, event=KeyEventKind.CLICK)] = ActionList(
                actions=(Action(device_id=dev.device_id, action_code="TOGGLE", environment_id=dev.environment_id),)
            )
    return inv, state
