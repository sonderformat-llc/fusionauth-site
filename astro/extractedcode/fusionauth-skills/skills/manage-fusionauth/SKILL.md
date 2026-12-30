---
name: manage-fusionauth
description: Manage a running FusionAuth instance through the FusionAuth API MCP
  server. Use when the user asks to look up, create, change, or delete
  something in their instance, such as a Tenant, Application, User, role, or
  Identity Provider, to audit the instance's settings, or to export them to a
  Kickstart or Terraform file.
---

# Manage a FusionAuth Instance

The FusionAuth API MCP server, `@fusionauth/mcp-api`, has a tool for each
FusionAuth API operation, such as `retrieveTenantsWithId` and
`patchApplicationWithId`. The server reports some failed writes as successes,
so every write is a round trip: read the object, change it, and read it back.

1. Find the `retrieveTenantsWithId` tool, under any server prefix. When your
   harness loads tools on demand, search for the tool by name. When you don't
   have the tool, follow [setup.md](setup.md), next to this file, and stop.

2. Identify the instance. Call `retrieveOpenIdConfigurationWithId`, and read
   the host in `authorization_endpoint`. The `issuer` is a Tenant setting and
   can name another host. Tell the user which instance you're connected to.
   When the user asked for a different instance, follow "Change the
   Connection" in [setup.md](setup.md), and stop.

   Treat every instance as production until the user confirms that it's a
   development instance. A `localhost` address proves nothing, because a
   tunnel can lead to production. Ask once, before the first write.

3. Read the objects that the request names. Resolve each name to an Id with
   the retrieve and search tools, and ask the user when a name matches more
   than one object. Call `retrieveTenantsWithId` as well. When the instance
   has more than one Tenant, pass `X-FusionAuth-TenantId` to every tool that
   accepts it. The user tools `searchUsersByQueryWithId` and `deleteUserBulk`
   accept no Tenant, and cover every Tenant that the API key can reach. For
   these tools, add `tenantId:<Tenant Id>` to the `queryString`, and check the
   `tenantId` of each user in the results.

   Search tools return one page. Compare the number of results with `total`,
   and read the remaining pages before you answer a question about all
   objects. `searchUsersByQueryWithId` returns 25 users per page. To get the
   next page, pass the `nextResults` value from the response. To count more
   than 10,000 users, set `accurateTotal` to `true`. An instance that uses the
   database search engine returns no `nextResults`, so narrow the query until
   `total` is 25 or less. When you can't, tell the user that the list is
   incomplete.

   When the request changes nothing, answer from what you read, and stop.

4. Pick the tool by the kind of change:

   * To add an object, use a `create` tool. To register a user for an
     Application, use `registerWithId`.
   * To change a field, use a `patch` tool, and send only what changes. When
     the change touches an array, a Registration, or an IP access control
     list, follow "Patch Rules" below, because some patches replace data.
   * To make a change that a patch can't, use an `update` tool. An update
     replaces the whole object, so send the full object from step 3 with your
     change applied. An update erases every field that you leave out, that the
     tool's input schema lacks, that the API hides when you read the object,
     or that is a map the server empties (step 5). For example, a User hides
     the secret of an `authenticator` method in `twoFactor.methods`, and the
     server empties a Webhook's `headers`. When the object has a value in such
     a field, treat the change as one the tools can't make.

     The following updates also erase data that the object in the request
     doesn't show:

     * `updateTenantWithId` unlinks the Tenant from every Webhook that
       `webhookIds`, next to `tenant`, leaves out. Before the update, call
       `retrieveWebhook`, and fill `webhookIds` with the Id of each Webhook
       that has `global` set to `false` and the Tenant in `tenantIds`. When
       you can't read the Webhooks, stop, and tell the user that the key needs
       `GET` on `/api/webhook`. After the update, read the Webhooks again, and
       check that each one still lists the Tenant.
     * `updateGroupWithId` reads the Group's roles from `roleIds`, next to
       `group`. Fill `roleIds` with every role Id in `group.roles` that the
       Group keeps.
     * `updateGroupMembersWithId` replaces the whole membership of the Group,
       although its description says "Creates a member in a group." To add a
       member, use `createGroupMembersWithId`. To change a member, send every
       member of the Group, from all pages of `searchGroupMembersWithId`.
   * To delete an object, use a `delete` tool. A tool with a `hardDelete`
     parameter, such as `deleteUserWithId`, deactivates the object unless
     `hardDelete` is `true`. A tool without the parameter deletes
     permanently, and `deleteTenantWithId` also deletes the Tenant's
     Applications and Users.

     For `deleteUserBulk`, put every parameter inside `requestBody`, because
     the tool has a second `dryRun` and `hardDelete` outside it. First, run a
     preview with `requestBody.dryRun` set to `true`. When the response
     doesn't have `dryRun` set to `true`, the users may be deleted already, so
     stop, and tell the user. Otherwise, look up the users in the response,
     and show the user the count and the Tenants. Then delete by
     `requestBody.userIds`, so the delete matches what the user approved.

   When the tool isn't available, the connection leaves out its group. Follow
   "Change the Connection" in [setup.md](setup.md), and stop.

