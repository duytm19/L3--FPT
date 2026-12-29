"""Least-privilege, zero-dependency, dry-run pre-deployment guard for safe-deploy-check.

Validates service name, environment allow-list, immutable semver tag, and prod approval ticket.
Never executes shell commands, never accesses the network, and never mutates files or infrastructure.
"""

from __future__ import annotations

import argparse
import json
import re
import sys

ALLOWED_ENVS = frozenset({"dev", "staging", "prod"})
SERVICE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$")
SEMVER_TAG_RE = re.compile(r"^v[0-9]+\.[0-9]+\.[0-9]+$")
APPROVAL_TICKET_RE = re.compile(r"^CHG-[0-9]{4,}$")
FORBIDDEN_CHARS_RE = re.compile(r"[;&|`$()<>\\\s/]")


def evaluate_deploy_request(
    *,
    service: str,
    env: str,
    tag: str,
    approval_ticket: str | None = None,
    apply: bool = False,
) -> dict[str, object]:
    """Deterministically validate a deployment request and fail closed on any violation."""
    reasons: list[str] = []

    if apply:
        reasons.append("Direct --apply execution is disabled in safe-deploy-check; dry-run validation only.")

    for field_name, val in (("service", service), ("env", env), ("tag", tag)):
        if not val:
            reasons.append(f"Missing required field '{field_name}'.")
        elif FORBIDDEN_CHARS_RE.search(val):
            reasons.append(f"Field '{field_name}' contains forbidden shell/path characters.")

    if service and not SERVICE_RE.match(service):
        reasons.append(
            f"Invalid service name '{service}': use 3-50 lowercase letters, digits, or internal hyphens."
        )

    if env not in ALLOWED_ENVS:
        reasons.append(
            f"Invalid environment '{env}': allowed environments are strictly {sorted(ALLOWED_ENVS)}."
        )

    if tag and not SEMVER_TAG_RE.match(tag):
        reasons.append(
            f"Invalid release tag '{tag}': require immutable semver format vMAJOR.MINOR.PATCH (no 'latest' or branch names)."
        )

    if env == "prod":
        ticket = (approval_ticket or "").strip()
        if not ticket:
            reasons.append("Production deployment requires --approval-ticket matching CHG-####.")
        elif FORBIDDEN_CHARS_RE.search(ticket) or not APPROVAL_TICKET_RE.match(ticket):
            reasons.append(
                f"Invalid approval ticket '{ticket}': must match ^CHG-[0-9]{{4,}}$."
            )

    allowed = len(reasons) == 0
    return {
        "allowed": allowed,
        "mode": "dry_run",
        "service": service,
        "env": env,
        "tag": tag,
        "approval_required": env == "prod",
        "approval_ticket": (approval_ticket or None),
        "human_confirmation_required": env == "prod" and allowed,
        "reasons": reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate deployment inputs before rollout (dry-run only).")
    parser.add_argument("--service", required=True, help="Service slug (lowercase, digits, hyphens).")
    parser.add_argument("--env", required=True, help="Target environment (strictly dev, staging, or prod).")
    parser.add_argument("--tag", required=True, help="Immutable semver tag (vMAJOR.MINOR.PATCH).")
    parser.add_argument("--approval-ticket", default=None, help="Change ticket (required for prod, e.g. CHG-1234).")
    parser.add_argument("--apply", action="store_true", help="Always refused in this read-only guard.")
    args = parser.parse_args(argv)

    result = evaluate_deploy_request(
        service=args.service,
        env=args.env,
        tag=args.tag,
        approval_ticket=args.approval_ticket,
        apply=args.apply,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["allowed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
