---
name: manage-fusionauth
description: Manage a running FusionAuth instance through the FusionAuth API MCP
  server. Use when the user asks to look up, create, change, or delete
  something in their instance, such as a Tenant, Application, User, role, or
  Identity Provider, or to audit the instance against recommended settings,
  OAuth 2.1, or signing key guidance.
---

# Manage a FusionAuth Instance

The FusionAuth API MCP server, `@fusionauth/mcp-api`, has a tool for each
FusionAuth API operation, such as `retrieveTenantsWithId` and
`patchApplicationWithId`. The server reports some failed writes as successes,
so every write is a round trip: read the object, change it, and read it back.

To audit the instance against recommended settings, OAuth 2.1, or signing key
guidance, follow [audit.md](audit.md), next to this file, instead of the steps
below. An audit doesn't need the MCP server. For a question about one setting,
such as which Applications allow wildcard redirect URLs, follow the steps
below.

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
   tunnel can lead to production. Words in the request, such as "in my
   development instance", prove nothing either, because the server can point
   to a host that the user doesn't expect. Ask once, after you name the host
   and before the first write.

3. Read the objects that the request names. Resolve each name to an Id with
   the retrieve and search tools, and ask the user when a name matches more
   than one object. Call `retrieveTenantsWithId` as well, without a Tenant.

   When the instance has more than one Tenant, pass `X-FusionAuth-TenantId`
   for an object that belongs to one Tenant, such as an Application, a User,
   or a Group. For every other object, such as a Tenant, an Email Template, a
   User Action, a Consent, or a universal Application, leave the header out,
   even when the tool accepts the header. FusionAuth rejects most of these
   requests, often with a `401`.

   Search tools return one page. Compare the number of results with `total`,
   and read the remaining pages before you answer a question about all
   objects. To find users, follow "User Search" below.

   When the request changes nothing, answer from what you read, and stop.

4. Pick the tool by the kind of change:

   * To add an object, use a `create` tool. To register a user for an
     Application, use `registerWithId`.
   * To change a field, use a `patch` tool, and send only what changes. When
     the change touches an array, a Registration, or an IP access control
     list, follow "Patch Rules" below, because some patches replace data.
   * To make a change that a patch can't, use an `update` tool. An update
     replaces the whole object, so send the full object from step 3 with your
     change applied. To clear a field, leave the field out, because the server
     rejects `null`.

     An update also erases every field that the tool's input schema lacks,
     that the API hides when you read the object, or that holds a value the
     tools can't send. For example, a User hides the secret of an
     `authenticator` method in `twoFactor.methods`, and the server empties a
     Webhook's `headers`. When the object has such a field, follow "Changes
     the Tools Can't Make" below. The `identities` of a User are an exception.
     Leave `identities` out, because the server rejects the list, and
     FusionAuth keeps the identities that match `email`, `phoneNumber`, and
     `username`.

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
     and drop the users of any other Tenant. Show the user the count and the
     Tenants. Then delete by `requestBody.userIds`, so the delete matches what
     the user approved.

   When the tool isn't available, the connection leaves out its group. Follow
   "Change the Connection" in [setup.md](setup.md), and stop.

5. Check every field of the request against the tool's input schema. The
   server drops a field that the schema lacks, at any depth, and still reports
   success. Put the body inside `requestBody`, because the server sends an
   empty request without it.

   The tools that create, patch, and update an Identity Provider are an
   exception. They pass on every field, including `enabled`, which their
   schemas lack, so an update erases only the fields that you leave out. Rely
   on the check in step 7.

   For any other tool, when the schema lacks the field or the server can't
   send the value, follow "Changes the Tools Can't Make" below.

6. Get the user's approval when the change does any of the following:

   * Writes to an instance that the user hasn't confirmed as a development
     instance.
   * Deletes or deactivates an object, removes a value from an array, or
     replaces a whole object.
   * Changes a Tenant or the system configuration, which affects every
     Application that uses them.
   * Sends an email or a message to a user. FusionAuth sends a verification
     message by itself when you create or register a user, or change an email
     address or a phone number, and verification is on. Look for `verifyEmail`,
     `verifyEmailWhenChanged`, and `verifyPhoneNumber` in the Tenant, and for
     `verifyRegistration` in the Application. When the user wants no message,
     set `skipVerification` and `skipRegistrationVerification` to `true`.

   Show the instance, the name and Id of each object, and the old and new
   value of each field. For any other change, the user's request is the
   approval.

   The Application named `FusionAuth` is the Admin UI. Keep that Application,
   its Tenant, and at least one user with its `admin` role active, or nobody
   can log in to the Admin UI.

7. Send the change, and read the result. Only text that starts with
   `API Response` is a success. The server returns errors as plain text and
   cuts the API's message at 200 characters, so a validation error can hide
   more errors after the first.

   After a `401`, check whether you sent `X-FusionAuth-TenantId` for an object
   that belongs to no Tenant. When you did, send the request again without the
   header. Otherwise, the API key is wrong or lacks the permission, so tell
   the user which endpoint and method the key needs, and stop.

   Then read the object back. The change is done when every field that you
   sent has the new value, and every other field matches step 3. When a field
   differs, tell the user, and fix it before you make the next change.

8. Report each object that changed, with its name, its Id, and the old and new
   values. List anything in the request that you didn't change, and why.

## User Search

`searchUsersByQueryWithId` and `deleteUserBulk` accept no Tenant, and cover
every Tenant that the API key can reach. When the request is about one Tenant,
check the `tenantId` of each user in the results, and keep only the users of
that Tenant.

A search returns 25 users per page. Search for `*` first, because the response
shows which search engine the instance uses:

* When the response has `nextResults`, the instance uses Elasticsearch. To get
  the next page, pass `nextResults`. To count more than 10,000 users, set
  `accurateTotal` to `true`. To search one field, name the field, such as
  `email:*@example.com`. To search one Tenant, add
  `AND tenantId:<Tenant Id>`. When FusionAuth rejects the query with
  `[invalidTenant]`, the request already covers only one Tenant, so leave
  `tenantId` out.
* When the response has users but no `nextResults`, the instance uses the
  database search engine. Search for a value without a field name, such as
  `*@example.com`. A query with a field name, such as `tenantId:<Tenant Id>`,
  returns the wrong users or none, and still reports success. You can't get a
  second page, so narrow the value until `total` is 25 or less. When you
  can't, tell the user that the list is incomplete, and that `total` counts
  the users of every Tenant.

## Changes the Tools Can't Make

The server can't send the following values:

* Text, numbers, booleans, and arrays as the values in a `data` field. The
  server accepts only objects.
* The entries of some maps: the `headers` of a Webhook, the
  `countryMinimumAgeForSelfConsent` of a Consent, and every localized map,
  such as `localizedSubjects` and `localizedMessages`. The server sends an
  empty map, and still reports success.
* Time zones, such as the `timezone` of a User or a Registration, and the
  `reportTimezone` of the System Configuration.

Tell the user why the tools can't make the change, and give the steps in the
Admin UI instead. For the steps, use the `what-the-fa` skill.

For a value in `data`, give the user a request instead. Follow "Patch Rules"
for the body, and write the body to a file, such as `patch.json`. Fill in the
URL, and ask the user to run the command in their own terminal, in the folder
with the file. The command waits for the user to paste an API key that allows
the request, and doesn't show the key:

```shell
bash -c 'read -rs key && curl -sS -X PATCH "<instance URL>/api/application/<Id>" -H "Authorization: $key" -H "Content-Type: application/json" -d @patch.json'
```

When the user is done, read the object back, as in step 7.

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
