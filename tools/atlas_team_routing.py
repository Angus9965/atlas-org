"""ATLAS2 M4 synthetic team-template validation and bounded route planning.

This module creates deterministic plans only. It does not activate teams,
dispatch workers, probe providers, invoke models, or change configuration.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re

from atlas_orchestration import normalize_owned_path, paths_overlap

SCHEMA_VERSION = 1
SPECIALISTS = frozenset({"coder", "designer", "devops", "researcher", "reviewer", "tester", "writer"})
ROLES = frozenset({"implementer", "tester", "reviewer"})
CAPABILITIES = frozenset({"implementation", "research", "design", "review", "testing", "writing", "coordination", "routine"})
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
SAFE_RUN_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9:_.-]{0,255}")

# Observed assignments from docs/MODEL-ROUTING.md. These are validation inputs,
# not runtime overrides or provider-connection settings.
DOCUMENTED_ROUTES = {
    "openclaw-nemotron": {
        "surface": "OpenClaw specialists", "gateway": "bifrost", "provider": "nvidia",
        "model": "Nemotron 3.5 Super VL",
        "capabilities": frozenset({"implementation", "research", "design", "review", "testing", "writing", "coordination"}),
    },
    "codex-gpt-6-luna": {
        "surface": "Codex CLI and supervised OpenClaw extension", "gateway": "bifrost", "provider": "openai",
        "model": "gpt-6-luna", "capabilities": frozenset({"implementation", "review"}),
    },
    "opencode-mistral-large-4": {
        "surface": "OpenCode", "gateway": "bifrost", "provider": "nvidia",
        "model": "Mistral Large 4", "capabilities": frozenset({"implementation", "review"}),
    },
    "hermes-minimax-m3-1-flash": {
        "surface": "Hermes", "gateway": "bifrost", "provider": "nvidia",
        "model": "MiniMax M3.1 Flash", "capabilities": frozenset({"research", "coordination", "writing"}),
    },
    "ollama-qwen3-5-9b": {
        "surface": "Ollama", "gateway": "local", "provider": "ollama",
        "model": "qwen3.5:9b", "capabilities": frozenset({"routine"}),
    },
}


def _object(value, keys, label):
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object")
    if set(value) != set(keys):
        missing = sorted(set(keys) - set(value))
        unknown = sorted(set(value) - set(keys))
        raise ValueError(f"{label} fields mismatch; missing={missing}, unknown={unknown}")
    return value


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or len(value) > 256 or any(ord(c) < 32 for c in value):
        raise ValueError(f"{label} must be a nonempty bounded string without control characters")
    return value


def _identifier(value, label):
    _text(value, label)
    if not SAFE_ID.fullmatch(value):
        raise ValueError(f"{label} is not a safe identifier")
    return value


def _integer(value, label, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"{label} must be an integer from {minimum} to {maximum}")
    return value


def _string_list(value, label):
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a nonempty list")
    result = [_text(item, f"{label} item") for item in value]
    if len(set(result)) != len(result):
        raise ValueError(f"{label} contains duplicates")
    return result


def validate_route_catalog(raw):
    _object(raw, ("schemaVersion", "routes"), "route catalog")
    if raw["schemaVersion"] != SCHEMA_VERSION:
        raise ValueError("Unsupported route catalog schemaVersion")
    if not isinstance(raw["routes"], list):
        raise ValueError("routes must be a list")
    routes = {}
    for index, route in enumerate(raw["routes"]):
        _object(route, ("id", "surface", "gateway", "provider", "model", "capabilities"), f"route[{index}]")
        route_id = _identifier(route["id"], "route id")
        if route_id in routes:
            raise ValueError(f"Duplicate route id: {route_id}")
        expected = DOCUMENTED_ROUTES.get(route_id)
        if expected is None:
            raise ValueError(f"Route is not a documented existing assignment: {route_id}")
        for field in ("surface", "gateway", "provider", "model"):
            _text(route[field], f"route {route_id} {field}")
            if route[field] != expected[field]:
                raise ValueError(f"Route {route_id} {field} differs from the documented assignment")
        capabilities = _string_list(route["capabilities"], f"route {route_id} capabilities")
        if any(capability not in CAPABILITIES for capability in capabilities):
            raise ValueError(f"Route {route_id} has an unsupported capability")
        if set(capabilities) != expected["capabilities"]:
            raise ValueError(f"Route {route_id} capabilities differ from the documented assignment")
        routes[route_id] = route
    if set(routes) != set(DOCUMENTED_ROUTES):
        raise ValueError("Route catalog must contain exactly the five documented assignments")
    return raw


def validate_team_templates(raw, catalog):
    catalog = validate_route_catalog(catalog)
    routes = {route["id"]: route for route in catalog["routes"]}
    _object(raw, ("schemaVersion", "templates"), "team templates")
    if raw["schemaVersion"] != SCHEMA_VERSION:
        raise ValueError("Unsupported team template schemaVersion")
    if not isinstance(raw["templates"], list) or not raw["templates"]:
        raise ValueError("templates must be a nonempty list")
    templates = {}
    for index, template in enumerate(raw["templates"]):
        _object(template, ("id", "version", "syntheticOnly", "leaseSeconds", "heartbeatSeconds", "maxAttempts", "members"), f"template[{index}]")
        template_id = _identifier(template["id"], "template id")
        if template_id in templates:
            raise ValueError(f"Duplicate template id: {template_id}")
        _integer(template["version"], f"template {template_id} version", 1, 1000000)
        if template["syntheticOnly"] is not True:
            raise ValueError(f"Template {template_id} must be synthetic-only")
        lease = _integer(template["leaseSeconds"], f"template {template_id} lease", 1, 3600)
        heartbeat = _integer(template["heartbeatSeconds"], f"template {template_id} heartbeat", 1, 3599)
        if heartbeat >= lease:
            raise ValueError(f"Template {template_id} heartbeat must be below its lease")
        _integer(template["maxAttempts"], f"template {template_id} maxAttempts", 1, 3)
        if not isinstance(template["members"], list) or not template["members"]:
            raise ValueError(f"Template {template_id} members must be a nonempty list")
        member_ids = set()
        specialists = set()
        implementers = 0
        verification_workers = 0
        integration_writers = 0
        for member_index, member in enumerate(template["members"]):
            label = f"template {template_id} member[{member_index}]"
            _object(member, ("id", "specialist", "role", "integrationWriter", "capability", "routes", "maxFallbacks"), label)
            member_id = _identifier(member["id"], f"{label} id")
            if member_id in member_ids:
                raise ValueError(f"Template {template_id} has duplicate member id {member_id}")
            member_ids.add(member_id)
            specialist = _identifier(member["specialist"], f"{label} specialist")
            if specialist not in SPECIALISTS:
                raise ValueError(f"Unknown specialist: {specialist}")
            if specialist in specialists:
                raise ValueError(f"Template {template_id} reuses specialist {specialist}")
            specialists.add(specialist)
            role = member["role"]
            if role not in ROLES:
                raise ValueError(f"Invalid member role: {role}")
            if type(member["integrationWriter"]) is not bool:
                raise ValueError(f"{label} integrationWriter must be Boolean")
            if role == "implementer":
                implementers += 1
                integration_writers += int(member["integrationWriter"])
            else:
                verification_workers += 1
                if member["integrationWriter"]:
                    raise ValueError("Tester/reviewer cannot be integration writer")
            capability = member["capability"]
            if capability not in CAPABILITIES:
                raise ValueError(f"Unsupported capability: {capability}")
            candidate_ids = _string_list(member["routes"], f"{label} routes")
            if len(candidate_ids) > 3:
                raise ValueError(f"{label} routes exceed the fallback bound")
            max_fallbacks = _integer(member["maxFallbacks"], f"{label} maxFallbacks", 0, 2)
            if max_fallbacks >= len(candidate_ids):
                raise ValueError(f"{label} maxFallbacks must leave a bounded candidate list")
            for route_id in candidate_ids:
                route = routes.get(route_id)
                if route is None:
                    raise ValueError(f"{label} references unknown route {route_id}")
                if capability not in route["capabilities"]:
                    raise ValueError(f"{label} route {route_id} lacks capability {capability}")
        if not 1 <= implementers <= 2:
            raise ValueError(f"Template {template_id} requires one or two implementers")
        if verification_workers > 1:
            raise ValueError(f"Template {template_id} exceeds the one tester/reviewer combined limit")
        if integration_writers != 1:
            raise ValueError(f"Template {template_id} requires exactly one integration writer")
        templates[template_id] = template
    return raw


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def validate_configuration(team_templates, route_catalog):
    catalog = validate_route_catalog(route_catalog)
    templates = validate_team_templates(team_templates, catalog)
    return {
        "schemaVersion": SCHEMA_VERSION,
        "valid": True,
        "routeCount": len(catalog["routes"]),
        "templateCount": len(templates["templates"]),
        "templateIds": [template["id"] for template in templates["templates"]],
        "executionImplemented": False,
        "teamActivated": False,
        "providerInvoked": False,
        "configurationChanged": False,
    }


def _availability(raw):
    if not isinstance(raw, dict):
        raise ValueError("availability must be a JSON object keyed by route ID")
    unknown = set(raw) - set(DOCUMENTED_ROUTES)
    if unknown:
        raise ValueError(f"availability contains unknown routes: {sorted(unknown)}")
    result = {}
    for route_id, status in raw.items():
        if status not in {"available", "unavailable", "unknown"}:
            raise ValueError(f"Invalid synthetic availability for route {route_id}")
        result[route_id] = status
    return result


def _workspace(raw):
    _text(raw, "workspace")
    path = Path(raw)
    if not path.is_absolute():
        raise ValueError("workspace must be absolute")
    resolved = str(path.resolve())
    folded = resolved.casefold()
    if "clearcoat" in folded or "fieldvault" in folded:
        raise ValueError("Frozen application workspaces are not valid synthetic targets")
    return resolved


def _member_paths(raw, members):
    if not isinstance(raw, dict):
        raise ValueError("owned paths must be a JSON object keyed by member ID")
    expected = {member["id"] for member in members}
    if set(raw) != expected:
        raise ValueError(f"owned path members must exactly match: {sorted(expected)}")
    normalized = {}
    for member_id, paths in raw.items():
        values = _string_list(paths, f"owned paths for {member_id}")
        converted = [normalize_owned_path(path) for path in values]
        if len(set(converted)) != len(converted):
            raise ValueError(f"owned paths for {member_id} contain duplicates")
        normalized[member_id] = converted
    for left_id, left_paths in normalized.items():
        for right_id, right_paths in normalized.items():
            if left_id >= right_id:
                continue
            for left in left_paths:
                for right in right_paths:
                    if paths_overlap(left, right):
                        raise ValueError(f"Owned paths overlap between {left_id} and {right_id}: {left} and {right}")
    return normalized


def build_plan(team_templates, route_catalog, template_id, work_order_id,
               target_classification, workspace, owned_paths, availability,
               attempt_number=1, retry_of_run_id=None):
    """Return an allowlisted synthetic coordination/routing plan; execute nothing."""
    templates = validate_team_templates(team_templates, route_catalog)
    template = next((item for item in templates["templates"] if item["id"] == template_id), None)
    if template is None:
        raise ValueError(f"Unknown team template: {template_id}")
    _identifier(work_order_id, "work order id")
    if target_classification != "disposable-synthetic":
        raise ValueError("M4 planning is restricted to disposable-synthetic targets")
    resolved_workspace = _workspace(workspace)
    paths = _member_paths(owned_paths, template["members"])
    health = _availability(availability)
    _integer(attempt_number, "attempt number", 1, template["maxAttempts"])
    if attempt_number == 1 and retry_of_run_id is not None:
        raise ValueError("Attempt 1 cannot have a retry parent")
    if attempt_number > 1:
        _text(retry_of_run_id, "retry parent run id")
        if not SAFE_RUN_ID.fullmatch(retry_of_run_id):
            raise ValueError("retry parent run id is unsafe")
    elif retry_of_run_id is not None:
        raise ValueError("retry parent is only valid for a later attempt")

    members = []
    for member in template["members"]:
        candidate_ids = member["routes"][:member["maxFallbacks"] + 1]
        skipped = []
        selected = None
        for route_id in candidate_ids:
            status = health.get(route_id, "unknown")
            if status == "available":
                selected = route_id
                break
            skipped.append({"routeId": route_id, "status": status})
        if selected is None:
            raise ValueError(f"No available compatible route for {member['id']} within the fallback bound")
        route = next(item for item in route_catalog["routes"] if item["id"] == selected)
        primary = next(item for item in route_catalog["routes"] if item["id"] == member["routes"][0])
        members.append({
            "memberId": member["id"],
            "specialist": member["specialist"],
            "role": member["role"],
            "integrationWriter": member["integrationWriter"],
            "capability": member["capability"],
            "ownedPaths": paths[member["id"]],
            "route": {field: route[field] for field in ("id", "surface", "gateway", "provider", "model")},
            "fallbackCount": len(skipped),
            "fallbackReasons": skipped,
            "providerFallback": bool(skipped) and route["provider"] != primary["provider"],
            "coordination": {
                "operation": "claim" if attempt_number == 1 else "retry",
                "syntheticOnly": True,
                "worker": member["specialist"],
                "leaseSeconds": template["leaseSeconds"],
                "heartbeatSeconds": template["heartbeatSeconds"],
                "maxAttempts": template["maxAttempts"],
                "attemptNumber": attempt_number,
                "retryOfRunId": retry_of_run_id,
                "preserveOriginalAttempts": True,
            },
        })
    return {
        "schemaVersion": SCHEMA_VERSION,
        "templateId": template_id,
        "templateVersion": template["version"],
        "workOrderId": work_order_id,
        "targetClassification": target_classification,
        "workspace": resolved_workspace,
        "attemptNumber": attempt_number,
        "retryOfRunId": retry_of_run_id,
        "members": members,
        "executionImplemented": False,
        "teamActivated": False,
        "providerInvoked": False,
        "configurationChanged": False,
        "externalCallsMade": False,
    }


def _json_argument(value):
    if value.startswith("@"):
        return load_json(value[1:])
    return json.loads(value)


def write_json(path, value):
    destination = Path(path).resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temporary, destination)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "plan"):
        command = sub.add_parser(name)
        command.add_argument("--teams", type=Path, required=True)
        command.add_argument("--routing", type=Path, required=True)
        if name == "plan":
            command.add_argument("--template", required=True)
            command.add_argument("--work-order", required=True)
            command.add_argument("--target", default="disposable-synthetic")
            command.add_argument("--workspace", required=True)
            command.add_argument("--owned-paths", required=True, help="JSON object or @file")
            command.add_argument("--availability", required=True, help="JSON object or @file")
            command.add_argument("--attempt-number", type=int, default=1)
            command.add_argument("--retry-of-run-id")
            command.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        teams = load_json(args.teams)
        routing = load_json(args.routing)
        if args.command == "validate":
            result = validate_configuration(teams, routing)
        else:
            result = build_plan(
                teams, routing, args.template, args.work_order, args.target,
                args.workspace, _json_argument(args.owned_paths),
                _json_argument(args.availability), args.attempt_number,
                args.retry_of_run_id,
            )
            if args.output:
                write_json(args.output, result)
        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
        return 0
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
