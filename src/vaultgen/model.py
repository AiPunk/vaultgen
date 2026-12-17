"""The vault model: hubs, links and satellites, read from YAML and validated."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml


class ModelError(ValueError):
    pass


@dataclass(frozen=True)
class Hub:
    name: str
    business_key: list[str]
    source: str


@dataclass(frozen=True)
class Link:
    name: str
    hubs: list[str]
    source: str
    keys: dict[str, list[str]]  # hub name -> business key columns in the link's source


@dataclass(frozen=True)
class Satellite:
    name: str
    parent: str  # hub or link name
    source: str
    attributes: dict[str, str]  # column -> SQL type
    keys: list[str] = field(default_factory=list)  # parent key columns in the satellite's source


@dataclass
class VaultModel:
    name: str
    record_source: str
    hubs: dict[str, Hub]
    links: dict[str, Link]
    satellites: dict[str, Satellite]

    @classmethod
    def from_yaml(cls, path: str | Path) -> VaultModel:
        return cls.from_dict(yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {})

    @classmethod
    def from_dict(cls, d: dict) -> VaultModel:
        hubs = {}
        for h in d.get("hubs", []):
            _require(h, ["name", "business_key", "source"], "hub")
            hubs[h["name"]] = Hub(h["name"], _as_list(h["business_key"]), h["source"])

        links = {}
        for ln in d.get("links", []):
            _require(ln, ["name", "hubs", "source"], "link")
            unknown = [x for x in ln["hubs"] if x not in hubs]
            if unknown:
                raise ModelError(f"link {ln['name']}: unknown hub(s) {unknown}")
            if len(set(ln["hubs"])) != len(ln["hubs"]):
                raise ModelError(f"link {ln['name']}: a hub may appear only once")
            keys = {
                hub: _as_list((ln.get("keys") or {}).get(hub, hubs[hub].business_key))
                for hub in ln["hubs"]
            }
            links[ln["name"]] = Link(ln["name"], list(ln["hubs"]), ln["source"], keys)

        sats = {}
        for s in d.get("satellites", []):
            _require(s, ["name", "parent", "source", "attributes"], "satellite")
            parent = s["parent"]
            if parent in hubs:
                default_keys = hubs[parent].business_key
            elif parent in links:
                default_keys = [c for hub in links[parent].hubs for c in links[parent].keys[hub]]
            else:
                raise ModelError(f"satellite {s['name']}: unknown parent {parent!r}")
            attrs = s["attributes"]
            if isinstance(attrs, list):
                attrs = {a: "VARCHAR" for a in attrs}
            if not attrs:
                raise ModelError(f"satellite {s['name']}: needs at least one attribute")
            sats[s["name"]] = Satellite(
                s["name"], parent, s["source"], dict(attrs), _as_list(s.get("keys", default_keys))
            )

        names = list(hubs) + list(links) + list(sats)
        dupes = {n for n in names if names.count(n) > 1}
        if dupes:
            raise ModelError(f"names must be unique across hubs, links and satellites: {sorted(dupes)}")
        if not hubs:
            raise ModelError("the model needs at least one hub")

        return cls(d.get("name", "vault"), d.get("record_source", "unknown"), hubs, links, sats)

    def parent_hubs(self, sat: Satellite) -> list[str]:
        return [sat.parent] if sat.parent in self.hubs else self.links[sat.parent].hubs


def _require(d: dict, keys: list[str], kind: str) -> None:
    missing = [k for k in keys if not d.get(k)]
    if missing:
        raise ModelError(f"{kind} {d.get('name', '?')}: missing {', '.join(missing)}")


def _as_list(v) -> list[str]:
    return [v] if isinstance(v, str) else list(v)
