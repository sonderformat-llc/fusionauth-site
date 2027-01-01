# FusionAuth

> [!WARNING]
> This repository is generated from content that lives at [github.com/FusionAuth/fusionauth-site](https://github.com/FusionAuth/fusionauth-site/tree/main/astro/extractedcode/fusionauth-skills). Changes to files here _will be overwritten by that automation_. File an issue or pull request with [fusionauth-site](https://github.com/FusionAuth/fusionauth-site) instead.

Install [FusionAuth](https://fusionauth.io) on your machine, add FusionAuth login to your app, and get answers about FusionAuth from the official docs.

The plugin contains the following components:

* The `install-fusionauth-docker` skill installs FusionAuth with Docker Compose, including PostgreSQL and OpenSearch. The skill writes a Kickstart file that creates an admin user and a Local development Application, and confirms that FusionAuth is healthy.
* The `integrate-fusionauth` skill adds FusionAuth login to your app with OpenID Connect and your framework's standard library.
* The `manage-fusionauth` skill looks up and changes Tenants, Applications, Users, and other settings in a running FusionAuth instance through the FusionAuth API MCP server, which you connect with your own API key.
* The `what-the-fa` skill answers questions about FusionAuth from the Docs MCP server, and checks each fact in the answer against a source passage.
* The FusionAuth Docs MCP server answers questions about FusionAuth from the FusionAuth docs, YouTube channel, community forum, GitHub issues, and Terraform provider code.

## Use the Plugin

To install FusionAuth, ask your agent to install or run FusionAuth on your machine. The skill needs a POSIX shell, as on macOS, Linux, or WSL, and Docker 23 or later, so the skill works in Claude Code, Codex, and other harnesses that run commands on your machine. The skill asks for an email address for the admin user, and stores the email address, a random admin password, and a random client secret in the `.env` file next to `docker-compose.yml`. After the install, log in to the Admin UI at http://localhost:9011/admin with that email address and password. Apps on `localhost` can log in and sign up with the Local development Application, which accepts any redirect URL on `localhost` or `127.0.0.1`, so use the Application only for local development. The local instance has no email server, so verification and password reset emails don't send until you set up SMTP. Keep `.env` and the `kickstart` directory out of source control.

To add login to an app, ask your agent to add FusionAuth login to your app, such as "Add FusionAuth login to my Next.js app." The skill configures your framework's standard OpenID Connect library, and asks you to copy the client secret into your app's secrets file yourself. With FusionAuth from the install skill, the skill uses the Local development Application. With a hosted FusionAuth instance, or a redirect URL that the Local development Application doesn't accept, the skill asks for your instance URL and asks you to create an Application in the Admin UI.

To manage a FusionAuth instance, ask for the change, such as "Add an editor role to the Pied Piper Application." The `manage-fusionauth` skill uses the [FusionAuth API MCP server](https://fusionauth.io/docs/get-started/develop/local-api-mcp-server), which the plugin doesn't include, because the server needs an API key for your instance. The first time, the skill gives you the command to connect the server, and you enter the key in your own terminal. The skill reads each object before and after a change. The skill asks for your approval before a change to an instance that you haven't confirmed as a development instance, before a delete, before a change that replaces or removes existing values, and before a change to a whole Tenant.

To audit an instance, ask for a check against recommended settings, OAuth 2.1, or signing key guidance, such as "Audit my FusionAuth instance against OAuth 2.1." The `manage-fusionauth` skill gives you commands for the [FusionAuth CLI](https://fusionauth.io/docs/cli/audit), which you run in your own terminal with your own API key, and explains the reports.

To learn about FusionAuth, ask a question such as "How do I add Login with Google to a FusionAuth application?" The `what-the-fa` skill queries the FusionAuth Docs MCP server and answers with links to the docs. When your agent doesn't have the MCP server, such as after `npx skills add`, the skill calls the server with `curl`, or reads the docs from `https://fusionauth.io/llms.txt`.

## Data

The install skill copies the Docker Compose file that ships with the plugin, and pulls the FusionAuth, PostgreSQL, and OpenSearch images from Docker Hub. The plugin version matches the FusionAuth release that the compose file pins. FusionAuth runs on your machine and stores data in Docker volumes.

The install skill writes a Kickstart file with the admin email address, a random admin password, a random client secret, and a random API key. FusionAuth reads the file once, on the first start, to create the admin user and the Local development Application. The API key stays active after that, and can call almost every endpoint. The skills don't use the key after the install, so delete the key in the Admin UI, under Settings -> API Keys, where the description is `Kickstart key`. The skill also writes the email address, the password, and the client secret to `.env`.

These files stay on your machine. The skills don't read the key, the password, or the client secret back, and don't send them anywhere. When the integration skill needs the client secret, the skill asks you to copy the secret into your app yourself.

The install skill sets the optional `INSTALLATION_SOURCE` environment variable to your harness and model name, which tells FusionAuth that the install was AI-assisted.

The integration skill loads the public FusionAuth login page at `http://localhost:9011/oauth2/authorize`, with no credentials, to check for the Local development Application. The skill installs an OpenID Connect library for your framework from your language's package registry.

The `manage-fusionauth` skill uses an API key that you create. Your MCP client stores the key in its configuration file, and the API MCP server runs on your machine and sends the key only to your FusionAuth instance. Your agent sees the API responses, which can include user data and secrets such as an Application's client secret. The skill keeps secrets out of its messages and out of the files it writes. To limit what your agent can see and change, limit the API key's endpoints.

For an audit, you run the FusionAuth CLI yourself. The CLI runs on your machine, sends the key only to your FusionAuth instance, and sends the name of each command to FusionAuth as an anonymous usage event. To stop the events, set `FUSIONAUTH_TELEMETRY` to `false`. Your agent reads the reports, which name your Applications and keys but hold no secrets.

The Docs MCP server sends your questions to `https://ai.fusionauth.io/mcp/docs?client=plugin`. Without the MCP server, the `what-the-fa` skill sends your questions to `https://ai.fusionauth.io/mcp/docs?client=skill` with `curl`. The skill keeps secrets, tokens, and personal data from your code out of the questions. The server needs no account or sign-in.

For how FusionAuth handles your data, see the [FusionAuth Privacy Policy](https://fusionauth.io/privacy-policy).
