# Docker Hacking Lab
### Hands-on Docker Hacking Course
**Author: Adonis Jimenez**

> [!WARNING]
> **This lab is intentionally vulnerable and several containers give root on the host that runs it.**
> Run it only in a disposable VM or a dedicated lab machine, never on a shared, work, or production host,
> and never expose it to a network.
>
> What makes it dangerous by design:
> - `escape-target-privileged` runs with `privileged: true` (full host device access).
> - `escape-target-hostmount` mounts the host's `/` read-write at `/host`.
> - `vuln-web` mounts `/var/run/docker.sock` (equivalent to root on the host).
> - `vuln-web`, `internal-db` and `registry` use weak, hard-coded credentials and no auth.
>   (`AKIAIOSFODNN7EXAMPLE` is AWS's public documentation example key, not a real credential.)

### Safety defaults (keep them)

- The only published port, `vuln-web` on `8080`, binds to `127.0.0.1`
  (override with `LAB_BIND_ADDRESS` only if you understand the risk).
- `lab-internal` is an `internal: true` Docker network, so the targets on it
  (database, registry, escape targets, hardened defender) have no route to your LAN or the internet.
  Reach them from the `attacker` container by hostname, e.g. `curl http://registry:5000/v2/_catalog`.
- CI (`.github/workflows/lab-safety.yml`) fails if a port is published beyond `127.0.0.1`
  or if `lab-internal` stops being internal.

## Quick Start

```bash
git clone https://github.com/donny-devops/docker-hacking-lab
cd docker-hacking-lab

# Review what will run, then start the lab
docker compose config
docker compose up -d

# Open a shell on the attacker workstation (Kali)
docker exec -it attacker bash

# The vulnerable web app is only reachable from this machine
curl -I http://127.0.0.1:8080

# Tear everything down (containers, networks, volumes) when done
docker compose down -v
```

## Course Modules
- Module 0: Lab Setup
- Module 1: Docker Internals and Attack Surface
- Module 2: Enumeration and Reconnaissance
- Module 3: Escape via Privileged Flag
- Module 4: Escape via Host Path Mount
- Module 5: Docker Socket Exploitation
- Module 6: TCP Daemon Exploitation
- Module 7: Image and Registry Attacks
- Module 8: Supply Chain Attacks
- Module 9: Network Attacks and Lateral Movement
- Module 10: Runtime Defense
