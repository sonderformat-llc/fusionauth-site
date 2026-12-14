"""Shows that each check in test_skills.py fails on a broken input, so a check that can never fail doesn't pass silently."""

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

# importing test_skills would leave a __pycache__ folder in the repo
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import test_skills  # noqa: E402

COMPOSE = """services:
  db:
    image: postgres:16.0-bookworm
  fusionauth:
    image: fusionauth/fusionauth-app:1.72.0
  search:
    image: opensearchproject/opensearch:2.11.0
"""


class Images(unittest.TestCase):
    def test_pinned_images_matching_the_plugin_version_pass(self):
        self.assertEqual(test_skills.check_images(COMPOSE, "1.72.0"), [])

    def test_an_image_without_a_tag_fails(self):
        compose = COMPOSE.replace("postgres:16.0-bookworm", "postgres")
        self.assertIn("postgres", " ".join(test_skills.check_images(compose, "1.72.0")))

    def test_a_latest_tag_fails(self):
        compose = COMPOSE.replace("opensearch:2.11.0", "opensearch:latest")
        self.assertIn("opensearchproject/opensearch:latest", " ".join(test_skills.check_images(compose, "1.72.0")))

    def test_a_fusionauth_tag_other_than_the_plugin_version_fails(self):
        errors = test_skills.check_images(COMPOSE, "1.73.0")
        self.assertEqual(len(errors), 1)
        self.assertIn("1.73.0", errors[0])

    def test_a_compose_file_without_fusionauth_fails(self):
        compose = COMPOSE.replace("fusionauth/fusionauth-app:1.72.0", "example/app:1.0")
        self.assertIn("fusionauth/fusionauth-app", " ".join(test_skills.check_images(compose, "1.72.0")))

    def test_images_pinned_by_digest_pass(self):
        compose = COMPOSE.replace("postgres:16.0-bookworm", "postgres@sha256:abc").replace("app:1.72.0", "app:1.72.0@sha256:def")
        self.assertEqual(test_skills.check_images(compose, "1.72.0"), [])


PORTS = COMPOSE.replace("fusionauth-app:1.72.0\n", "fusionauth-app:1.72.0\n    ports:\n      - 9011:9011\n")
SKILL_URLS = "Poll http://localhost:9011/api/health, then open http://localhost:9011/admin.\n"


class Ports(unittest.TestCase):
    def test_a_port_the_compose_file_publishes_passes(self):
        self.assertEqual(test_skills.check_ports(SKILL_URLS, PORTS), [])

    def test_a_port_the_compose_file_maps_elsewhere_fails(self):
        errors = test_skills.check_ports(SKILL_URLS, PORTS.replace("9011:9011", "9012:9011"))
        self.assertEqual(len(errors), 1)
        self.assertIn("9011", errors[0])

    def test_a_quoted_port_with_a_host_address_passes(self):
        compose = PORTS.replace("- 9011:9011", '- "127.0.0.1:9011:9011"')
        self.assertEqual(test_skills.check_ports(SKILL_URLS, compose), [])

    def test_an_ipv6_host_address_passes(self):
        compose = PORTS.replace("- 9011:9011", '- "[::1]:9011:9011"')
        self.assertEqual(test_skills.check_ports(SKILL_URLS, compose), [])

    def test_the_long_syntax_passes(self):
        compose = PORTS.replace("- 9011:9011", "- target: 9011\n        published: 9011")
        self.assertEqual(test_skills.check_ports(SKILL_URLS, compose), [])

    def test_a_list_item_outside_ports_does_not_count(self):
        compose = PORTS.replace("    ports:\n      - 9011:9011", "    extra_hosts:\n      - 9011:9011")
        self.assertEqual(len(test_skills.check_ports(SKILL_URLS, compose)), 1)


PASSWORDS = """services:
  db:
    environment:
      POSTGRES_PASSWORD: example_postgres_password_change_me
  fusionauth:
    environment:
      DATABASE_ROOT_PASSWORD: example_postgres_password_change_me
      DATABASE_PASSWORD: example_fusionauth_password_change_me
"""
SED = """4. Replace the example passwords:

   ```shell
   sed -i.bak \\
     -e "s/example_postgres_password_change_me/$(openssl rand -hex 16)/g" \\
     -e "s/example_fusionauth_password_change_me/$(openssl rand -hex 16)/g" \\
     docker-compose.yml && rm docker-compose.yml.bak
   ```
"""


