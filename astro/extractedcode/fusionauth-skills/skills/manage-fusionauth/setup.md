# Connect the FusionAuth API MCP Server

The user runs these steps, because the API key is a secret. Keep the key out
of the conversation: don't ask for the key, and don't read the MCP client's
configuration file.

## Connect

1. Find the instance URL. When the user names an instance, use its URL. When
   the user names none and http://localhost:9011/api/health responds, use
   `http://localhost:9011`. Otherwise, ask for the URL. When the user has no
   instance, use the `install-fusionauth-docker` skill first.

2. Check that `node --version` prints version 20 or later. When it doesn't,
   ask the user to install Node.js from https://nodejs.org, and stop.

3. Pick the tool groups for the user's request. Leave out the groups that the
   request doesn't need:

   | Group | Allows |
   |---|---|
   | `retrieve,search` | Reading. Always include both. |
   | `create` | Creating objects. |
   | `patch` | Changing fields, adding values to arrays, and removing values from the arrays that a patch replaces, such as redirect URLs. |
   | `update` | Clearing fields, and removing or replacing values in every other array. |
   | `delete` | Deactivating and deleting objects. |
   | `other` | Everything else, such as registering users, generating keys, and sending emails. |

   For the arrays that a patch replaces, see "Patch Rules" in
   [SKILL.md](SKILL.md).

   The two read groups take about 17,000 tokens of tool definitions. Adding
   `create` and `patch` takes about 142,000. When the user's client loads
   every tool up front, warn the user, and add one group at a time.

   For a run where nobody can approve a change, such as `copilot -p` or a CI
   job, pick only `retrieve,search`, and give the API key no endpoint that
   writes. Some clients tell the agent not to ask for confirmation in such a
   run, and the agent then makes changes without approval.

4. Ask the user to create an API key in the Admin UI, at
   `<instance URL>/admin`, under Settings -> API Keys. List the endpoints and
   methods that the key needs:

   * `GET` on `/api/tenant`, for every request.
   * `GET` on the endpoint of each object that you read or change, such as
     `/api/application`. Every change reads the object before and after.
   * `GET` on `/api/webhook`, when the request needs `update` on a Tenant.
   * `POST` on the search endpoints, such as `/api/application/search`.
   * The method and endpoint of each change, such as `PATCH` on
     `/api/application`.

   Tell the user that a key with no endpoints selected can call every
   endpoint.

5. Give the user the command for their client, with the instance URL and the
   groups filled in. Ask the user to run the command in their own terminal, in
   the project folder. The command waits for the user to paste the key and
   press Enter, and doesn't show the key.

   For Claude Code:

   ```shell
   bash -c 'read -rs key && claude mcp add fusionauth-api -e API_KEY_APIKEYAUTH="$key" -e API_BASE_URL="<instance URL>" -e USE_TOOLS="<groups>" -- npx -y @fusionauth/mcp-api@1.0.1'
   ```

   For Codex:

   ```shell
   bash -c 'read -rs key && codex mcp add fusionauth-api --env API_KEY_APIKEYAUTH="$key" --env API_BASE_URL="<instance URL>" --env USE_TOOLS="<groups>" -- npx -y @fusionauth/mcp-api@1.0.1'
   ```

   For GitHub Copilot CLI:

   ```shell
   bash -c 'read -rs key && copilot mcp add fusionauth-api --env API_KEY_APIKEYAUTH="$key" --env API_BASE_URL="<instance URL>" --env USE_TOOLS="<groups>" -- npx -y @fusionauth/mcp-api@1.0.1'
   ```

   Claude Code adds the server to the current project. Codex and Copilot CLI
   add the server to every project, so tell those users that the agent can
   reach the instance from any project until they remove the server.

   Keep `bash -c`, because `read -rs` doesn't hide the key in every shell.
   Keep the version, so that `npx` doesn't run a newer release with the key.

   For another client, point the user to
   https://fusionauth.io/docs/get-started/develop/local-api-mcp-server, and
   give the values for `API_BASE_URL` and `USE_TOOLS`. For the package, give
   `@fusionauth/mcp-api@1.0.1`. The client stores the key in its configuration
   file, so the user keeps that file out of source control.

6. Ask the user to restart the agent and to repeat the request. The tools load
   when the agent starts.

## Change the Connection

The server reads the instance, the key, and the groups once, when it starts.
To change any of them, the user removes the server and connects again from
step 3 of "Connect". To remove the server, the user runs
`claude mcp remove fusionauth-api` for Claude Code,
`codex mcp remove fusionauth-api` for Codex, or
`copilot mcp remove fusionauth-api` for Copilot CLI, with the name that they
gave the server. When the request needs a new group, check that the API key
also has the endpoints and methods for that group.
