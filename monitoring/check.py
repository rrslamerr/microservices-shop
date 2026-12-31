import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MONITORING = ROOT / "monitoring"

# Compose config validates every included service and env_file: .env is required,
# so prepare missing .env files from .env.example before checking compose.
for example in ROOT.glob("*/.env.example"):
    env = example.with_name(".env")
    if not env.exists():
        shutil.copy(example, env)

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
