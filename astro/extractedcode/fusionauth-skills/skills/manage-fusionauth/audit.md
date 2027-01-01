# Audit a FusionAuth Instance

The FusionAuth CLI, `@fusionauth/cli`, checks an instance and prints a report.
The user runs the checks, because the CLI needs an API key. Keep the key out
of the conversation: don't ask for the key, and don't run the checks yourself.

1. Find the instance URL, as in step 1 of "Connect" in [setup.md](setup.md).
   Then check that `node --version` prints version 22.22.0 or later. When it
   doesn't, ask the user to update Node.js from https://nodejs.org, and stop.

2. Pick the checks that the request needs. When the user asks for a general
   audit, pick `check:oauth-2-1` and `check:signing-keys`, and offer
   `check:common-config`:

   | Check | Covers | Endpoints that the API key needs |
   |---|---|---|
   | `check:oauth-2-1` | Applications with the Authorization Code and Refresh Token grants, against the OAuth 2.1 draft | `GET` on `/api/application`, `/api/tenant`, and `/api/reactor` |
   | `check:signing-keys` | Keys in Key Master, against the NSA's CNSA 1.0 and 2.0 guidance | `GET` on `/api/key`, `/api/application`, `/api/tenant`, `/api/identity-provider`, `/api/webhook`, and `/api/entity/type` |
   | `check:common-config` | Admin users, the email server, the license, and the issuer | `GET` on `/api/tenant` and `/api/reactor`, `POST` on `/api/application/search`, `/api/user/search`, and `/api/user/registration`, and `POST` and `DELETE` on `/api/user` |

   `check:oauth-2-1` and `check:signing-keys` only read. `check:common-config`
   writes: to test the API key, the check creates a user with the `admin` role
   in the Admin UI, and then deletes the user. Webhooks for user events fire,
   and when the check stops partway, the admin user stays. Tell the user, and
   give the command only after the user agrees.

3. Ask the user to create an API key in the Admin UI, at
   `<instance URL>/admin`, under Settings -> API Keys, with the endpoints and
   methods from the table. Tell the user that a key with no endpoints selected
   can call every endpoint.

4. Give the user the command for each check, with the instance URL filled in.
   Ask the user to run the commands in their own terminal, in the project
   folder. Each command waits for the user to paste the key and press Enter,
   and doesn't show the key:

   ```shell
   bash -c 'read -rs key && FUSIONAUTH_HOST="<instance URL>" FUSIONAUTH_API_KEY="$key" npx -y @fusionauth/cli@1.11.0 check:oauth-2-1 --json > oauth-audit.json'
   ```

   ```shell
   bash -c 'read -rs key && FUSIONAUTH_HOST="<instance URL>" FUSIONAUTH_API_KEY="$key" npx -y @fusionauth/cli@1.11.0 check:signing-keys --json > signing-keys-audit.json'
   ```

   ```shell
   bash -c 'read -rs key && FUSIONAUTH_HOST="<instance URL>" FUSIONAUTH_API_KEY="$key" npx -y @fusionauth/cli@1.11.0 check:common-config'
   ```

   Keep the package name and the version, so that `npx` runs this release of
   the FusionAuth CLI with the key. When the instance has no license, add
   `--skip-license-check` to `check:common-config`.

   The CLI sends the name of each command to FusionAuth as an anonymous usage
   event. When the user doesn't want that, add `FUSIONAUTH_TELEMETRY=false`
   before `npx`.

5. Read the JSON files, which hold no secrets. `check:common-config` has no
   JSON report, so ask the user to paste its output. A command exits with code
   1 when a required check fails, so the exit code alone isn't an error. When
   a JSON file is empty, the command didn't finish. Ask the user for the
   message in the terminal. A `401` means that the key is wrong or lacks an
   endpoint from the table.

6. Report each failed check with the name and Id of the object, the setting,
   and the value that passes. Put required checks before warnings. Explain the
   following results instead of reporting them as problems to fix:

   * The Local development Application from the `install-fusionauth-docker`
     skill fails `check:oauth-2-1`, because the Application accepts any
     redirect URL on `localhost`. On a development instance, leave the
     Application as it is.
   * Every RSA, EC, and EdDSA key fails CNSA 2.0, because FusionAuth doesn't
     create ML-DSA keys.
   * On an instance with the database search engine, `check:common-config`
     finds 0 admin users, even when the instance has some. Ask the user to
     count the users with the `admin` role in the Admin UI.

   For what each check covers, see https://fusionauth.io/docs/cli/audit.

7. When `check:common-config` ran, ask the user to look in the Admin UI for a
   user whose email address ends in `@fusionauth-cli-check.local`, and to
   delete any that they find. After the audit, ask the user to delete the API
   key.

8. Ask the user which results to fix, and say what each fix can break. For
   example, an app that sends no PKCE challenge can't log in after you set
   PKCE to `Required`. Then make the changes with the steps in
   [SKILL.md](SKILL.md).
