"""Pure fixture policy and adapter. Revisions identify immutable local catalogs."""
import hashlib
import json
import unicodedata
from dataclasses import dataclass
from graphlib import TopologicalSorter
from types import MappingProxyType
from typing import Protocol


@dataclass(frozen=True)
class Route:
    role: str
    capability: str
    parents: tuple = ()


_APPROVED_ROUTES = MappingProxyType({
    "analyst": Route("analyst", "research.fixture"),
    "brief": Route("creative-director", "brief.fixture", ("analyst",)),
    "copy": Route("copy-specialist", "copy.draft", ("brief",)),
    "design": Route("design-specialist", "design.draft", ("brief",)),
    "video": Route("video-specialist", "video.draft", ("brief", "copy", "design")),
    "voice": Route("voice-specialist", "voice.draft", ("brief", "copy")),
})
REGISTRY = dict(_APPROVED_ROUTES)
PRODUCTION = {"copy", "design", "video", "voice"}
_APPROVED_POLICY = MappingProxyType(dict(registry="local-v1", graph="six-v1", adapter="fixture-v1", catalog="cedar-v1",
              tariff="fixture-usd-v1", seed=1, attempts=3, lease=30, output_tokens=128))
POLICY = dict(_APPROVED_POLICY)


def resolve_policy():
    if POLICY != _APPROVED_POLICY:
        raise ValueError("Unsupported fixture configuration")
    return dict(_APPROVED_POLICY)


def canonical(value):
    def normalize(item):
        if isinstance(item, str):
            return unicodedata.normalize("NFC", item)
        if isinstance(item, dict):
            pairs = {normalize(k): normalize(v) for k, v in item.items() if isinstance(k, str)}
            if len(pairs) != len(item):
                raise ValueError("Invalid or duplicate normalized key")
            return pairs
        if isinstance(item, (list, tuple)):
            return [normalize(v) for v in item]
        if item is None or type(item) in (bool, int):
            return item
        raise ValueError("Unsupported fixture data")
    return json.dumps(normalize(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def graph(registry, tasks):
    if set(registry) != set(_APPROVED_ROUTES) or set(tasks) != PRODUCTION or len(set(tasks.values())) != 4:
        raise ValueError("Incomplete or duplicate fixture routes")
    dependencies = {}
    for key, route in registry.items():
        if route != _APPROVED_ROUTES[key] or set(route.parents) - registry.keys():
            raise ValueError("Unsupported capability or dependency")
        dependencies[key] = route.parents
    tuple(TopologicalSorter(dependencies).static_order())
    return {key: dict(role=r.role, operation=r.capability, parents=sorted(r.parents),
                      schema=r.capability + ".v1", task_id=tasks.get(key))
            for key, r in sorted(registry.items())}


def tokens(value):
    return (len(canonical(value).encode()) + 3) // 4


def estimate(input_tokens, output_tokens):
    return (input_tokens * 100_000 + output_tokens * 200_000 + 999_999) // 1_000_000


@dataclass(frozen=True)
class Result:
    artifact: dict
    adapter_revision: str = "fixture-v1"


@dataclass(frozen=True)
class TypedFailure:
    code: str
    observed_usage: tuple | None = None


class Adapter(Protocol):
    def execute(self, content: dict, *, deadline: int, output_tokens: int) -> Result | TypedFailure: ...


class FixtureAdapter:
    def execute(self, content, *, deadline, output_tokens):
        fingerprint = digest(content)
        choice = ("Cedar", "Maple")[int(fingerprint[0], 16) % 2]
        return Result(dict(format=content["schema"], synthetic=True,
                           text=f"{choice} {content['operation']} {fingerprint[:16]}"))
