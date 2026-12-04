import argparse
import os
from pathlib import Path
import plistlib
import tempfile


def launch_agents(project, home):
    project = Path(project).resolve()
    state = Path(home).resolve() / ".local/share/aether-brain"
    python = str(project / ".venv/bin/python")
    commands = {
        "web": [
            str(project / ".venv/bin/gunicorn"),
            "--bind", "127.0.0.1:5050",
            "--workers", "1", "--threads", "4", "--timeout", "120",
            "--access-logfile", "-", "--error-logfile", "-", "app:app",
        ],
        "worker": [python, "-m", "company_brain.worker"],
        "backup": [python, "-m", "company_brain.backup", "--directory", str(state / "backups")],
    }
    agents = {}
    for name, arguments in commands.items():
        label = "com.aetherapplied.brain." + name
        agent = {
            "Label": label,
            "ProgramArguments": arguments,
            "WorkingDirectory": str(project),
            "EnvironmentVariables": {
                "BRAIN_DATABASE": str(state / "data/company-brain.sqlite3"),
                "PYTHONUNBUFFERED": "1",
            },
            "StandardOutPath": str(state / "logs" / (name + ".log")),
            "StandardErrorPath": str(state / "logs" / (name + ".error.log")),
            "Umask": 0o077,
            "RunAtLoad": name != "backup",
        }
        if name == "backup":
            agent["StartCalendarInterval"] = {"Hour": 3, "Minute": 0}
        else:
            agent["KeepAlive"] = {"SuccessfulExit": False}
            agent["ThrottleInterval"] = 10
        agents[label] = agent
    return agents


def write_agents(project, home):
    agents = launch_agents(project, home)
    directory = Path(home).resolve() / "Library/LaunchAgents"
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    paths = []
    for label, agent in agents.items():
        destination = directory / (label + ".plist")
        if destination.is_symlink():
            raise ValueError("Refusing to replace a symlink: " + str(destination))
        if destination.exists():
            with destination.open("rb") as existing:
                current = plistlib.load(existing)
            if current.get("Label") != label or current.get("WorkingDirectory") != agent["WorkingDirectory"]:
                raise ValueError("Existing launch agent belongs to another installation: " + str(destination))
        paths.append((destination, agent))
    for destination, agent in paths:
        descriptor, temporary = tempfile.mkstemp(dir=directory, prefix=".aether-brain-")
        try:
            with os.fdopen(descriptor, "wb") as output:
                plistlib.dump(agent, output)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, destination)
        finally:
            Path(temporary).unlink(missing_ok=True)
    return [destination for destination, agent in paths]


def main():
    parser = argparse.ArgumentParser(description="Render private macOS launch agents without loading them.")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--home", type=Path, default=Path.home())
    arguments = parser.parse_args()
    for path in write_agents(arguments.project, arguments.home):
        print(path)


if __name__ == "__main__":
    main()
