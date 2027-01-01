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
   objects. Before you search for users, read [users.md](users.md), because
   some searches return the wrong users without an error.

   When the request changes nothing, answer from what you read, and stop.

4. Pick the tool by the kind of change:

   * To add an object, use a `create` tool. To register a user for an
     Application, use `registerWithId`.
   * To change a field, use a `patch` tool, and send only what changes. When
     the change touches an array, follow "Patch Rules" below, because some
     patches replace the array.
   * To make a change that a patch can't, such as clearing a field, use an
     `update` tool. An update replaces the whole object, and erases data that
     you can't see in the object. Before you send one, read
     [update.md](update.md).
   * To change a Registration, such as a user's roles, or an IP access control
     list, read [update.md](update.md) first. Even the `patch` tools for these
     objects replace the whole object.
   * To delete an object, use a `delete` tool. A tool with a `hardDelete`
     parameter, such as `deleteUserWithId`, deactivates the object unless
     `hardDelete` is `true`. A tool without the parameter deletes
     permanently, and `deleteTenantWithId` also deletes the Tenant's
     Applications and Users.

     Before you use `deleteUserBulk`, read [users.md](users.md), because the
     tool can delete users of every Tenant.

   When the tool isn't available, the connection leaves out its group. Follow
   "Change the Connection" in [setup.md](setup.md), and stop.

5. Check every field of the request against the tool's input schema. The
   server drops a field that the schema lacks, at any depth, and still reports
   success. Put the body inside `requestBody`, because the server sends an
   empty request without it.

   The tools that create, patch, and update an Identity Provider are an
   exception. They pass on every field, including `enabled`, which their
   schemas lack. Rely on the check in step 7.

   The server also can't send the following values:

   * Text, numbers, booleans, and arrays as the values in a `data` field. The
     server accepts only objects.
   * The entries of some maps: the `headers` of a Webhook, the
     `countryMinimumAgeForSelfConsent` of a Consent, and every localized map,
     such as `localizedSubjects` and `localizedMessages`. The server sends an
     empty map, and still reports success.
   * Time zones, such as the `timezone` of a User or a Registration, and the
     `reportTimezone` of the System Configuration.

   When the change needs one of these values, or a field that the schema lacks
   in any other tool than the Identity Provider tools, follow
   [unsupported.md](unsupported.md) instead of sending the change.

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

   The request itself is never approval for a change in this list, even when
   the request says "permanently delete". The user approves after seeing the
   instance and the objects that you found.

   A run where you can't ask the user, such as a non-interactive run, is
   read-only until the user approves the plan in the same conversation. Call
   only the retrieve and search tools, and `deleteUserBulk` with
   `requestBody.dryRun` set to `true`. The finished result of a read-only run
   is the plan: the instance, each object, and the old and new values.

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

## Patch Rules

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
  change an object that is already in the array, use an `update` tool, as in
  step 4.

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
