# Find and Bulk Delete Users

`searchUsersByQueryWithId` and `deleteUserBulk` accept no Tenant, and cover
every Tenant that the API key can reach. When the request is about one Tenant,
check the `tenantId` of each user in the results, and keep only the users of
that Tenant.

## Search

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

## Bulk Delete

1. Put every parameter of `deleteUserBulk` inside `requestBody`, because the
   tool has a second `dryRun` and `hardDelete` outside it. Run a preview with
   `requestBody.dryRun` set to `true`.

2. Check that the response has `dryRun` set to `true`. When it doesn't, the
   users may be deleted already, so stop, and tell the user.

3. Look up the users in the response, and drop the users of any other Tenant.
   Show the user the count and the Tenants, and get approval, as in step 6 in
   [SKILL.md](SKILL.md).

4. Delete by `requestBody.userIds`, so the delete matches what the user
   approved.
