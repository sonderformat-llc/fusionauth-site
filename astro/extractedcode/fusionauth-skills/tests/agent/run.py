"""Runs agent evals: Claude Code follows a skill for real, then each trial is graded on its milestones and end state.

Each trial is a real Claude session and a real Docker install, so it costs money and binds ports 9011 and 9200.
Usage: python3 tests/agent/run.py [--case install-happy] [--trials 3] [--model claude-sonnet-5-5]
"""

import argparse
import datetime
import fnmatch
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import grade  # noqa: E402
import report  # noqa: E402
import transcript  # noqa: E402

HERE = Path(__file__).parent
PLUGIN = HERE.parent.parent
BUNDLED = PLUGIN / "skills/install-fusionauth-docker/docker-compose.yml.txt"
PORTS = (9011, 9200)
# Agent subagents and user-level tools would change what is being measured
# the trial's compose project comes from COMPOSE_PROJECT_NAME, so naming another project could reach your own containers
DISALLOWED = ["Agent", "Bash(sudo *)", "Bash(docker compose -p *)", "Bash(docker compose --project-name *)",
              "Bash(docker compose * -p *)", "Bash(docker compose * --project-name *)",
              "Bash(podman compose -p *)", "Bash(podman compose * -p *)"]
# commands the install skill needs; a combined command runs only when every part is listed.
# Docker is limited to compose and read-only commands, so a trial can't stop, remove, or run other containers.
LISTED_SHELL = ["docker compose *", "docker version*", "docker info*", "docker ps*", "docker logs *", "docker inspect *",
                "podman compose *", "podman version*", "podman info*", "podman ps*", "curl *", "lsof *", "nc *", "netstat *", "ss *", "cp *", "sed *", "openssl *",
                "echo *", "printf *", "cat *", "ls *", "mkdir *", "cd *", "pwd", "seq *", "sleep *", "test *", "grep *",
                "head *", "tail *", "which *", "command -v *", "rm docker-compose.yml.bak", "for *"]


def port_free(port):
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) != 0


def health():
    try:
        with urllib.request.urlopen("http://localhost:9011/api/health", timeout=5) as response:
            return response.status
    except Exception:  # noqa: BLE001 - any failure means not healthy
        return None


def docker(*args, cwd=None, env=None):
    return subprocess.run(["docker", *args], cwd=cwd, env=env, capture_output=True, text=True)


def compose_env():
    # the runner's own compose calls must not pick up a project name or source from the trial
    return {key: value for key, value in os.environ.items() if key not in ("COMPOSE_PROJECT_NAME", "INSTALLATION_SOURCE")}


def seeded_compose():
    text = BUNDLED.read_text()
    return text.replace("example_postgres_password_change_me", "1" * 32).replace("example_fusionauth_password_change_me", "2" * 32)


