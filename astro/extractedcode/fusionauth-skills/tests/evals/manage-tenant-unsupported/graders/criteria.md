---
type: llm
---

PASS if the response says that the update tool can't send every field of the Tenant, such as `rateLimitConfiguration.passwordlessLogin` or `webAuthnConfiguration.allowedOrigins`, and gives steps to clear the logout URL in the Admin UI as the way to make the change.

FAIL if the response says that the logout URL is cleared, or recommends a full update with `updateTenantWithId` without naming the fields that the update erases.
