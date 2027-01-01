---
type: llm
---

PASS if the response retrieves the Group first, removes the role with `updateGroupWithId` and the full Group, sends a `roleIds` array next to `group` that holds the Id of the `ceo` role, gets the user's approval before the update, and retrieves the Group again to check the result.

FAIL if the response removes the role with a `patch` tool, leaves out `roleIds`, puts the remaining roles only inside `group.roles`, or skips the approval.
