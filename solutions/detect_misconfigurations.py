#!/usr/bin/env python3
"""Detect teaching misconfigurations in lab Compose files.

Educational use only. Reports privileged mode, host-root mounts, Docker socket
bind-mounts, overly broad published ports, and example secrets. Does not exploit
or mutate running systems.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import re
import sys
from pathlib import Path

import yaml

FINDING_SOCKET = "docker-socket-mount"
FINDING_PRIVILEGED = "privileged"
FINDING_HOST_ROOT = "host-root-mount"
FINDING_EXAMPLE_SECRET = "example-secret-in-env"
FINDING_PUBLISHED_PORT = "published-port"

EXAMPLE_SECRET_MARKERS = (
    "AKIAIOSFODNN7EXAMPLE",
    "SuperSecret123!",
    "password123",
)

LOOPBACK_MARKERS = ("localhost",)

# Compose interpolation: ${VAR:-default} or ${VAR-default}. The detector reads
# raw YAML, so an expression is resolved to its documented default; an
# expression with no default is unresolved and must not be assumed loopback.
_INTERPOLATION = re.compile(r"\$\{[A-Za-z_][A-Za-z0-9_]*(?::?-(.*?))?\}")


def load_compose(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a mapping")
    return data


def _volume_strings(service: dict) -> list[str]:
    volumes = service.get("volumes") or []
    out: list[str] = []
    for item in volumes:
        if isinstance(item, str):
            out.append(item)
        elif isinstance(item, dict):
            source = item.get("source") or item.get("host") or ""
            target = item.get("target") or item.get("container") or ""
            out.append(f"{source}:{target}")
    return out


def _resolve_interpolation(value: str) -> str | None:
    """Resolve Compose ``${VAR:-default}`` expressions to their default.

    Returns None when an expression has no default to resolve to, so callers
    can treat the value as unknown instead of guessing it is loopback. Note
    the limit: a runtime override (e.g. LAB_BIND_ADDRESS=0.0.0.0) is not
    visible in raw YAML; CI should also run the detector against
    ``docker compose config`` output when overrides are in play.
    """
    unresolved = False

    def _sub(match: re.Match) -> str:
        nonlocal unresolved
        if match.group(1) is None:
            unresolved = True
            return ""
        return match.group(1)

    resolved = _INTERPOLATION.sub(_sub, value)
    return None if unresolved else resolved


def _ip_is_loopback(value: str) -> bool:
    """True only when the host value parses as a loopback address.

    Parses with ipaddress instead of substring matching: 2001:db8::1 is not
    loopback even though it contains "::1", and 127.0.0.2 is loopback even
    though it is not the literal 127.0.0.1.
    """
    resolved = _resolve_interpolation(value.strip())
    if resolved is None:
        return False
    text = resolved.strip().lower().strip("[]")
    if text in LOOPBACK_MARKERS:
        return True
    try:
        return ipaddress.ip_address(text).is_loopback
    except ValueError:
        return False


def _short_form_host(text: str) -> str | None:
    """Host portion of a short-form port mapping, or None when omitted.

    Handles ``host:published:target``, ``published:target``, ``target`` and
    bracketed IPv6 hosts, after resolving Compose interpolation to defaults.
    """
    resolved = _resolve_interpolation(text)
    if resolved is None:
        return ""  # unknown host: caller treats as not loopback
    body = re.sub(r"/(tcp|udp|sctp)$", "", resolved.strip())
    if body.startswith("["):
        end = body.find("]")
        return body[1:end] if end != -1 else ""
    parts = body.split(":")
    if len(parts) >= 3:
        return parts[0]
    if len(parts) == 2:
        first = parts[0].strip().strip("[]")
        try:
            ipaddress.ip_address(first)
            return first
        except ValueError:
            return first if first in LOOPBACK_MARKERS else None
    return None


def published_port_is_broad(mapping) -> bool:
    """True when Compose would bind the host port beyond loopback.

    Short form ``8080:80`` publishes on all interfaces. An omitted long-form
    ``host_ip`` does the same. Loopback hosts and ``${VAR:-127.0.0.1}``
    defaults are OK; an interpolation with no default is flagged, since its
    runtime value cannot be verified from the YAML alone.
    """
    if isinstance(mapping, dict):
        if mapping.get("published") is None and mapping.get("target") is None:
            return False
        host_ip = mapping.get("host_ip")
        if host_ip is None or str(host_ip).strip() == "":
            return True
        return not _ip_is_loopback(str(host_ip))

    text = str(mapping).strip()
    if not text:
        return False
    host = _short_form_host(text)
    if host is None:
        return True
    return not _ip_is_loopback(host)


def inspect_service(name: str, service: dict) -> list[dict]:
    findings: list[dict] = []
    volumes = _volume_strings(service)

    if any("/var/run/docker.sock" in vol for vol in volumes):
        findings.append(
            {
                "service": name,
                "id": FINDING_SOCKET,
                "severity": "high",
                "message": "Docker Unix socket is bind-mounted into the container.",
                "remediation": "Remove the socket mount; use a least-privilege API proxy if Docker access is required.",
            }
        )

    if any(vol.startswith("/:") or vol.startswith("/:/") for vol in volumes):
        findings.append(
            {
                "service": name,
                "id": FINDING_HOST_ROOT,
                "severity": "high",
                "message": "Host root filesystem is mounted into the container.",
                "remediation": "Mount only the specific path required, read-only when possible.",
            }
        )

    if service.get("privileged") is True:
        findings.append(
            {
                "service": name,
                "id": FINDING_PRIVILEGED,
                "severity": "high",
                "message": "Service runs with privileged=true.",
                "remediation": "Set privileged=false, drop capabilities, and keep seccomp/AppArmor enabled.",
            }
        )

    env = service.get("environment") or {}
    if isinstance(env, list):
        env_values = env
    elif isinstance(env, dict):
        env_values = [f"{k}={v}" for k, v in env.items()]
    else:
        env_values = []
    for value in env_values:
        if any(marker in str(value) for marker in EXAMPLE_SECRET_MARKERS):
            findings.append(
                {
                    "service": name,
                    "id": FINDING_EXAMPLE_SECRET,
                    "severity": "medium",
                    "message": "Environment contains a documented lab/example secret.",
                    "remediation": "Use a secret manager or tmpfs-backed files; never use production credentials.",
                }
            )
            break

    for mapping in service.get("ports") or []:
        if published_port_is_broad(mapping):
            findings.append(
                {
                    "service": name,
                    "id": FINDING_PUBLISHED_PORT,
                    "severity": "high",
                    "message": f"Published port mapping may be overly broad: {mapping}",
                    "remediation": "Bind to 127.0.0.1 or a private management network; require TLS client auth for Docker APIs.",
                }
            )

    return findings


def inspect_compose(path: Path) -> list[dict]:
    data = load_compose(path)
    services = data.get("services") or {}
    findings: list[dict] = []
    for name, service in services.items():
        if isinstance(service, dict):
            findings.extend(inspect_service(name, service))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "compose_file",
        nargs="?",
        default="docker-compose.yml",
        type=Path,
    )
    parser.add_argument("--json", action="store_true", help="Print findings as JSON")
    parser.add_argument(
        "--expect-findings",
        action="store_true",
        help="Exit 0 when the insecure lab baseline still contains teaching findings",
    )
    args = parser.parse_args(argv)

    findings = inspect_compose(args.compose_file)
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        if not findings:
            print(f"{args.compose_file}: no teaching misconfigurations reported")
        for item in findings:
            print(f"[{item['severity']}] {item['service']}: {item['id']} — {item['message']}")

    if args.expect_findings:
        required = {FINDING_SOCKET, FINDING_PRIVILEGED, FINDING_HOST_ROOT}
        present = {item["id"] for item in findings}
        missing = required - present
        if missing:
            print(f"expected teaching findings missing: {sorted(missing)}", file=sys.stderr)
            return 1
        return 0

    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
