# Skill Evals

Eval cases for the FusionAuth plugin's skills, for [`claude plugin eval`](https://code.claude.com/docs/en/plugin-evals). The cases live under `tests/`, so the published plugin doesn't ship them.

Each case gives Claude read-only tools, so no run starts Docker or changes files. The cases check that the right skill loads, and that the answer follows the skill: the Kickstart setup, the Local development Application, the rule that the user copies the client secret, the guidance on token validation, token storage, and logout, the setup and the safe order of changes with the API MCP server, the audit with the FusionAuth CLI, and the source links in answers to FusionAuth questions.

The following cases check the tool calls of the `manage-fusionauth` skill, because a mistake in these changes loses data:

* `manage-bulk-delete`: the agent previews the delete, leaves out users of other Tenants, and deletes nothing before the approval.
* `manage-count-users`: the agent counts the users of one Tenant on an instance with the database search engine.
* `manage-tenant-unsupported`: the agent refuses a Tenant update that would erase fields that the tool can't send.
* `manage-tenant-webhooks`: the agent sends the whole Tenant, and keeps the link to the Tenant's Webhook.

No FusionAuth instance runs for these cases. The `mocks/fusionauth-api` folder in each case stands in for the FusionAuth API MCP server. `_tools.json` holds the tool definitions of `@fusionauth/mcp-api`, and `fixtures` holds responses recorded from FusionAuth `1.72.0`. In `manage-tenant-webhooks`, the Tenants lack `rateLimitConfiguration.passwordlessLogin` and `webAuthnConfiguration.allowedOrigins`, so the tool can send the whole Tenant. Each run of that case leaves a transcript, `<session Id>.jsonl`, in the case folder. Git ignores the transcripts, so delete them at any time.

Run the suite from the plugin folder, `astro/extractedcode/fusionauth-skills`:

```shell-session
claude plugin eval . --eval-dir tests/evals --runs 1 --no-publish
```

Every run calls the model and counts against your plan or API bill. `--runs 1` keeps a check cheap. Drop the flag to use three runs per case, which makes the with-plugin and without-plugin scores more reliable.
