import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MONITORING = ROOT / "monitoring"

if not (MONITORING / ".env").exists():
    shutil.copy(MONITORING / ".env.example", MONITORING / ".env")

commands = [
    ["docker", "compose", "-f", "compose.dev.yml", "config", "--quiet"],
    ["docker", "compose", "-f", "compose.prod.yml", "config", "--quiet"],
    [
        "docker",
        "run",
        "--rm",
        "--entrypoint",
        "promtool",
        "-v",
        f"{MONITORING / 'prometheus'}:/cfg:ro",
        "-w",
        "/cfg",
        "prom/prometheus:v3.17.0",
        "check",
        "config",
        "prometheus.yml",
    ],
    [
        "docker",
        "run",
        "--rm",
        "--entrypoint",
        "loki",
        "-v",
        f"{MONITORING / 'loki'}:/cfg:ro",
        "grafana/loki:3.7.11",
        "-config.file=/cfg/loki.yml",
        "-verify-config",
    ],
    [
        "docker",
        "run",
        "--rm",
        "-e",
        "ENVIRONMENT=dev",
        "--entrypoint",
        "alloy",
        "-v",
        f"{MONITORING / 'alloy'}:/cfg:ro",
        "grafana/alloy:v1.23.0",
        "fmt",
        "--test",
        "/cfg/config.alloy",
    ],
    [
        "docker",
        "run",
        "--rm",
        "-e",
        "ENVIRONMENT=dev",
        "--entrypoint",
        "alloy",
        "-v",
        f"{MONITORING / 'alloy'}:/cfg:ro",
        "grafana/alloy:v1.23.0",
        "validate",
        "/cfg/config.alloy",
    ],
]

for command in commands:
    # commands are hardcoded, not user input
    subprocess.run(command, check=True, cwd=ROOT)  # noqa: S603
