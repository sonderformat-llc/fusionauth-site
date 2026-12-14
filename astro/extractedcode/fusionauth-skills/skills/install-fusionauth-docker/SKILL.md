---
name: install-fusionauth-docker
description: Run FusionAuth locally with Docker Compose. Use when the user wants
  FusionAuth installed, started, or tried out on their machine.
---

# Install FusionAuth with Docker

This skill installs the FusionAuth release that its compose file pins, along
with PostgreSQL and OpenSearch. If a step fails in a way this skill doesn't
cover, check the matching step in
https://fusionauth.io/docs/get-started/install.md.

1. Check that `docker compose version` succeeds. If it fails, tell the user to
   install Docker 23 or later, or a compatible tool such as OrbStack or Podman,
   and stop. If the user has Podman, replace `docker` with `podman` in every
   command below.

2. Check whether FusionAuth is already running:

   ```shell
   curl -fsS -o /dev/null http://localhost:9011/api/health
   ```

   If it succeeds, skip to step 8. Otherwise, check that nothing is listening
   on port 9011 (FusionAuth) or 9200 (OpenSearch). If something is, tell the
   user which process holds the port and ask whether to stop it. Continue once
   both ports are free.

3. Install into `~/fusionauth`, unless the user names another directory. Run
   every command from now on in that directory.

   If the directory already holds a `docker-compose.yml`, an earlier install
   created it and its passwords match the existing database. Keep that file and
   skip to step 6.

   Otherwise, create the directory and copy the `docker-compose.yml.txt` file
   that ships next to this `SKILL.md` into it as `docker-compose.yml`. Keep the
   pinned image version: it matches the release the docs document.

   When no `docker-compose.yml.txt` sits next to this `SKILL.md`, such as when
   the user pasted the skill into the harness, ask the user to download the
   compose file into the directory by following
   https://fusionauth.io/docs/get-started/install.md, then continue. You only
   run the reviewed compose file that ships with this skill, so any other copy
   comes from the user.

4. Replace the example passwords in the new copy with random values, so no two
   installs share a password:

   ```shell
   sed -i.bak \
     -e "s/example_postgres_password_change_me/$(openssl rand -hex 16)/g" \
     -e "s/example_fusionauth_password_change_me/$(openssl rand -hex 16)/g" \
     docker-compose.yml && rm docker-compose.yml.bak
   ```

   If `openssl` isn't installed, generate two random 32-character hex strings
   another way. Tell the user that the passwords are in `docker-compose.yml`,
   and that they only protect this local install.

5. Record the install as AI-assisted by writing your harness name, model name,
   and model version to `.env`:

   ```shell
   echo 'INSTALLATION_SOURCE=<harness> / <model> <version>' > .env
   ```

6. Start the containers:

   ```shell
   docker compose up -d
   ```

7. Wait for FusionAuth to report healthy. The first start can take several
   minutes while Docker pulls images and OpenSearch starts. This polls the
   Health API every 5 seconds for up to 10 minutes, and the last command's exit
   status is the result:

   ```shell
   for attempt in $(seq 120); do
     curl -fsS -o /dev/null http://localhost:9011/api/health && break
     sleep 5
   done
   curl -fsS -o /dev/null http://localhost:9011/api/health
   ```

   If it fails, run `docker compose ps` and `docker compose logs fusionauth`,
   show the user the relevant errors, and stop.

8. Tell the user that FusionAuth is running, and that they can open the Admin UI
   at http://localhost:9011/admin to create their admin account. For the
   Admin UI setup that follows, point them to
   https://fusionauth.io/docs/get-started/first-time-setup.md. To add FusionAuth
   login to an app, use the `integrate-fusionauth` skill. For follow-up
   questions, use the `search_fusionauth_sources` and `ask_fusionauth_question`
   tools from the FusionAuth Docs MCP server when they are available.

To stop FusionAuth, run `docker compose down` in the install directory. To also
delete its data, run `docker compose down -v`, but only when the user asks for
that.
