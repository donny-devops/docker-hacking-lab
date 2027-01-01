# Security Evidence - PR #11 (issue #7)

Scanner and validation evidence for the security-sensitive surfaces in this
PR (`.github/dependabot.yml`, `.github/workflows/ci.yml`, `.gitleaks.toml`,
compose files, `solutions/detect_misconfigurations.py`). Generated
2027-01-01 against branch `donny-devops/pr10-review-fixes-3b5e`.

## Secret scanning - Gitleaks 8.24.3

Exact version bundled by gitleaks-action (the repo's `.gitleaks.toml` uses
the singular `[allowlist]` form that 8.24.3 requires):

```
$ gitleaks detect --source . --config .gitleaks.toml --redact \
    --report-format sarif --report-path gitleaks.sarif
48 commits scanned. scanned ~549541 bytes in 76.7ms
no leaks found   (exit 0)
```

The SARIF report (`gitleaks.sarif`, empty results) is the code-scanning
artifact for this run; the prepared `security` workflow re-runs this scan in
CI and uploads SARIF to GitHub code scanning on every push/PR.

## Focused security regression - detector and test suite

- `pytest tests/` - **66 passed** (50 baseline + 16 new regression cases in
  `tests/test_detector_ports.py` covering loopback parsing: `127.0.0.2`
  accepted as loopback, `2001:db8::1` rejected despite containing `::1`,
  `${VAR:-127.0.0.1}` defaults resolved, no-default interpolation flagged).
- `bash lab/validate.sh` - **PASS** (script syntax, course catalog, compose).
- `solutions/detect_misconfigurations.py docker-compose.yml
  --expect-findings` - exit 0; flags `privileged=true` (high) and host-root
  mount (high) in the insecure baseline, by design.
- `solutions/detect_misconfigurations.py docker-compose.hardened.yml` -
  exit 0, no unexpected findings.
- Both compose files parse (`docker compose config` equivalent validated in
  the test suite); published ports bind via `${LAB_BIND_ADDRESS:-127.0.0.1}`.
- Relative markdown link check across the repo - **0 broken links**.

## Review findings addressed in this evidence round

| Finding | Fix |
| --- | --- |
| Validation image lacks bash (tests shell out to `bash -n`) | `lab/Dockerfile`: `apk add --no-cache bash` |
| Detector substring loopback check misclassifies `2001:db8::1` / `127.0.0.2` | `solutions/detect_misconfigurations.py`: `ipaddress` parsing + interpolation resolution; regression tests added |
| Detector treats `${LAB_BIND_ADDRESS:-127.0.0.1}` as loopback regardless of intent | Interpolation resolved to its documented default; no-default expressions flagged as unverifiable; runtime-override limit documented in code |
| `supply_chain.sh` treats local `.Digest` as pin evidence | Pin classification now reads the Compose reference itself (`@sha256:`); local digest listing is informational only |
| Module 04 builds `app:latest` but pushes `registry.example/app:latest` | Both examples build the registry-qualified tag they push |
| `.env.example` duplicated variable block | Single block retained |

## Known limits

- The detector reads raw YAML; a runtime override such as
  `LAB_BIND_ADDRESS=0.0.0.0` is not visible to it. For override runs, scan
  `docker compose config` output instead.
- Intentional lab insecurities (privileged target, socket mount, example
  secrets) are teaching material, documented as such, and allowlisted in
  `.gitleaks.toml` by path; the hardened compose file is the compliant
  counterpart for every module.