class PasswordStep(unittest.TestCase):
    def test_the_documented_sed_replaces_both_passwords(self):
        self.assertEqual(test_skills.check_password_step(SED, PASSWORDS), [])

    def test_a_sed_that_misses_a_placeholder_fails(self):
        skill = SED.replace('     -e "s/example_fusionauth_password_change_me/$(openssl rand -hex 16)/g" \\\n', "")
        self.assertIn("example_fusionauth_password_change_me", " ".join(test_skills.check_password_step(skill, PASSWORDS)))

    def test_a_sed_that_sets_one_password_for_both_fails(self):
        skill = SED.replace("$(openssl rand -hex 16)", "same")
        self.assertIn("same password", " ".join(test_skills.check_password_step(skill, PASSWORDS)))

    def test_a_sed_that_errors_fails(self):
        skill = SED.replace("docker-compose.yml &&", "missing.yml &&")
        self.assertIn("failed", " ".join(test_skills.check_password_step(skill, PASSWORDS)))

    def test_a_skill_without_the_step_fails(self):
        self.assertIn("no shell block", " ".join(test_skills.check_password_step("1. Start it.\n", PASSWORDS)))

    def test_a_shell_session_block_also_runs(self):
        self.assertEqual(test_skills.check_password_step(SED.replace("```shell", "```shell-session"), PASSWORDS), [])

    def test_a_compose_file_without_the_password_keys_fails(self):
        compose = PASSWORDS.replace("POSTGRES_PASSWORD:", "PG_PASS:")
        self.assertIn("POSTGRES_PASSWORD", " ".join(test_skills.check_password_step(SED, compose)))


@unittest.skipUnless(shutil.which("docker"), "needs Docker")
class ComposeConfig(unittest.TestCase):
    def test_a_valid_compose_file_passes(self):
        self.assertEqual(test_skills.check_compose_config(PORTS), [])

    def test_an_invalid_compose_file_fails(self):
        errors = test_skills.check_compose_config(PORTS.replace("9011:9011", "not-a-port"))
        self.assertEqual(len(errors), 1)
        self.assertIn("not-a-port", errors[0])


LINKS = """Read https://fusionauth.io/docs/get-started/install.md and follow it.
Download it by following https://fusionauth.io/docs/get-started/install, then continue.
Point them to https://fusionauth.io/docs/get-started/first-time-setup.md.
Poll http://localhost:9011/api/health.
"""


class Links(unittest.TestCase):
    def test_links_that_resolve_pass(self):
        seen = []
        self.assertEqual(test_skills.check_links(LINKS, lambda url: seen.append(url) or 200), [])
        # sentence punctuation isn't part of a URL, and local URLs aren't fetched
        # agents fetch the .md variant of a docs page, so a page without one is checked as .md too
        self.assertEqual(seen, [
            "https://fusionauth.io/docs/get-started/install.md",
            "https://fusionauth.io/docs/get-started/install",
            "https://fusionauth.io/docs/get-started/first-time-setup.md",
        ])

    def test_a_docs_page_without_an_md_variant_fails(self):
        skill = "Follow https://fusionauth.io/docs/get-started/install, then continue.\n"
        errors = test_skills.check_links(skill, lambda url: 404 if url.endswith(".md") else 200)
        self.assertEqual(errors, ["https://fusionauth.io/docs/get-started/install.md returns 404"])

    def test_a_link_that_does_not_resolve_fails(self):
        errors = test_skills.check_links(LINKS, lambda url: 404 if url.endswith("install") else 200)
        self.assertEqual(errors, ["https://fusionauth.io/docs/get-started/install returns 404"])


REVIEW = {"positive": [{"prompt": "Install FusionAuth on my machine with Docker."}], "negative": [{"prompt": "Install Keycloak with Docker."}]}


class ReviewCasesInEvals(unittest.TestCase):
    def test_review_prompts_with_trigger_cases_pass(self):
        cases = ["  prompt: Install FusionAuth on my machine with Docker.\n", '  prompt: "Install Keycloak with Docker."\n']
        self.assertEqual(test_skills.check_review_cases(REVIEW, cases), [])

    def test_a_review_prompt_without_a_trigger_case_fails(self):
        cases = ["  prompt: Install FusionAuth on my machine with Docker.\n"]
        self.assertEqual(test_skills.check_review_cases(REVIEW, cases), ['plugin.json review case "Install Keycloak with Docker." has no trigger case in tests/evals'])

    def test_an_escaped_quote_in_a_prompt_is_decoded(self):
        review = {"positive": [{"prompt": 'Say "hi" to FusionAuth.'}]}
        self.assertEqual(test_skills.check_review_cases(review, ['execution:\n  prompt: "Say \\"hi\\" to FusionAuth."\n']), [])

    def test_a_prompt_key_outside_execution_does_not_count(self):
        review = {"negative": [{"prompt": "Install Keycloak with Docker."}]}
        case = "graders:\n  - name: judge\n    prompt: Install Keycloak with Docker.\n"
        self.assertEqual(len(test_skills.check_review_cases(review, [case])), 1)


class WholeScript(unittest.TestCase):
    def test_the_plugin_passes_every_check(self):
        run = subprocess.run([sys.executable, "tests/test_skills.py"], cwd=Path(__file__).parent.parent, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertIn("ok   bundled compose file", run.stdout)


if __name__ == "__main__":
    unittest.main()
