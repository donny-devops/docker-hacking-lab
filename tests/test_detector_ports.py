"""Regression tests for published-port loopback classification.

Covers the substring-matching bugs where 2001:db8::1 was accepted as
loopback (contains "::1") and 127.0.0.2 was rejected (not the literal
127.0.0.1), plus Compose interpolation defaults.
"""
import importlib.util

import pytest

from conftest import SOLUTIONS


def _load_detector():
    spec = importlib.util.spec_from_file_location(
        "detect_misconfigurations", SOLUTIONS / "detect_misconfigurations.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.mark.scripts
@pytest.mark.parametrize(
    "mapping",
    [
        "127.0.0.1:8080:80",  # literal loopback
        "127.0.0.2:8080:80",  # loopback range, not just 127.0.0.1
        "[::1]:8080:80",  # IPv6 loopback
        "localhost:8080:80",
        "${LAB_BIND_ADDRESS:-127.0.0.1}:8080:80",  # documented default
        {"host_ip": "127.0.0.1", "published": 8080, "target": 80},
        {"host_ip": "${LAB_BIND_ADDRESS:-127.0.0.1}", "published": 8080, "target": 80},
    ],
)
def test_loopback_bindings_are_not_broad(mapping):
    detect = _load_detector()
    assert detect.published_port_is_broad(mapping) is False


@pytest.mark.scripts
@pytest.mark.parametrize(
    "mapping",
    [
        "8080:80",  # no host: all interfaces
        "0.0.0.0:8080:80",
        "[::]:8080:80",
        "2001:db8::1:8080:80",  # contains "::1" but is a public IPv6 address
        "[2001:db8::1]:8080:80",
        "192.168.1.10:8080:80",
        "${LAB_BIND_ADDRESS}:8080:80",  # no default: cannot verify, flag it
        {"published": 8080, "target": 80},  # long form, host_ip omitted
        {"host_ip": "0.0.0.0", "published": 8080, "target": 80},
    ],
)
def test_broad_bindings_are_flagged(mapping):
    detect = _load_detector()
    assert detect.published_port_is_broad(mapping) is True
