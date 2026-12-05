"""Linked participants for processes (docs/plans/linked_process_participants.md, retired 2026-11-09; git show 43e1dca:docs/plans/linked_process_participants.md; checks L1 and L2).

A process may name participants resolved from its own entity `it` (ownership, an entity_ref field, or shared
location). Its effects on them commit in the same single Engine event, under the same write-scope enforcement.
The world here is the generated any-scenario truck world (bundle only); the causal models are written in the
tests because they exercise the compiler/Engine contract, not generation (generation is checked by L4/L5).
"""
from __future__ import annotations

import json
import sys
import unittest
from copy import deepcopy
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO), str(REPO / "src")]

from scripts.run_authored_world import build_engine  # noqa: E402
from world_substrate.action_authoring import ActionDeclarationError, CausalModel  # noqa: E402
from world_substrate.engine import ScopeViolation  # noqa: E402
from world_substrate.mechanisms.time import ClockAdvanceProcess  # noqa: E402

TRUCK = json.loads((REPO / "tests/fixtures/scenario_spec/truck_world.json").read_text())
BUNDLE = TRUCK["bundle"]
BASE = deepcopy(TRUCK["causal_model"])
BASE.pop("review", None)

DRIVE_LINKED = {
    "process_id": "drive-with-driver",
    "rationale": "A driving vehicle carries its driver: both advance ten miles per tick.",
    "selector": {"categories": ["vehicle"], "components": ["vehicle"]},
    "participants": {"driver": {"link": "owner_of_it", "selector": {"categories": ["driver"], "components": ["driver"]}}},
    "checks": [{"label": "the vehicle is driving", "op": "eq",
                "left": {"participant": {"name": "it", "path": "components.vehicle.operational_status"}},
                "right": {"literal": "linked-driving"}}],
    "effects": [
        {"participant": "it", "path": "components.vehicle.road_position", "op": "add", "value": {"literal": 10}},
        {"participant": "driver", "path": "components.driver.road_position", "op": "add", "value": {"literal": 10}},
    ],
}


def _causal(*processes):
    c = deepcopy(BASE)
    c["processes"] = list(processes)
    return c


def _bundle(status="linked-driving"):
    b = deepcopy(BUNDLE)
    next(e for e in b["entities"] if e["id"] == "delivery-vehicle")["components"]["vehicle"]["operational_status"] = status
    return b


def _pos(engine, eid, comp):
    return engine.world.entities[eid].as_dict()["components"][comp]["road_position"]


class CompilerTests(unittest.TestCase):  # L1
    def test_accepts_linked_participants_and_derives_scope(self):
        model = CausalModel.from_dict(_causal(DRIVE_LINKED), bundle=_bundle())
        process = model.processes[0]
        self.assertEqual(list(process.participants), ["driver"])
        self.assertIn("entities.<driver>.components.driver.road_position", process.write_paths)
        self.assertIn("entities.<it>.ownership.owner_ref", process.read_paths)

    def test_rejects_unknown_link(self):
        bad = deepcopy(DRIVE_LINKED)
        bad["participants"]["driver"]["link"] = "nearest"
        with self.assertRaisesRegex(ActionDeclarationError, "unknown link"):
            CausalModel.from_dict(_causal(bad), bundle=_bundle())

    def test_rejects_ref_to_a_field_that_is_not_an_entity_ref(self):
        bad = deepcopy(DRIVE_LINKED)
        bad["participants"]["driver"]["link"] = "ref:vehicle.fuel"
        with self.assertRaisesRegex(ActionDeclarationError, "entity_ref"):
            CausalModel.from_dict(_causal(bad), bundle=_bundle())

    def test_rejects_effect_on_undeclared_participant(self):
        bad = deepcopy(DRIVE_LINKED)
        bad["participants"] = {}
        with self.assertRaisesRegex(ActionDeclarationError, "unknown participant"):
            CausalModel.from_dict(_causal(bad), bundle=_bundle())

    def test_process_without_participants_is_unchanged(self):
        plain = {k: v for k, v in DRIVE_LINKED.items() if k != "participants"}
        plain["effects"] = plain["effects"][:1]
        process = CausalModel.from_dict(_causal(plain), bundle=_bundle()).processes[0]
        self.assertEqual(process.participants, {})
        self.assertNotIn("entities.<it>.ownership.owner_ref", process.read_paths)


