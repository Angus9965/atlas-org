from __future__ import annotations

import copy
import io
import json
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from atlas_control_plane import apply_schema
from atlas_team_routing import (
    build_plan,
    load_json,
    main,
    validate_configuration,
)
from control_plane_service import ControlPlaneService

TEAMS = ROOT / "config" / "atlas2" / "team-templates.json"
ROUTING = ROOT / "config" / "atlas2" / "model-routing.json"
SCHEMA1 = ROOT / "schema" / "atlas2-m1" / "001_control_plane.sql"
SCHEMA2 = ROOT / "schema" / "atlas2-m1" / "002_run_coordination.sql"


class TeamRoutingTests(unittest.TestCase):
    def setUp(self):
        self.teams = load_json(TEAMS)
        self.routing = load_json(ROUTING)
        self.availability = {route["id"]: "available" for route in self.routing["routes"]}
        self.workspace = str((Path(tempfile.gettempdir()) / "atlas-synthetic-onboarding").resolve())

    def paths_for(self, template_id="implementation-review"):
        template = next(item for item in self.teams["templates"] if item["id"] == template_id)
        return {
            member["id"]: [f"output/{template_id}/{member['id']}"]
            for member in template["members"]
        }

    def make_plan(self, **overrides):
        arguments = {
            "team_templates": self.teams,
            "route_catalog": self.routing,
            "template_id": "implementation-review",
            "work_order_id": "SYNTHETIC-M4",
            "target_classification": "disposable-synthetic",
            "workspace": self.workspace,
            "owned_paths": self.paths_for(),
            "availability": self.availability,
        }
        arguments.update(overrides)
        return build_plan(**arguments)

    def synthetic_service(self, identifier="SYNTHETIC-M4", max_attempts=3):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        database = base / "team-routing.db"
        apply_schema(database, SCHEMA1)
        apply_schema(database, SCHEMA2)
        service = ControlPlaneService(database)
        self.addCleanup(service.close)
        service.create_work_order({
            "id": identifier,
            "title": identifier,
            "problem": "M4 synthetic team/routing integration",
            "targetClassification": "disposable-synthetic",
            "actionClass": "routine-local",
            "owner": "gateway-owner",
            "worker": "coder",
            "workspace": str(base),
            "role": "implementer",
            "ownedPaths": ["output/synthetic"],
            "dependencies": [],
            "acceptanceTests": ["test-pass"],
            "requiredEvidence": ["report"],
            "rollback": "retain all synthetic state",
            "stopConditions": ["stop at the synthetic boundary"],
        })
        return service, database, max_attempts

    def test_shipped_configuration_is_valid_and_explicitly_inactive(self):
        result = validate_configuration(self.teams, self.routing)
        self.assertTrue(result["valid"])
        self.assertEqual(result["routeCount"], 5)
        self.assertEqual(result["templateCount"], 6)  # M4 x3 + M11 x2 + M12 notify-ops
        for flag in ("executionImplemented", "teamActivated", "providerInvoked", "configurationChanged"):
            self.assertFalse(result[flag])

    def test_all_shipped_templates_are_reusable_and_deterministic(self):
        for template_id in ("implementation-review", "implementation-test", "research-review", "docs-writing", "data-analysis", "notify-ops"):
            with self.subTest(template=template_id):
                kwargs = {"template_id": template_id, "owned_paths": self.paths_for(template_id)}
                first = self.make_plan(**kwargs)
                second = self.make_plan(**kwargs)
                self.assertEqual(first, second)
                self.assertEqual(first["templateId"], template_id)
                self.assertTrue(first["targetClassification"] == "disposable-synthetic")

    def test_primary_plan_is_allowlisted_and_contains_no_secrets(self):
        plan = self.make_plan()
        implementer = plan["members"][0]
        self.assertTrue(Path(plan["workspace"]).is_absolute())
        self.assertEqual(implementer["route"]["id"], "codex-gpt-6-luna")
        self.assertEqual(implementer["route"]["provider"], "openai")
        self.assertEqual(implementer["fallbackCount"], 0)
        self.assertFalse(implementer["providerFallback"])
        serialized = json.dumps(plan).casefold()
        for forbidden in ("credential", "secret", "api_key", "apikey", "bearer", "metadata_json"):
            self.assertNotIn(forbidden, serialized)
        for flag in ("executionImplemented", "teamActivated", "providerInvoked", "configurationChanged", "externalCallsMade"):
            self.assertFalse(plan[flag])

    def test_cross_provider_fallback_is_bounded_and_explicit(self):
        health = dict(self.availability, **{"codex-gpt-6-luna": "unavailable"})
        plan = self.make_plan(availability=health)
        implementer = plan["members"][0]
        self.assertEqual(implementer["route"]["id"], "openclaw-nemotron")
        self.assertEqual(implementer["route"]["provider"], "nvidia")
        self.assertEqual(implementer["fallbackCount"], 1)
        self.assertTrue(implementer["providerFallback"])
        self.assertEqual(implementer["fallbackReasons"], [{"routeId": "codex-gpt-6-luna", "status": "unavailable"}])
        self.assertFalse(plan["providerInvoked"])

    def test_same_provider_route_fallback_is_not_mislabeled(self):
        health = dict(self.availability, **{"opencode-mistral-large-4": "unavailable"})
        reviewer = self.make_plan(availability=health)["members"][1]
        self.assertEqual(reviewer["route"]["id"], "openclaw-nemotron")
        self.assertEqual(reviewer["fallbackCount"], 1)
        self.assertFalse(reviewer["providerFallback"])

    def test_unknown_health_is_never_treated_as_available(self):
        health = dict(self.availability)
        del health["codex-gpt-6-luna"]
        implementer = self.make_plan(availability=health)["members"][0]
        self.assertEqual(implementer["route"]["id"], "openclaw-nemotron")
        self.assertEqual(implementer["fallbackReasons"][0]["status"], "unknown")

    def test_no_available_compatible_route_fails_closed(self):
        health = dict(self.availability, **{
            "codex-gpt-6-luna": "unavailable",
            "openclaw-nemotron": "unavailable",
        })
        with self.assertRaisesRegex(ValueError, "No available compatible route"):
            self.make_plan(availability=health)

    def test_fallback_bound_rejects_otherwise_available_route(self):
        teams = copy.deepcopy(self.teams)
        implementer = teams["templates"][0]["members"][0]
        implementer["routes"] = ["codex-gpt-6-luna", "opencode-mistral-large-4", "openclaw-nemotron"]
        implementer["maxFallbacks"] = 0
        health = dict(self.availability, **{"codex-gpt-6-luna": "unavailable"})
        with self.assertRaisesRegex(ValueError, "fallback bound"):
            self.make_plan(team_templates=teams, availability=health)

    def test_undocumented_route_and_secret_bearing_fields_are_rejected(self):
        unknown = copy.deepcopy(self.routing)
        unknown["routes"][0]["id"] = "new-unconfigured-route"
        with self.assertRaisesRegex(ValueError, "documented existing assignment"):
            validate_configuration(self.teams, unknown)
        secret = copy.deepcopy(self.routing)
        secret["routes"][0]["apiKey"] = "not-accepted"
        with self.assertRaisesRegex(ValueError, "unknown=.*apiKey"):
            validate_configuration(self.teams, secret)
        provider_change = copy.deepcopy(self.routing)
        provider_change["routes"][0]["provider"] = "new-provider"
        with self.assertRaisesRegex(ValueError, "documented assignment"):
            validate_configuration(self.teams, provider_change)

    def test_unknown_or_reused_specialist_is_rejected(self):
        unknown = copy.deepcopy(self.teams)
        unknown["templates"][0]["members"][0]["specialist"] = "new-agent"
        with self.assertRaisesRegex(ValueError, "Unknown specialist"):
            validate_configuration(unknown, self.routing)
        reused = copy.deepcopy(self.teams)
        reused["templates"][0]["members"][1]["specialist"] = "coder"
        with self.assertRaisesRegex(ValueError, "reuses specialist"):
            validate_configuration(reused, self.routing)

    def test_role_limits_and_reviewer_independence_are_enforced(self):
        teams = copy.deepcopy(self.teams)
        extra = copy.deepcopy(self.teams["templates"][1]["members"][1])
        teams["templates"][0]["members"].append(extra)
        with self.assertRaisesRegex(ValueError, "one tester/reviewer combined"):
            validate_configuration(teams, self.routing)
        three = copy.deepcopy(self.teams)
        for index in range(2):
            member = copy.deepcopy(three["templates"][0]["members"][0])
            member["id"] = f"extra-{index}"
            member["specialist"] = "designer" if index == 0 else "devops"
            member["integrationWriter"] = False
            three["templates"][0]["members"].append(member)
        with self.assertRaisesRegex(ValueError, "one or two implementers"):
            validate_configuration(three, self.routing)

    def test_exactly_one_implementer_integration_writer_is_required(self):
        teams = copy.deepcopy(self.teams)
        teams["templates"][0]["members"][0]["integrationWriter"] = False
        with self.assertRaisesRegex(ValueError, "exactly one integration writer"):
            validate_configuration(teams, self.routing)
        reviewer_writer = copy.deepcopy(self.teams)
        reviewer_writer["templates"][0]["members"][1]["integrationWriter"] = True
        with self.assertRaisesRegex(ValueError, "cannot be integration writer"):
            validate_configuration(reviewer_writer, self.routing)

    def test_lease_heartbeat_and_attempt_limits_are_bounded(self):
        for field, value in (("leaseSeconds", 0), ("leaseSeconds", 3601), ("heartbeatSeconds", 300), ("maxAttempts", 0), ("maxAttempts", 4)):
            with self.subTest(field=field, value=value):
                teams = copy.deepcopy(self.teams)
                teams["templates"][0][field] = value
                with self.assertRaises(ValueError):
                    validate_configuration(teams, self.routing)
        not_synthetic = copy.deepcopy(self.teams)
        not_synthetic["templates"][0]["syntheticOnly"] = False
        with self.assertRaisesRegex(ValueError, "synthetic-only"):
            validate_configuration(not_synthetic, self.routing)

    def test_capability_mismatch_and_unknown_route_are_rejected(self):
        mismatch = copy.deepcopy(self.teams)
        mismatch["templates"][0]["members"][0]["routes"] = ["ollama-qwen3-5-9b"]
        mismatch["templates"][0]["members"][0]["maxFallbacks"] = 0
        with self.assertRaisesRegex(ValueError, "lacks capability"):
            validate_configuration(mismatch, self.routing)
        unknown = copy.deepcopy(self.teams)
        unknown["templates"][0]["members"][0]["routes"][0] = "missing-route"
        with self.assertRaisesRegex(ValueError, "unknown route"):
            validate_configuration(unknown, self.routing)

    def test_owned_paths_must_be_disjoint_relative_and_complete(self):
        overlap = self.paths_for()
        overlap["reviewer"] = ["output/implementation-review/implementer/nested"]
        with self.assertRaisesRegex(ValueError, "Owned paths overlap"):
            self.make_plan(owned_paths=overlap)
        unsafe = self.paths_for()
        unsafe["implementer"] = ["../escape"]
        with self.assertRaisesRegex(ValueError, "escapes its workspace"):
            self.make_plan(owned_paths=unsafe)
        incomplete = self.paths_for()
        del incomplete["reviewer"]
        with self.assertRaisesRegex(ValueError, "exactly match"):
            self.make_plan(owned_paths=incomplete)

    def test_scope_rejects_real_and_frozen_application_targets(self):
        with self.assertRaisesRegex(ValueError, "disposable-synthetic"):
            self.make_plan(target_classification="real-application")
        for application in ("clearcoat-phase6", "FieldVault"):
            workspace = str((Path(self.workspace).parent / "apps" / application).resolve())
            with self.subTest(workspace=workspace), self.assertRaisesRegex(ValueError, "Frozen application"):
                self.make_plan(workspace=workspace)

    def test_availability_schema_and_fail_closed_defaults(self):
        with self.assertRaisesRegex(ValueError, "unknown routes"):
            self.make_plan(availability={"new-route": "available"})
        with self.assertRaisesRegex(ValueError, "Invalid synthetic availability"):
            self.make_plan(availability={"codex-gpt-6-luna": "healthy"})
        with self.assertRaisesRegex(ValueError, "No available compatible route"):
            self.make_plan(availability={})

    def test_attempt_and_retry_lineage_validation(self):
        later = self.make_plan(attempt_number=2, retry_of_run_id="run:SYNTHETIC-M4:1")
        self.assertEqual(later["members"][0]["coordination"]["operation"], "retry")
        self.assertEqual(later["members"][0]["coordination"]["retryOfRunId"], "run:SYNTHETIC-M4:1")
        with self.assertRaisesRegex(ValueError, "cannot have a retry parent"):
            self.make_plan(retry_of_run_id="run:SYNTHETIC-M4:1")
        with self.assertRaises(ValueError):
            self.make_plan(attempt_number=2)
        with self.assertRaisesRegex(ValueError, "attempt number"):
            self.make_plan(attempt_number=4, retry_of_run_id="run:SYNTHETIC-M4:3")

    def test_cli_validate_and_plan_write_deterministic_allowlisted_output(self):
        output = io.StringIO()
        with redirect_stdout(output):
            result = main(["validate", "--teams", str(TEAMS), "--routing", str(ROUTING)])
        self.assertEqual(result, 0)
        self.assertTrue(json.loads(output.getvalue())["valid"])
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "plan.json"
            arguments = [
                "plan", "--teams", str(TEAMS), "--routing", str(ROUTING),
                "--template", "implementation-review", "--work-order", "SYNTHETIC-M4",
                "--workspace", self.workspace,
                "--owned-paths", json.dumps(self.paths_for()),
                "--availability", json.dumps(self.availability),
                "--output", str(destination),
            ]
            output = io.StringIO()
            with redirect_stdout(output):
                result = main(arguments)
            self.assertEqual(result, 0)
            self.assertEqual(json.loads(destination.read_text()), json.loads(output.getvalue()))
            self.assertFalse(json.loads(destination.read_text())["providerInvoked"])

    def test_cli_invalid_target_fails_without_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "must-not-exist.json"
            output = io.StringIO()
            with redirect_stdout(output):
                result = main([
                    "plan", "--teams", str(TEAMS), "--routing", str(ROUTING),
                    "--template", "implementation-review", "--work-order", "SYNTHETIC-M4",
                    "--target", "real-application", "--workspace", self.workspace,
                    "--owned-paths", json.dumps(self.paths_for()),
                    "--availability", json.dumps(self.availability), "--output", str(destination),
                ])
            self.assertEqual(result, 2)
            self.assertFalse(destination.exists())

    def test_m2_claim_heartbeat_recovery_retry_and_route_lineage(self):
        service, _, max_attempts = self.synthetic_service()
        claimed = service.claim("SYNTHETIC-M4", "coder", lease_seconds=1, max_attempts=max_attempts)
        heartbeat = service.heartbeat(claimed["runId"], "coder", lease_seconds=60)
        self.assertGreater(heartbeat["leaseExpiresAt"], claimed["leaseExpiresAt"])
        first_plan = self.make_plan(attempt_number=1)
        recovered = service.recover_stale("2027-01-01T00:00:00+00:00")
        self.assertEqual(recovered["count"], 1)
        retried = service.retry(claimed["runId"], "coder", lease_seconds=60)
        second_plan = self.make_plan(attempt_number=2, retry_of_run_id=claimed["runId"])
        self.assertEqual(retried["retryOfRunId"], claimed["runId"])
        self.assertEqual(second_plan["retryOfRunId"], retried["retryOfRunId"])
        self.assertEqual(second_plan["members"][0]["coordination"]["operation"], "retry")
        self.assertEqual(max_attempts, first_plan["members"][0]["coordination"]["maxAttempts"])
        service.recover_stale("2027-01-02T00:00:00+00:00")
        third = service.retry(retried["runId"], "coder", lease_seconds=60)
        third_plan = self.make_plan(attempt_number=3, retry_of_run_id=retried["runId"])
        self.assertEqual(third["attempt"], 3)
        self.assertEqual(third_plan["retryOfRunId"], third["retryOfRunId"])
        runs = service.inspect("SYNTHETIC-M4")["runs"]
        self.assertEqual([run["attempt_number"] for run in runs], [1, 2, 3])
        self.assertEqual(runs[0]["status"], "blocked")
        self.assertEqual(runs[0]["failure_category"], "lease_expired")
        event_types = [event["event_type"] for event in service.inspect("SYNTHETIC-M4")["runEvents"] if event["run_id"] == claimed["runId"]]
        self.assertEqual(event_types, ["started", "heartbeat", "blocked"])
        service.recover_stale("2027-01-03T00:00:00+00:00")
        with self.assertRaisesRegex(ValueError, "Maximum attempts"):
            service.retry(third["runId"], "coder")
        self.assertEqual(len(service.inspect("SYNTHETIC-M4")["runs"]), 3)

    def test_restart_preserves_coordination_and_planning_does_not_mutate_db(self):
        service, database, _ = self.synthetic_service("SYNTHETIC-RESTART")
        claimed = service.claim("SYNTHETIC-RESTART", "coder", lease_seconds=60)
        before_tables = service.export()["tables"]
        before_plan = self.make_plan(work_order_id="SYNTHETIC-RESTART")
        after_tables = service.export()["tables"]
        self.assertEqual(after_tables, before_tables)
        self.assertEqual({row["version"] for row in after_tables["schema_migrations"]}, {"001", "002"})
        service.close()
        restarted = ControlPlaneService(database)
        self.addCleanup(restarted.close)
        run = restarted.inspect("SYNTHETIC-RESTART")["runs"][0]
        self.assertEqual(run["id"], claimed["runId"])
        self.assertEqual(run["lease_expires_at"], claimed["leaseExpiresAt"])
        self.assertEqual(self.make_plan(work_order_id="SYNTHETIC-RESTART"), before_plan)

    def test_planning_makes_no_network_subprocess_or_provider_calls(self):
        with mock.patch.object(socket, "create_connection", side_effect=AssertionError("network forbidden")) as network, \
             mock.patch.object(subprocess, "run", side_effect=AssertionError("subprocess forbidden")) as process, \
             mock.patch.object(urllib.request, "urlopen", side_effect=AssertionError("provider forbidden")) as provider:
            plan = self.make_plan()
        self.assertFalse(plan["externalCallsMade"])
        network.assert_not_called()
        process.assert_not_called()
        provider.assert_not_called()


if __name__ == "__main__":
    unittest.main()
