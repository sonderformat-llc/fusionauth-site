# Replace a Whole Object

The `update` tools, `patchRegistrationWithId`, and
`patchIPAccessControlListWithId` replace the whole object. FusionAuth erases
whatever the request leaves out, and still reports success. Build the request
with the following steps, and then continue with step 5 in
[SKILL.md](SKILL.md).

1. Start from the full object that you read, and apply the change. For
   example, a Registration patch with only `roles` erases the `username` and
   the `data` of the Registration. A patch with only the new role also erases
   the user's other roles. Read the object with `retrieveRegistrationWithId`,
   and send every field that the response shows. To clear a field, leave the
   field out, because the server rejects `null`.

2. Look for fields that the request can't keep:

   * Fields that the tool's input schema lacks. The Identity Provider tools
     pass on every field, so skip this check for them.
   * Fields that the API hides when you read the object, such as the secret of
     an `authenticator` method in a User's `twoFactor.methods`.
   * Fields that hold a value the server can't send, such as the `headers` of
     a Webhook. For the list, see step 5 in [SKILL.md](SKILL.md).

   When the object has such a field, the update erases it. Follow
   [unsupported.md](unsupported.md) instead of sending the update.

   The `identities` of a User are an exception. Leave `identities` out,
   because the server rejects the list, and FusionAuth keeps the identities
   that match `email`, `phoneNumber`, and `username`.

3. For a Tenant or a Group, add the data that the object doesn't show:

   * `updateTenantWithId` unlinks the Tenant from every Webhook that
     `webhookIds`, next to `tenant`, leaves out. Before the update, call
     `retrieveWebhook`, and fill `webhookIds` with the Id of each Webhook that
     has `global` set to `false` and the Tenant in `tenantIds`. When you can't
     read the Webhooks, stop, and tell the user that the key needs `GET` on
     `/api/webhook`. After the update, read the Webhooks again, and check that
     each one still lists the Tenant.
   * `updateGroupWithId` reads the Group's roles from `roleIds`, next to
     `group`. Fill `roleIds` with every role Id in `group.roles` that the
     Group keeps.
   * `updateGroupMembersWithId` replaces the whole membership of the Group,
     although its description says "Creates a member in a group." To add a
     member, use `createGroupMembersWithId`. To change a member, send every
     member of the Group, from all pages of `searchGroupMembersWithId`.