class EngineTests(unittest.TestCase):  # L2
    @pytest.mark.req("causal-model-authoring/a-process-changes-linked-entities")
    def test_one_event_changes_the_vehicle_and_its_driver(self):
        engine, _, _ = build_engine(_bundle(), _causal(DRIVE_LINKED))
        engine.registry.register_process(ClockAdvanceProcess())
        events = [e for e in engine.advance(1)["events"] if e["rule_id"] == "drive-with-driver"]
        self.assertEqual(len(events), 1)
        changed = {c["path"] for c in events[0]["changes"]}
        self.assertIn("entities.delivery-vehicle.components.vehicle.road_position", changed)
        self.assertIn("entities.delivery-driver.components.driver.road_position", changed)
        self.assertEqual(_pos(engine, "delivery-vehicle", "vehicle"), 10)
        self.assertEqual(_pos(engine, "delivery-driver", "driver"), 10)
        self.assertEqual(engine.world.entities["delivery-driver"].last_cause_event_id, events[0]["event_id"])

    def test_link_that_resolves_to_nothing_means_not_due(self):
        b = _bundle()
        next(e for e in b["entities"] if e["id"] == "delivery-vehicle")["owner_ref"] = "unowned"
        engine, _, _ = build_engine(b, _causal(DRIVE_LINKED))
        self.assertEqual([e for e in engine.advance(1)["events"] if e["rule_id"] == "drive-with-driver"], [])
        self.assertEqual(_pos(engine, "delivery-vehicle", "vehicle"), 0)

    def test_out_of_scope_linked_write_is_refused_with_nothing_changed(self):
        engine, _, _ = build_engine(_bundle(), _causal(DRIVE_LINKED))
        process = next(p for p in engine.registry.processes() if p.rule_id == "drive-with-driver")
        process.write_paths = tuple(p for p in process.write_paths if "<driver>" not in p)  # narrow the declared scope
        before = json.dumps(engine.world.material_dict(), sort_keys=True)
        with self.assertRaises(ScopeViolation):
            engine.advance(1)
        self.assertEqual(json.dumps(engine.world.material_dict(), sort_keys=True), before)


PENCIL_TRY5 = json.loads((REPO / "tests/fixtures/pencil-s3p3-try5.json").read_text())


class NullableRefLinkTests(unittest.TestCase):
    """Pencil s3p3 try 5 (defect H): a shipment's destination is entity_ref_or_null, empty until a delivery starts."""

    def test_a_ref_link_to_a_nullable_entity_ref_compiles(self):
        model = CausalModel.from_dict(deepcopy(PENCIL_TRY5["causal_model"]), bundle=deepcopy(PENCIL_TRY5["bundle"]))
        arrival = next(p for p in model.processes if p.process_id == "deliver-transit-pencils")
        self.assertEqual(arrival.participants["destination"]["link"], "ref:shipment.destination")

    def test_deliveries_arrive_and_the_shop_sells_in_a_scripted_run(self):
        from scripts.run_authored_world import run_world
        dry, _, _ = run_world(deepcopy(PENCIL_TRY5["bundle"]), deepcopy(PENCIL_TRY5["causal_model"]),
                              policy="scripted", max_turns=24)
        self.assertEqual(dry["summary"]["never_offered"], {})
        moves = [v.get("did", {}).get("kind") for t in dry["transcript"] for v in t["actors"].values()
                 if v.get("status") == "accepted"]
        arrivals = [w for t in dry["transcript"] for w in t.get("world_changes") or [] if w == "deliver-transit-pencils"]
        self.assertGreater(moves.count("sell-pencils"), 0)
        self.assertGreater(len(arrivals), 0)

    def test_a_ref_link_to_a_number_field_names_its_type(self):
        causal = deepcopy(PENCIL_TRY5["causal_model"])
        arrival = next(p for p in causal["processes"] if p["process_id"] == "deliver-transit-pencils")
        arrival["participants"]["destination"]["link"] = "ref:shipment.rounds_left"
        with self.assertRaisesRegex(ActionDeclarationError, "that field's type is integer"):
            CausalModel.from_dict(causal, bundle=deepcopy(PENCIL_TRY5["bundle"]))


PENCIL_S3P4 = json.loads((REPO / "tests/fixtures/pencil-s3p4-kept.json").read_text())


class DiscoveryReachesTheRightParticipantTests(unittest.TestCase):
    """Pencil s3p4 (defect I): buy-logs has 8 buyers x 8 sellers x 8 quantities, past the 256 discovery cap.

    Buyers came in id order, so the mill was never reached and the dry run said buy-logs (and the chain after it)
    could never happen, though live the mill bought logs and the shop sold pencils.
    """

    def test_every_move_is_offered_and_pencils_sell_in_a_scripted_run(self):
        from scripts.run_authored_world import run_world
        dry, _, _ = run_world(deepcopy(PENCIL_S3P4["bundle"]), deepcopy(PENCIL_S3P4["causal_model"]),
                              policy="scripted", max_turns=24)
        self.assertEqual(dry["summary"]["never_offered"], {})
        moves = [v.get("did", {}).get("kind") for t in dry["transcript"] for v in t["actors"].values()
                 if v.get("status") == "accepted"]
        self.assertGreater(moves.count("buy-logs"), 0)
        self.assertGreater(moves.count("sell-pencils"), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
