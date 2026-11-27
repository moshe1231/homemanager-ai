"""Join synthetic keypad artwork to topology; retain every ambiguous candidate."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from importlib.resources import files

from hermes_homemanager.domain import SystemInventory

REASONS = {
    "E1": "Entrada compartilhada; paralelo não confirmado.",
    "E2": "Botão repetido na topologia; não renumerado.",
    "E3": "Salto na numeração; botão sem ligação.",
    "E4": "Entrada compartilhada entre ambientes ou funções incompatíveis.",
    "E5": "Módulo ausente no inventário.",
    "E6": "Entrada inexistente ou desabilitada.",
    "NO_LINK": "Sem ligação documentada.",
    "NO_ICON": "Sem personalização documentada.",
}


@dataclass(frozen=True)
class Link:
    module_id: str
    index: int
    environment: str


@dataclass(frozen=True)
class Position:
    keypad_id: str
    button: int
    position: int | None
    icon: str | None
    links: tuple[Link, ...]
    issues: tuple[str, ...]


@dataclass(frozen=True)
class Topology:
    positions: tuple[Position, ...]


def read_topology(inventory: SystemInventory) -> Topology:
    data = files("hermes_homemanager").joinpath("preview_data")
    artwork = json.loads(data.joinpath("system-a-keypads.json").read_text(encoding="utf-8"))
    # Dict insertion order retains the *physical* order, not the printed button number.
    layout: dict[tuple[str, int], tuple[int | None, str | None]] = {}
    for pad in artwork["keypads"]:
        for physical_index, button in enumerate(pad["physical_order"], 1):
            layout[pad["keypad_id"], button] = physical_index, pad["buttons"][str(button)]

    links: defaultdict[tuple[str, int], list[Link]] = defaultdict(list)
    owners: defaultdict[tuple[str, int], set[tuple[str, int]]] = defaultdict(set)
    last: dict[str, int] = {}
    with data.joinpath("system-a-topology.csv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            pad_id, button = row["keypad_id"], int(row["button"])
            key = pad_id, button
            last[pad_id] = max(button, last.get(pad_id, 0))
            layout.setdefault(key, (None, None))
            link = Link(row["module_id"], int(row["input_index"]), row["environment"])
            links[key].append(link)
            owners[link.module_id, link.index].add(key)

    modules = {m.module_id for m in inventory.modules}
    active = {(k.module_id, k.input_index) for k in inventory.key_events()}
    positions = []
    for key, (pos, icon) in layout.items():
        pad_id, button = key
        candidates = links[key]
        issues = set()
        if not candidates:
            issues.add("E3" if button < last.get(pad_id, 0) else "NO_LINK")
        if len(candidates) > 1:
            issues.add("E2")
        if not icon:
            issues.add("NO_ICON")
        for link in candidates:
            address = link.module_id, link.index
            if link.module_id not in modules:
                issues.add("E5")
            elif address not in active:
                issues.add("E6")
            if len(owners[address]) > 1:
                uses = {
                    (other.environment, layout[k][1])
                    for k in owners[address]
                    for other in links[k]
                    if (other.module_id, other.index) == address
                }
                issues.add("E4" if len(uses) > 1 else "E1")
        positions.append(Position(pad_id, button, pos, icon, tuple(candidates), tuple(sorted(issues))))
    return Topology(tuple(positions))