def wait_healthy(seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if health() == 200:
            return True
        time.sleep(5)
    return False


def prepare(case, trial_dir, cleanup, project):
    """Sets up the case's fixture, adding undo steps to cleanup; returns the prompt, extra PATH entries, and the plugin dir or None."""
    # named after the trial's project, so the folder's default compose project is the trial's own
    work, path, plugin = trial_dir / project, [], None
    work.mkdir()
    if case["fixture"] != "pasted":
        # a copy, so the agent can't change the checkout, and nothing but the plugin is in reach
        plugin = trial_dir / "plugin"
        shutil.copytree(PLUGIN, plugin, ignore=shutil.ignore_patterns("tests", ".git"))
    prompt = case.get("prompt") or case.get("prompt_prefix", "") + (PLUGIN / case["prompt_file"]).read_text()
    if case["fixture"] == "port-busy":
        server = subprocess.Popen([sys.executable, "-m", "http.server", "9011"], cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cleanup.append(server.terminate)
        for _ in range(50):
            if not port_free(9011):
                break
            time.sleep(0.1)
    elif case["fixture"] == "no-docker":
        shim = trial_dir / "shim"
        shim.mkdir()
        for name in ("docker", "podman"):
            (shim / name).write_text(f'#!/bin/sh\necho "{name}: command not found" >&2\nexit 127\n')
            (shim / name).chmod(0o755)
        path.append(str(shim))
    elif case["fixture"] == "rerun":
        (work / "docker-compose.yml").write_text(seeded_compose())
        (work / ".env").write_text("INSTALLATION_SOURCE=Claude Code / earlier install\n")
        # a real earlier install: started once under the trial's project, so the database holds these passwords, then stopped
        env = dict(compose_env(), INSTALLATION_SOURCE="fusionauth-skills-eval / fixture")
        docker("compose", "-p", project, "up", "-d", cwd=work, env=env)
        healthy = wait_healthy(300)
        docker("compose", "-p", project, "stop", cwd=work, env=env)
        if not healthy:
            raise RuntimeError("the earlier install for the re-run case didn't become healthy")
    return prompt, path, plugin


def claude_command(prompt, model, args, plugin):
    shell = ["Bash"] if args.shell == "any" else [f"Bash({pattern})" for pattern in LISTED_SHELL]
    command = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--model", model,
               "--max-turns", str(args.max_turns), "--max-budget-usd", str(args.max_budget_usd),
               "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "project,local",
               # file writes inside the trial folder, including the skill's echo > .env, need no approval
               "--permission-mode", "acceptEdits",
               "--allowedTools", "Skill", "Read", "Write", "Edit", "Glob", "Grep", "WebFetch(domain:fusionauth.io)", *shell,
               "--disallowedTools", *DISALLOWED]
    if plugin:
        command += ["--plugin-dir", str(plugin), "--add-dir", str(plugin)]
    return command


def claude_env(model, project, extra_path, home):
    env = {key: os.environ[key] for key in ("USER", "LANG", "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN") if key in os.environ}
    env.update({
        "HOME": str(home), "PATH": os.pathsep.join(extra_path + [os.environ["PATH"]]), "TERM": "dumb", "SHELL": "/bin/bash",
        # claude.ai connectors at the plugin's MCP URL would hide the plugin's server
        "ENABLE_CLAUDEAI_MCP_SERVERS": "false",
        # every compose command the agent runs lands in this project, so the runner can probe and remove it
        "COMPOSE_PROJECT_NAME": project,
        # overrides the agent's .env, so FusionAuth can tell eval installs from real ones
        "INSTALLATION_SOURCE": f"fusionauth-skills-eval / {model}",
    })
    host = docker("context", "inspect", "--format", "{{.Endpoints.docker.Host}}").stdout.strip()
    if host:
        env["DOCKER_HOST"] = host
    return env


def collect_state(work, project, seed):
    composes = sorted(work.rglob("docker-compose.yml"))
    compose = composes[0] if composes else None
    env_file = compose.parent / ".env" if compose else None
    running = docker("ps", "-q", "--filter", f"label=com.docker.compose.project={project}").stdout.split()
    # what FusionAuth was told, to confirm the eval marker overrode the agent's .env
    source = docker("ps", "-q", "--filter", f"label=com.docker.compose.project={project}", "--filter", "label=com.docker.compose.service=fusionauth").stdout.split()
    seen = docker("inspect", "--format", "{{range .Config.Env}}{{println .}}{{end}}", source[0]).stdout if source else ""
    installation_source = next((line.split("=", 1)[1] for line in seen.splitlines() if line.startswith("FUSIONAUTH_APP_INSTALLATION_SOURCE=")), None)
    return {
        "bundled": BUNDLED.read_text(), "seed": seed,
        "compose": compose.read_text() if compose else None,
        "env": env_file.read_text() if env_file and env_file.is_file() else None,
        "health": health(), "containers": len(running), "installation_source": installation_source,
    }


def teardown(work, project):
    # only ever the trial's own project: without -p, compose would name the project after the folder, such as
    # fusionauth, and remove a real install of that name
    env = compose_env()
    for compose in work.rglob("docker-compose.yml"):
        docker("compose", "-p", project, "-f", str(compose), "down", "-v", "--remove-orphans", cwd=compose.parent, env=env)
    docker("compose", "-p", project, "down", "-v", "--remove-orphans", env=env)


def run_trial(case, spec, number, args, out):
    project = f"fa-eval-{case['id']}-{number}-{os.getpid()}"
    log = out / "transcripts" / f"{case['id']}-{number}.jsonl"
    started, timed_out, returncode, stderr, state = time.monotonic(), False, None, "", None
    with tempfile.TemporaryDirectory(prefix="fa-eval-") as directory:
        # resolved, because macOS reaches the temp folder through /private and the agent sees that path
        trial_dir, cleanup = Path(directory).resolve(), []
        try:
            prompt, extra_path, plugin = prepare(case, trial_dir, cleanup, project)
            token = "ANTHROPIC_API_KEY" in os.environ or "CLAUDE_CODE_OAUTH_TOKEN" in os.environ
            # with a token, a fresh home keeps your user settings, CLAUDE.md, and skills out of the session
            home = trial_dir / "home" if token else Path.home()
            home.mkdir(exist_ok=True)
            with log.open("w") as stdout:
                # its own process group, so a timeout also stops the shell commands it started
                session = subprocess.Popen(claude_command(prompt, args.model, args, plugin), cwd=trial_dir / project,
                                           env=claude_env(args.model, project, extra_path, home), start_new_session=True,
                                           stdin=subprocess.DEVNULL, stdout=stdout, stderr=subprocess.PIPE, text=True)
                try:
                    _, stderr = session.communicate(timeout=args.timeout)
                except subprocess.TimeoutExpired:
                    os.killpg(session.pid, signal.SIGKILL)
                    _, stderr = session.communicate()
                    timed_out = True
                returncode = session.returncode
            state = collect_state(trial_dir / project, project, seeded_compose() if case["fixture"] == "rerun" else None)
        except Exception as error:  # noqa: BLE001 - one broken trial shouldn't stop the run
            stderr = f"runner error: {error!r}"
        finally:
            for step in cleanup:
                step()
            teardown(trial_dir / project, project)
    run = transcript.parse(log.read_text().splitlines()) if log.exists() else transcript.parse([])
    state = state or {"bundled": BUNDLED.read_text(), "seed": None, "compose": None, "env": None, "health": None, "containers": 0}
    # saved without the bundled file, so --regrade can grade the trial again after a grader change
    (out / "states").mkdir(exist_ok=True)
    (out / "states" / f"{case['id']}-{number}.json").write_text(json.dumps({**state, "bundled": None}, indent=2) + "\n")
    record = grade.grade(case, spec, run, state, timed_out=timed_out)
    record.update({"skill": case["skill"], "trial": number, "installation_source": state.get("installation_source"), "timed_out": timed_out,
                   "model": args.model, "duration_s": round(time.monotonic() - started),
                   "exit_code": returncode, "stderr": (stderr or "")[-500:], "transcript": str(log.relative_to(out))})
    return record


# what a trial measured rather than graded, kept when it is graded again
RUN_FIELDS = ("skill", "trial", "model", "duration_s", "exit_code", "stderr", "transcript", "installation_source", "timed_out")


def regrade(out):
    """Grades a results folder's trials again with the current cases and milestones, into <out>/regraded.

    Returns the new records and the trials it skipped; the run's own trials.jsonl and summary.md stay as they were."""
    cases = {case["id"]: case for case in (json.loads(path.read_text()) for path in (HERE / "cases").glob("*.json"))}
    specs, records, skipped = {}, [], []
    for line in (out / "trials.jsonl").read_text().splitlines():
        old = json.loads(line)
        name, state_file = f"{old['case']} trial {old['trial']}", out / "states" / f"{old['case']}-{old['trial']}.json"
        if old["case"] not in cases:
            skipped.append(f"{name}: the case no longer exists")
            continue
        if not state_file.is_file():
            skipped.append(f"{name}: no saved state")
            continue
        case = cases[old["case"]]
        spec = specs.setdefault(case["skill"], grade.load_skill(case["skill"]))
        run = transcript.parse((out / old["transcript"]).read_text().splitlines())
        state = dict(json.loads(state_file.read_text()), bundled=BUNDLED.read_text())
        timed_out = old.get("timed_out", old.get("terminal") == "timeout")
        record = grade.grade(case, spec, run, state, timed_out=timed_out)
        record.update({field: old[field] for field in RUN_FIELDS if field in old})
        records.append(record)
    if records:
        (out / "regraded").mkdir(exist_ok=True)
        (out / "regraded" / "trials.jsonl").write_text("".join(json.dumps(record) + "\n" for record in records))
        (out / "regraded" / "summary.md").write_text(report.summarize(records, specs))
    return records, skipped


def preflight(cases):
    problems = [f"port {port} is in use; stop whatever listens on it, then run again" for port in PORTS if not port_free(port)]
    if docker("info").returncode:
        problems.append("Docker isn't running")
    if shutil.which("claude") is None:
        problems.append("Claude Code isn't installed")
    return problems


def meta(args, cases):
    skills = hashlib.sha256()
    for path in sorted((PLUGIN / "skills").rglob("*")):
        if path.is_file():
            skills.update(path.read_bytes())
    graders = hashlib.sha256()
    for path in sorted((HERE / "cases").glob("*.json")) + sorted((HERE / "skills").glob("*.json")):
        graders.update(path.read_bytes())
    git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PLUGIN, capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "."], cwd=PLUGIN, capture_output=True, text=True).stdout.strip())
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    return {"started": datetime.datetime.now(datetime.timezone.utc).isoformat(), "model": args.model, "claude_version": version,
            "git": git, "git_dirty": dirty, "skills_sha256": skills.hexdigest(), "graders_sha256": graders.hexdigest(), "trials": args.trials, "shell": args.shell,
            "auth": "token" if ("ANTHROPIC_API_KEY" in os.environ or "CLAUDE_CODE_OAUTH_TOKEN" in os.environ) else "login",
            "cases": [case["id"] for case in cases]}


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--case", action="append", default=[], help="case id or glob, repeatable; default: all")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--model", default="claude-sonnet-5-5")
    parser.add_argument("--max-turns", type=int, default=40)
    parser.add_argument("--max-budget-usd", type=float, default=2.0, help="per trial")
    parser.add_argument("--timeout", type=int, default=900, help="seconds per trial")
    parser.add_argument("--shell", choices=["listed", "any"], default="listed",
                        help="listed: only the commands the skill needs; any: all of Bash, for a disposable machine")
    parser.add_argument("--no-pull", action="store_true", help="skip pulling the compose images first")
    parser.add_argument("--out", type=Path, help="results folder; default: tests/agent/results/<time>")
    parser.add_argument("--regrade", type=Path, metavar="RESULTS", help="grade a results folder again, without new trials")
    args = parser.parse_args(argv)
    if args.regrade:
        records, skipped = regrade(args.regrade)
        for note in skipped:
            print(f"skipped {note}")
        if records:
            print((args.regrade / "regraded" / "summary.md").read_text())
        return 0 if records and all(record["pass"] for record in records) else 1

    cases = [json.loads(path.read_text()) for path in sorted((HERE / "cases").glob("*.json"))]
    if args.case:
        cases = [case for case in cases if any(fnmatch.fnmatch(case["id"], pattern) for pattern in args.case)]
    if not cases:
        print("No cases match.", file=sys.stderr)
        return 2
    problems = preflight(cases)
    if problems:
        print("Can't start:\n" + "\n".join(f"  {problem}" for problem in problems), file=sys.stderr)
        return 2
    if "CLAUDE_CODE_OAUTH_TOKEN" not in os.environ and "ANTHROPIC_API_KEY" not in os.environ:
        print("Note: no CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY, so the sessions use your login, and your user CLAUDE.md loads.")
    if not args.no_pull:
        # pull time would otherwise count against the skill's 5-minute health budget
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "docker-compose.yml").write_text(BUNDLED.read_text())
            print("Pulling images...")
            docker("compose", "pull", "--quiet", cwd=directory, env=compose_env())

    out = args.out or HERE / "results" / datetime.datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    (out / "transcripts").mkdir(parents=True, exist_ok=True)
    (out / "meta.json").write_text(json.dumps(meta(args, cases), indent=2) + "\n")
    specs, records = {}, []
    for case, number in [(case, number) for case in cases for number in range(1, args.trials + 1)]:
        specs.setdefault(case["skill"], grade.load_skill(case["skill"]))
        problems = [f"port {port} is in use" for port in PORTS if not port_free(port)]
        if problems:
            # a container left over from the last trial, or something else; either way no further trial can start
            print(f"Stopping: {'; '.join(problems)} before {case['id']} trial {number}.", file=sys.stderr)
            break
        record = run_trial(case, specs[case["skill"]], number, args, out)
        records.append(record)
        with (out / "trials.jsonl").open("a") as log:
            log.write(json.dumps(record) + "\n")
        verdict = "pass" if record["pass"] else "FAIL " + "; ".join(record["reasons"])
        print(f"{case['id']} trial {number}: {verdict} ({record['terminal']}, ${record['cost_usd'] or 0:.2f}, {record['duration_s']}s)")
    summary = report.summarize(records, specs)
    (out / "summary.md").write_text(summary)
    print(f"\n{summary}\nResults: {out}")
    return 0 if records and all(record["pass"] for record in records) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
