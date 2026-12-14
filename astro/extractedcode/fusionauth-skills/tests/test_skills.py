"""Cheap checks for every skills/<name>/SKILL.md (frontmatter, line length, step numbers, no pinned FusionAuth version, ports), the plugin manifests, and the bundled compose file (pinned images, docker compose config, the password step). Pass --links to also check that every URL in a SKILL.md resolves."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import urllib.error
import urllib.request
from pathlib import Path

# limits from the Agent Skills spec
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME, MAX_DESCRIPTION = 64, 1024
# the docs page shows each skill in a code block that doesn't wrap
MAX_LINE = 80
# a three-part version would go stale; the compose file carries the pin
VERSION = re.compile(r"\b\d+\.\d+\.\d+\b")
FENCE = re.compile(r"^ *(```|~~~)")
STEP = re.compile(r"^(\d+)\. ")
# the install skill copies this file instead of downloading one, so the plugin runs the reviewed version
BUNDLED = Path("skills/install-fusionauth-docker/docker-compose.yml.txt")
INSTALL_SKILL = BUNDLED.parent / "SKILL.md"
# the bundled compose file's passwords, which the install skill replaces with random values
PLACEHOLDERS = ("example_postgres_password_change_me", "example_fusionauth_password_change_me")


def frontmatter(text):
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        return None
    fields, key = {}, None
    for line in match[1].splitlines():
        # indented lines continue the previous value, as in YAML
        if line.startswith(" ") and key:
            fields[key] = f"{fields[key]} {line.strip()}".strip()
            continue
        key, sep, value = line.partition(":")
        key = key.strip() if sep else None
        if key:
            fields[key] = value.strip()
    return fields


def check(skill):
    errors = []
    directory = skill.parent.name
    text = skill.read_text()

    fields = frontmatter(text)
    if fields is None:
        return ["missing frontmatter between --- lines at the top of the file"]
    name, description = fields.get("name", ""), fields.get("description", "")
    if name != directory:
        errors.append(f'frontmatter name "{name}" must match its directory "{directory}"')
    if not NAME.match(name) or len(name) > MAX_NAME:
        errors.append(f'frontmatter name "{name}" must be lowercase words joined by hyphens, at most {MAX_NAME} characters')
    if not description:
        errors.append("frontmatter description is missing")
    elif len(description) > MAX_DESCRIPTION:
        errors.append(f"frontmatter description is {len(description)} characters, more than {MAX_DESCRIPTION}")

    in_code, step = False, 0
    for number, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            in_code = not in_code
        elif not in_code and len(line) > MAX_LINE:
            errors.append(f"line {number} is {len(line)} characters; wrap it at {MAX_LINE} so it reads on the docs page")
        # agents read the raw file, so steps count up instead of the docs' all-"1." style
        if not in_code and (item := STEP.match(line)):
            step += 1
            if int(item[1]) != step:
                errors.append(f"line {number} is step {item[1]}; number it {step}")
        elif not in_code and line[:1] not in ("", " "):
            # unindented text ends the list, so the next list starts at 1
            step = 0
        for version in VERSION.findall(line):
            errors.append(f"line {number} names version {version}; link to docs that track the pinned release instead")
    return errors


def server_urls(servers):
    return {name: server.get("url") for name, server in servers.items()}


def check_manifests():
    errors = []
    try:
        claude = json.loads(Path(".claude-plugin/plugin.json").read_text())
        openai = json.loads(Path("plugin.json").read_text())
        claude_mcp = json.loads(Path(".mcp.json").read_text())["mcpServers"]
        openai_mcp = json.loads(Path("mcp.json").read_text())["mcpServers"]
    except (OSError, ValueError, KeyError) as error:
        return [f"can't read a manifest: {error}"]
    for key in ("name", "description", "license", "repository"):
        if claude.get(key) != openai.get(key):
            errors.append(f'"{key}" differs between .claude-plugin/plugin.json and plugin.json')
    # both directories need a version; scripts/update_fusionauth_version.sh sets it to the pinned FusionAuth release
    if not claude.get("version") or claude.get("version") != openai.get("version"):
        errors.append('"version" must be set and match in .claude-plugin/plugin.json and plugin.json; run scripts/update_fusionauth_version.sh')
    openai_privacy = openai.get("extensions", {}).get("com.openai", {}).get("interface", {}).get("privacyPolicyURL")
    if not claude.get("privacyPolicyUrl") or claude.get("privacyPolicyUrl") != openai_privacy:
        errors.append('"privacyPolicyUrl" in .claude-plugin/plugin.json must be set and match "privacyPolicyURL" in plugin.json')
    if server_urls(claude_mcp) != server_urls(openai_mcp):
        errors.append("MCP servers differ between .mcp.json and mcp.json")
    extension = openai.get("extensions", {}).get("com.openai", {})
    cases = [case.read_text() for case in sorted(Path("tests/evals").glob("*/case.yaml"))]
    return errors + check_compose() + check_openai_limits(extension) + check_review_cases(extension.get("review", {}).get("test_cases", {}), cases)


def check_compose():
    if not BUNDLED.is_file():
        return [f"{BUNDLED} is missing; the install skill copies it"]
    # the Claude directory blocks a plugin that reads credentials from the user's environment, so only INSTALLATION_SOURCE may stay a variable
    variables = set(re.findall(r"\$\{([A-Za-z_][A-Za-z0-9_]*)", BUNDLED.read_text())) - {"INSTALLATION_SOURCE"}
    if variables:
        return [f"{BUNDLED} reads {', '.join(sorted(variables))} from the environment; run scripts/update_fusionauth_version.sh to regenerate it"]
    # the install skill replaces these placeholders with random passwords
    missing = [p for p in PLACEHOLDERS if p not in BUNDLED.read_text()]
    if missing:
        return [f"{BUNDLED} lacks {', '.join(missing)}; the install skill replaces them, so run scripts/update_fusionauth_version.sh to regenerate it"]
    return []


IMAGE = re.compile(r"^\s*image:\s*['\"]?([^'\"\s]+)", re.M)
FUSIONAUTH_IMAGE = "fusionauth/fusionauth-app"


def check_images(compose, version):
    # an unpinned image changes under the user; the README promises the plugin version is the FusionAuth release it pins
    errors, found = [], False
    for image in IMAGE.findall(compose):
        # name[:tag][@digest]; a colon before the last slash belongs to a registry port
        reference, _, digest = image.partition("@")
        name, _, tag = reference.rpartition(":") if ":" in reference.rsplit("/", 1)[-1] else (reference, "", "")
        if not digest and tag in ("", "latest"):
            errors.append(f"compose image {image} needs a pinned tag other than latest")
        if name == FUSIONAUTH_IMAGE:
            found = True
            if tag != version:
                errors.append(f"compose pins {image}, but the plugin version is {version}; run scripts/update_fusionauth_version.sh")
    if not found:
        errors.append(f"compose has no {FUSIONAUTH_IMAGE} image")
    return errors


LOCAL_PORT = re.compile(r"\blocalhost:(\d+)")
# a short ports entry is [host address:]host port:container port; a long one names its published port
SHORT_PORT = re.compile(r"-\s*['\"]?(?:(?:\[[^\]]*\]|[\d.]+):)?(\d+):\d+")
LONG_PORT = re.compile(r"(?:-\s*)?published:\s*['\"]?(\d+)")


def published_ports(compose):
    # only entries under a ports: key publish a port
    ports, indent = set(), None
    for line in compose.splitlines():
        entry = line.lstrip()
        depth = len(line) - len(entry)
        if indent is not None and entry and (depth < indent or (depth == indent and not entry.startswith("-"))):
            indent = None
        if re.match(r"ports:\s*$", entry):
            indent = depth
        elif indent is not None and (port := SHORT_PORT.match(entry) or LONG_PORT.match(entry)):
            ports.add(port[1])
    return ports


def check_ports(skill, compose):
    # the skills point the agent and the user at these URLs, so the bundled install must answer on them
    published = published_ports(compose)
    return [f"the skill uses localhost:{port}, but the compose file doesn't publish port {port}"
            for port in sorted(set(LOCAL_PORT.findall(skill)) - published)]


def check_compose_config(compose):
    # the file ships as .txt, so nothing else parses it as compose; returns None when Docker Compose isn't installed
    if not shutil.which("docker") or subprocess.run(["docker", "compose", "version"], capture_output=True).returncode:
        return None
    with tempfile.TemporaryDirectory() as directory:
        copy = Path(directory, "docker-compose.yml")
        copy.write_text(compose)
        run = subprocess.run(["docker", "compose", "-f", str(copy), "config", "-q"], cwd=directory, capture_output=True, text=True)
    if run.returncode:
        return [f"docker compose config rejects the compose file: {run.stderr.strip()}"]
    return []


SHELL_BLOCK = re.compile(r"^( *)```(?:shell|shell-session|bash|sh)\n(.*?)^\1```", re.M | re.S)
PASSWORD = re.compile(r"^\s*(POSTGRES_PASSWORD|DATABASE_ROOT_PASSWORD|DATABASE_PASSWORD):\s*(\S+)", re.M)


def check_password_step(skill, compose):
    # agents copy this command as written, so run it on GNU or BSD sed, whichever this machine has
    blocks = [textwrap.dedent(block) for _, block in SHELL_BLOCK.findall(skill) if PLACEHOLDERS[0] in block]
    if not blocks:
        return [f"the skill has no shell block that replaces {PLACEHOLDERS[0]}"]
    with tempfile.TemporaryDirectory() as directory:
        copy = Path(directory, "docker-compose.yml")
        copy.write_text(compose)
        run = subprocess.run(["bash", "-euo", "pipefail", "-c", blocks[0]], cwd=directory, capture_output=True, text=True)
        if run.returncode:
            return [f"the password step failed with exit code {run.returncode}: {run.stderr.strip()}"]
        result = copy.read_text()
    errors = [f"the password step leaves {p} in the compose file" for p in PLACEHOLDERS if p in result]
    passwords = dict(PASSWORD.findall(result))
    missing = [key for key in ("POSTGRES_PASSWORD", "DATABASE_ROOT_PASSWORD", "DATABASE_PASSWORD") if key not in passwords]
    if missing:
        return errors + [f"the compose file sets no {', '.join(missing)}, so the password step can't be checked"]
    if passwords.get("POSTGRES_PASSWORD") != passwords.get("DATABASE_ROOT_PASSWORD"):
        errors.append("the password step gives POSTGRES_PASSWORD and DATABASE_ROOT_PASSWORD different values, so FusionAuth can't log in to PostgreSQL")
    if not errors and passwords.get("POSTGRES_PASSWORD") == passwords.get("DATABASE_PASSWORD"):
        errors.append("the password step sets the same password for PostgreSQL and FusionAuth")
    return errors


HTTPS_URL = re.compile(r"https://[^\s)`'\"<>]+")


def url_status(url):
    request = urllib.request.Request(url, headers={"User-Agent": "fusionauth-skills-tests"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, TimeoutError) as error:
        return f"no response ({error})"


def check_links(skill, status=url_status):
    # agents fetch these pages as a step, so a moved page breaks the skill; sentence punctuation isn't part of the URL
    urls = dict.fromkeys(url.rstrip(".,;:") for url in HTTPS_URL.findall(skill))
    # agents fetch a docs page's .md variant, so a page linked for the user needs one too
    urls.update(dict.fromkeys(f"{url}.md" for url in list(urls) if url.startswith("https://fusionauth.io/docs/") and not url.endswith((".md", ".txt"))))
    return [f"{url} returns {code}" for url in urls if (code := status(url)) != 200]


# a one-line execution.prompt in a case.yaml; quoted values are decoded as YAML reads them
CASE_PROMPT = re.compile(r"^  prompt:[ \t]*([^\n]+?)[ \t]*$", re.M)


def case_prompt(value):
    if value.startswith('"'):
        try:
            return json.loads(value)
        except ValueError:
            # such as a trailing comment; the prompt then shows up as missing
            return value
    if value.startswith("'") and value.endswith("'"):
        return value[1:-1].replace("''", "'")
    return value


def check_review_cases(review_cases, case_texts):
    # OpenAI reviewers run these prompts, so the trigger evals in tests/evals must cover each one
    prompts = {case_prompt(value) for text in case_texts for value in CASE_PROMPT.findall(text)}
    return [f'plugin.json review case "{case["prompt"]}" has no trigger case in tests/evals'
            for kind in ("positive", "negative") for case in review_cases.get(kind, []) if case.get("prompt") not in prompts]


def check_openai_limits(extension):
    # limits the OpenAI portal enforces, which otherwise only show up after an upload
    errors = []
    interface, review = extension.get("interface", {}), extension.get("review", {})
    for key in ("displayName", "shortDescription"):
        if len(interface.get(key, "")) > 30:
            errors.append(f'interface "{key}" in plugin.json is longer than 30 characters')
    prompts = interface.get("defaultPrompt", [])
    if len(prompts) > 3 or any(len(prompt) > 128 for prompt in prompts):
        errors.append('interface "defaultPrompt" in plugin.json needs at most 3 prompts of at most 128 characters')
    for key in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
        if not interface.get(key, "").startswith("https://"):
            errors.append(f'interface "{key}" in plugin.json must be an HTTPS URL')
    for key in ("logo", "composerIcon"):
        path = interface.get(key, "")
        if not path.startswith("./") or not Path(path).is_file():
            errors.append(f'interface "{key}" in plugin.json must be a ./ path to an image in the plugin')
    cases = review.get("test_cases", {})
    if len(cases.get("positive", [])) != 5 or len(cases.get("negative", [])) != 3:
        errors.append('review "test_cases" in plugin.json needs exactly 5 positive and 3 negative cases')
    if not review.get("demo_recording_url"):
        errors.append('review "demo_recording_url" in plugin.json is required for MCP review')
    if not extension.get("publication", {}).get("release_notes"):
        errors.append('publication "release_notes" in plugin.json is required for MCP review')
    return errors


def check_bundled_compose():
    # returns errors, and notes for checks this machine can't run
    try:
        version = json.loads(Path(".claude-plugin/plugin.json").read_text()).get("version", "")
        compose, skill = BUNDLED.read_text(), INSTALL_SKILL.read_text()
    except (OSError, ValueError) as error:
        return [f"can't read the compose file, install skill or manifest: {error}"], []
    errors = check_images(compose, version) + check_password_step(skill, compose)
    config = check_compose_config(compose)
    if config is None:
        return errors, ["docker compose config (Docker Compose isn't installed)"]
    return errors + config, []


def report(label, errors, skipped=()):
    for note in skipped:
        print(f"skip {note}")
    if errors:
        print(f"FAIL {label}")
        for error in errors:
            print(f"  {error}")
    else:
        print(f"ok   {label}")
    return bool(errors)


def main(args):
    skills = sorted(Path("skills").glob("*/SKILL.md"))
    if not skills:
        print("No skills/<name>/SKILL.md files found.", file=sys.stderr)
        return 1
    # links need the network and the live docs site, so they run only when asked
    links = "--links" in args
    compose = BUNDLED.read_text() if BUNDLED.is_file() else ""
    failed = False
    for skill in skills:
        text = skill.read_text()
        # a missing compose file is reported under plugin manifests, so don't blame each skill's ports for it
        errors = check(skill) + (check_ports(text, compose) if compose else []) + (check_links(text) if links else [])
        failed |= report(str(skill), errors)
    failed |= report("plugin manifests", check_manifests())
    failed |= report("bundled compose file", *check_bundled_compose())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
