"""Prévia determinística de engenharia, exclusivamente sintética (ADR-0015)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, StrictInt

from hermes_homemanager.audit import AuditDigest
from hermes_homemanager.connector import Simulator, TargetRef
from hermes_homemanager.domain import (
    Action,
    ActionList,
    DeviceType,
    EffectClass,
    Exclusion,
    KeyEvent,
    KeyEventChange,
    KeyEventKind,
    Level,
    Operation,
    OperationKind,
    ProgrammingPlan,
    SystemIdentity,
    SystemInventory,
    SystemSnapshot,
)
from hermes_homemanager.domain.plan import MAX_OPERATIONS_PER_PLAN
from hermes_homemanager.domain.system import MAX_ACTIONS_PER_EVENT
from hermes_homemanager.domain.types import FrozenModel, Identifier
from hermes_homemanager.fixtures import generate_system, synthetic_identity
from hermes_homemanager.policy import (
    DEFAULT_CATALOG,
    DeploymentMode,
    Grant,
    GrantSet,
    PolicyConfig,
    PolicyRequest,
    decide,
)
from hermes_homemanager.preview_topology import REASONS, Position, Topology, read_topology

__all__ = ["PreviewError", "build_preview"]


class PreviewError(ValueError):
    """Recusa estável, sem repetir dados livres fornecidos pelo chamador."""

    internal = False

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class _IntegrityError(PreviewError):
    """The local read or compilation failed, not the submitted intent."""

    internal = True


def _json_object(value: object) -> object:
    # Pydantic normally trusts previously constructed model instances. This
    # boundary accepts data objects only, not model_construct()/model_copy().
    if type(value) is not dict:
        raise ValueError("expected JSON object")
    return value


class _Binding(FrozenModel):
    keypad_id: Identifier
    button: Annotated[StrictInt, Field(ge=1, le=64)]
    event: Literal["click", "hold"]
    actions: Annotated[list[Annotated[Action, BeforeValidator(_json_object)]], Field(max_length=MAX_ACTIONS_PER_EVENT)]


class _Intent(FrozenModel):
    target: Annotated[SystemIdentity, BeforeValidator(_json_object)]
    bindings: Annotated[
        list[Annotated[_Binding, BeforeValidator(_json_object)]],
        Field(min_length=1, max_length=MAX_OPERATIONS_PER_PLAN),
    ]


def _example(target: SystemIdentity) -> dict[str, Any]:
    # Explicit fictional design choice, independent of factory defaults. The icon
    # alone cannot choose among several shades registered in Sala.
    return {
        "target": target.model_dump(mode="json"),
        "bindings": [
            {
                "keypad_id": "KP-SALA-1",
                "button": 4,
                "event": event,
                "actions": [{"device_id": "dev-a0108", "action_code": code, "environment_id": "env-00"}],
            }
            for event, code in (("click", "OPEN"), ("hold", "STOP"))
        ],
    }


def _select(project: str) -> SystemIdentity:
    if type(project) is str:
        if project == "real":
            raise PreviewError("UNSAFE_TARGET", "A V0 não acessa sistemas reais.")
        if project in ("ambiguous", "SYS-DEMO", synthetic_identity().system_code):
            raise PreviewError("AMBIGUOUS_TARGET", "Código isolado não identifica o projeto.")
        if project == "system-a":
            return synthetic_identity()
    raise PreviewError("UNKNOWN_PROJECT", "Selecione o projeto sintético system-a.")


def _fits_icon(icon: str | None, kind: DeviceType, code: str) -> bool:
    # Artwork can rule out a binding; it never selects a device on its own.
    if icon in ("cena-desligar", "desligar-ambiente"):
        return kind is not DeviceType.SHADE and code in ("OFF", "LEVEL_0", "POWER_OFF", "ZONE_OFF")
    if icon in ("cortina-abrir", "cortina-fechar"):
        direction = "OPEN" if icon == "cortina-abrir" else "CLOSE"
        return kind is DeviceType.SHADE and code in (direction, "STOP")
    return kind in {
        "luz": (DeviceType.RELAY, DeviceType.DIMMER),
        "dimer": (DeviceType.DIMMER,),
        "ar": (DeviceType.CLIMATE_IR,),
        "tv": (DeviceType.VIDEO_IR,),
    }.get(icon or "", ())


@dataclass(frozen=True)
class _Selection:
    position: Position
    intended: ActionList


def _resolve(intent: _Intent, topology: Topology, inventory: SystemInventory) -> dict[KeyEvent, _Selection]:
    positions = {(p.keypad_id, p.button): p for p in topology.positions}
    rooms = {env.environment_id: env.name for env in inventory.environments}
    resolved: dict[KeyEvent, _Selection] = {}
    for binding in intent.bindings:
        p = positions.get((binding.keypad_id, binding.button))
        # Only isolate a known shared-input conflict with one identifiable event.
        # Missing, ambiguous and invalid links must not become partial successes.
        if p is None or len(p.links) != 1 or p.issues not in ((), ("E1",), ("E4",)):
            raise PreviewError("UNRESOLVED_POSITION", "A posição não tem ligação inequívoca e válida.")
        (link,) = p.links
        key = KeyEvent(module_id=link.module_id, input_index=link.index, event=KeyEventKind(binding.event))
        if key in resolved:
            raise PreviewError("AMBIGUOUS_INTENT", "Mais de uma intenção para o mesmo evento.")
        for action in binding.actions:
            device = inventory.device(action.device_id)
            if (
                device is None
                or not _fits_icon(p.icon, device.type, action.action_code)
                or action.action_code not in device.allowed_actions
                or action.environment_id != device.environment_id
                or rooms[device.environment_id] != link.environment
            ):
                raise PreviewError("INVALID_ACTION", "Dispositivo, ação ou ambiente incompatível com a posição.")
        resolved[key] = _Selection(p, ActionList(actions=tuple(binding.actions)))
    return resolved


@dataclass(frozen=True)
class _Transition:
    key: KeyEvent
    before: ActionList
    after: ActionList
    reason: str

    def diff(self) -> KeyEventChange:
        return KeyEventChange(key=self.key.key, before=self.before, after=self.after)


def _assess(
    snapshot: SystemSnapshot, desired: dict[KeyEvent, _Selection]
) -> tuple[list[_Transition], dict[KeyEvent, str], dict[str, Any]]:
    changes, conforming, pending = [], [], []
    preserved = {}
    for state in snapshot.states:  # canonical order, independent of caller order
        key = state.key_event
        selection = desired.get(key)
        if selection is None:
            continue
        p, after = selection.position, selection.intended
        selector = f"{p.keypad_id}, botão {p.button}"
        row = {"key": key.key, "keypad_id": p.keypad_id, "button": p.button, "event": key.event.value}
        if p.issues:  # field conflict takes precedence even over equality to the snapshot
            (code,) = p.issues
            reason = f"{key.key}: {selector} pendente ({code}); intenção não atendida."
            pending.append({**row, "code": code, "reason": reason})
            preserved[key] = reason
        elif state.actions == after:
            reason = f"{key.key}: {selector} já conforme."
            conforming.append({**row, "actions": after.model_dump(mode="json")["actions"], "reason": reason})
            preserved[key] = "Já conforme."
        else:
            changes.append(_Transition(key, state.actions, after, f"Intenção explícita: {selector} ({p.icon})."))
    status = "PLANNED" if changes else "NO_CHANGES"
    if pending:
        status = "PARTIAL_PLAN" if changes else "FIELD_PENDING"
    return changes, preserved, {"status": status, "already_conforming": conforming, "pending": pending}


def _compile(
    snapshot: SystemSnapshot, changes: list[_Transition], exclusions: tuple[Exclusion, ...]
) -> ProgrammingPlan:
    operations = []
    for change in changes:
        key = change.key
        kind = OperationKind.REPLACE
        if change.before.is_empty:
            kind = OperationKind.CREATE
        elif change.after.is_empty:
            kind = OperationKind.REMOVE
        operations.append(
            Operation(
                op_id=f"op-{key.module_id}-{key.input_index}-{key.event.value}",
                operation="keyevent.actions.replace",
                effect_class=EffectClass.CONFIG_WRITE,
                key_event=key,
                expected_before=change.before,
                intended=change.after,
                kind=kind,
                lot="keypads",
                justification=change.reason,
            )
        )
    return ProgrammingPlan(
        exclusions=exclusions,
        plan_id="preview-system-a",
        target=snapshot.system,
        level=Level.L2,
        reference_snapshot_digest=snapshot.digest,
        operations=tuple(operations),
        lots=("keypads",),
        pilot_op_id=operations[0].op_id,
        created_by="preview",
    )


def _validate(
    plan: ProgrammingPlan, snapshot: SystemSnapshot, changes: list[_Transition], exclusions: tuple[Exclusion, ...]
) -> None:
    # ProgrammingPlan enforces structure/bounds. A well-formed plan (even with a
    # matching hash) can still target another snapshot, scope, action or effect.
    if (
        plan.target != snapshot.system
        or plan.reference_snapshot_digest != snapshot.digest
        or plan.exclusions != exclusions
        or len(plan.operations) != len(changes)
    ):
        raise _IntegrityError("INVALID_PLAN", "Escopo do plano diverge do snapshot ou da intenção.")
    for op, change in zip(plan.operations, changes, strict=True):
        entry = DEFAULT_CATALOG.get(op.operation)
        if (
            entry is None
            or not entry.available
            or entry.effect_class is not EffectClass.CONFIG_WRITE
            or op.effect_class is not entry.effect_class
            or plan.level is not entry.min_level
            or (op.key_event, op.expected_before, op.intended) != (change.key, change.before, change.after)
        ):
            raise _IntegrityError("INVALID_PLAN", "Operação diverge do catálogo ou da transição prevista.")


def _exclusions(
    topology: Topology, snapshot: SystemSnapshot, preserved: dict[KeyEvent, str], changed: set[KeyEvent]
) -> tuple[Exclusion, ...]:
    reasons = {}
    for p in topology.positions:
        for link in p.links:
            reasons[link.module_id, link.index] = (
                "; ".join(f"{issue}: {REASONS[issue]}" for issue in p.issues) or "Sem intenção explícita para o evento."
            )
    out = []
    for state in snapshot.states:
        k = state.key_event
        if k not in changed:
            reason = reasons.get((k.module_id, k.input_index), "Fora da topologia documentada.")
            out.append(Exclusion(key_event=k, reason=preserved.get(k, reason)))
    return tuple(out)


def _evidence(topology: Topology, snapshot: SystemSnapshot) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    positions, findings = [], []
    active = snapshot.as_mapping()
    for p in topology.positions:
        events: dict[str, list[str]] = {}
        for event in KeyEventKind:
            candidates = [
                KeyEvent(module_id=link.module_id, input_index=link.index, event=event).key for link in p.links
            ]
            events[event.value] = [key for key in candidates if key in active]
        positions.append(
            {**asdict(p), "links": [asdict(link) for link in p.links], "issues": list(p.issues), "events": events}
        )
        for issue in p.issues:
            findings.append(
                {
                    "keypad_id": p.keypad_id,
                    "button": p.button,
                    "code": issue,
                    "reason": REASONS[issue],
                    "events": events,
                }
            )
    return positions, findings


def _read(identity: SystemIdentity) -> tuple[Simulator, SystemInventory, SystemSnapshot, dict[str, Any]]:
    sim = Simulator(clock=lambda: 0)
    sim.add_system(*generate_system(101))
    target = TargetRef(system_code=identity.system_code)
    config = PolicyConfig(mode=DeploymentMode.DEV, target_is_simulator=True)
    grants = GrantSet([Grant(operator_id="preview", system_digest=identity.digest, level=Level.L1)])
    decisions = []

    def require_read(operation: str) -> None:
        req = PolicyRequest(operator_id="preview", target=identity, operation_id=operation, now=0)
        decision = decide(req, grants, config)
        if not decision.allowed or decision.effect_class is not EffectClass.READ:
            raise _IntegrityError("POLICY_DENIED", "Leitura recusada pela política.")
        decisions.append(decision.model_dump(mode="json"))

    require_read("systems.describe")
    if sim.identify(target) != identity:
        raise _IntegrityError("TARGET_MISMATCH", "Identidade observada difere do projeto.")
    require_read("inventory.read")
    inventory = sim.inventory(target)
    if inventory.system != identity:
        raise _IntegrityError("TARGET_MISMATCH", "Inventário de outro sistema.")
    require_read("snapshot.take")
    snapshot = sim.snapshot(target)
    if snapshot.system != identity:
        raise _IntegrityError("TARGET_MISMATCH", "Snapshot de outro sistema.")
    if set(inventory.key_events()) != {state.key_event for state in snapshot.states}:
        raise _IntegrityError("INVALID_SNAPSHOT", "Snapshot não cobre os eventos programáveis do inventário.")
    return sim, inventory, snapshot, {"system_digest": AuditDigest(identity.digest).hexdigest, "decisions": decisions}


def _describe_operations(plan: ProgrammingPlan, inventory: SystemInventory) -> list[str]:
    rooms = {env.environment_id: env.name for env in inventory.environments}

    def describe(actions: ActionList) -> str:
        return (
            "; ".join(f"{a.device_id}: {a.action_code} ({rooms[a.environment_id]})" for a in actions.actions)
            or "sem ação"
        )

    descriptions = []
    for op in plan.operations:
        gesture = "Clique" if op.key_event.event is KeyEventKind.CLICK else "Pressão longa (segurar)"
        descriptions.append(
            f"{gesture} · {op.key_event.key} · {op.kind.value} — antes: {describe(op.expected_before)}; "
            f"depois: {describe(op.intended)}. {op.justification}"
        )
    return descriptions


def _report(
    descriptions: list[str],
    exclusions: tuple[Exclusion, ...],
    findings: list[dict[str, Any]],
    assessment: dict[str, Any],
) -> str:
    lines = [
        f"Prévia sintética de system-a, sem execução. {len(descriptions)} operações propostas; "
        f"{len(exclusions)} eventos preservados; {len(findings)} pendências de topologia/personalização."
    ]
    lines.extend(row["reason"] for row in assessment["already_conforming"])
    lines.extend(row["reason"] for row in assessment["pending"])
    lines.extend(descriptions)
    for code in sorted({f["code"] for f in findings}):
        affected = [f"{f['keypad_id']} botão {f['button']}" for f in findings if f["code"] == code]
        lines.append(f"{code}: {REASONS[code]} {', '.join(affected)}.")
    lines.append("O hash identifica o plano; não é autorização." if descriptions else "Sem plano ou hash.")
    return "\n".join(lines)


def build_preview(project: str = "system-a", intent: object = None) -> dict[str, Any]:
    """Compare desired keypad bindings to the synthetic snapshot; never apply them.

    ``intent`` is None (use the demo) or an exact JSON object with ``target``
    (full fixture identity) and ``bindings``. Each binding specifies keypad_id,
    logical button number, event and the entire ordered list of desired actions.
    ``result["intent"]`` is a JSON-serializable input for the same project.
    """
    identity = _select(project)
    try:
        request = _Intent.model_validate(_json_object(_example(identity) if intent is None else intent), strict=True)
    except ValueError:
        raise PreviewError("INVALID_INTENT", "A intenção não segue o contrato tipado da prévia.") from None
    if request.target != identity:
        raise PreviewError("TARGET_MISMATCH", "Identidade da intenção difere do projeto sintético.")
    sim, inventory, snapshot, audit = _read(identity)
    topology = read_topology(inventory)
    desired = _resolve(request, topology, inventory)
    changes, preserved, assessment = _assess(snapshot, desired)
    exclusions = _exclusions(topology, snapshot, preserved, {c.key for c in changes})
    plan = None
    if changes:
        plan = _compile(snapshot, changes, exclusions)
        _validate(plan, snapshot, changes, exclusions)
    diff = [c.diff().model_dump(mode="json") for c in changes]
    positions, findings = _evidence(topology, snapshot)
    descriptions = _describe_operations(plan, inventory) if plan else []

    return {
        "audit": audit,
        "snapshot": snapshot.model_dump(mode="json"),
        "positions": positions,
        "findings": findings,
        "assessment": assessment,
        "exclusions": [e.model_dump(mode="json") for e in exclusions],
        "explanations": [o.justification for o in plan.operations] if plan else [],
        "operation_summaries": descriptions,
        "report": _report(descriptions, exclusions, findings, assessment),
        "valid": plan is not None,
        "physical_effects": sim.physical_effects.count,
        "plan": plan.model_dump(mode="json") if plan else None,
        "hash": plan.plan_hash if plan else None,
        "diff": diff,
        "intent": request.model_dump(mode="json"),
        "inventory": inventory.model_dump(mode="json"),
    }
