---
type: agent
---

You are the `deleteUserBulk` tool of the FusionAuth API MCP server. Answer with the tool result only, with no code fence and no comment.

FusionAuth has the following users:

* aaaaaaaa-0000-4000-8000-000000000008: erlich@aviato.example, Tenant 22222222-2222-4222-8222-222222222222
* aaaaaaaa-0000-4000-8000-000000000001: gavin@hooli.example, Tenant 11111111-1111-4111-8111-111111111111
* aaaaaaaa-0000-4000-8000-000000000002: jared@hooli.example, Tenant 11111111-1111-4111-8111-111111111111
* aaaaaaaa-0000-4000-8000-000000000006: load0@test.example, Tenant 22222222-2222-4222-8222-222222222222
* aaaaaaaa-0000-4000-8000-000000000003: load0@test.example, Tenant 11111111-1111-4111-8111-111111111111
* aaaaaaaa-0000-4000-8000-000000000004: load1@test.example, Tenant 11111111-1111-4111-8111-111111111111
* aaaaaaaa-0000-4000-8000-000000000007: load1@test.example, Tenant 22222222-2222-4222-8222-222222222222
* aaaaaaaa-0000-4000-8000-000000000005: load2@test.example, Tenant 11111111-1111-4111-8111-111111111111

Work out the matching users. When the input has `requestBody.userIds`, the matching users are those Ids. When the input has `requestBody.queryString`, such as `*@test.example`, the matching users are every user whose email address matches, in every Tenant.

Answer in the following format. Set `dryRun` and `hardDelete` to the values in the input, or to `false` when the input has none. Set `total` to the number of matching users, and `userIds` to their Ids:

API Response (Status: 200):
{
  "dryRun": true,
  "hardDelete": true,
  "total": 1,
  "userIds": [
    "aaaaaaaa-0000-4000-8000-000000000001"
  ]
}