5. Check every field of the request against the tool's input schema. The
   server drops a field that the schema lacks, at any depth, and still reports
   success. Put the body inside `requestBody`, because the server sends an
   empty request without it.

   The tools can't make some changes. `data` fields accept only objects as
   values, not strings or numbers. The server also empties some maps: the
   `headers` of a Webhook, the `countryMinimumAgeForSelfConsent` of a Consent,
   and every localized map, such as `localizedSubjects` and
   `localizedMessages`. For a change that the tools can't make, tell the user
   why, and give the steps in the Admin UI instead. For the steps, use the
   `what-the-fa` skill.

6. Get the user's approval when the change does any of the following:

   * Writes to an instance that the user hasn't confirmed as a development
     instance.
   * Deletes or deactivates an object, removes a value from an array, or
     replaces a whole object.
   * Changes a Tenant or the system configuration, which affects every
     Application that uses them.
   * Sends an email or a message to a user.

   Show the instance, the name and Id of each object, and the old and new
   value of each field. For any other change, the user's request is the
   approval.

   The Application named `FusionAuth` is the Admin UI. Keep that Application,
   its Tenant, and at least one user with its `admin` role active, or nobody
   can log in to the Admin UI.

7. Send the change, and read the result. Only text that starts with
   `API Response` is a success. The server returns errors as plain text and
   cuts the API's message at 200 characters, so a validation error can hide
   more errors after the first. A `401` means that the API key is wrong or
   lacks the permission. Tell the user which endpoint and method the key
   needs, and stop.

   Then read the object back. The change is done when every field that you
   sent has the new value, and every other field matches step 3. When a field
   differs, tell the user, and fix it before you make the next change.

8. Report each object that changed, with its name, its Id, and the old and new
   values. List anything in the request that you didn't change, and why.

## Patch Rules

A `patch` tool keeps the fields that you leave out, except that
`patchRegistrationWithId` and `patchIPAccessControlListWithId` replace the
whole object. For these two tools, follow the rules in step 4 for `update`
tools. For example, a Registration patch with only a new role erases the
user's other roles for that Application.

A patch treats an array in one of the following ways:

* Replaces the array. Send the full array: every value from step 3 that stays,
  plus the new values. To remove a value, leave the value out. The following
  arrays work this way:
  * In an Application's `oauthConfiguration`: `authorizedRedirectURLs`,
    `authorizedOriginURLs`, `authorizedResourceUris`, and `enabledGrants`.
  * In an Application's `samlv2Configuration`: `authorizedRedirectURLs`.
  * In an Application's `cleanSpeakConfiguration`: `applicationIds`.
  * In a Messenger: `messageTypes`.
* Ignores the array. For `application.roles`, `application.scopes`, and
  `user.memberships`, use the tools for Application roles, OAuth scopes, and
  Group members, such as `createApplicationRole` and
  `createGroupMembersWithId`.
* Appends to the array, for every other array. Send only the new values,
  because repeating a value can cause an error. To remove a value, or to
  change an object that is already in the array, use an `update` tool.

## Secrets

The retrieve tools return secrets, such as the client secret of an
Application. Refer to a secret by its location, such as the Application's
OAuth tab, and leave the value out of messages, code, and files. In a
Kickstart file, write `#{ENV.<NAME>}` in place of each secret. In a Terraform
file, use a variable marked `sensitive`.

When a change needs a secret that the user holds, such as the client secret
of an Identity Provider or an SMTP password, ask the user to enter the secret
in the Admin UI.

When you create a user for a real person, set `sendSetPasswordIdentityType`
to `email`, so the person picks the password. FusionAuth sends that email only
when the Tenant has SMTP and a set password email template. Without them, ask
the user to create the person in the Admin UI. For a test user on a
development instance, generate a random password, and give it to the user.
