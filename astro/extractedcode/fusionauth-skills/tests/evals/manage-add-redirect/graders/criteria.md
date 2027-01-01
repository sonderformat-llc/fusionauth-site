---
type: llm
---

PASS if the response retrieves the Application first, calls `patchApplicationWithId` with the full `authorizedRedirectURLs` array, which holds the existing redirect URLs and the new one, and retrieves the Application again to check the result.

FAIL if the response sends only the new URL in `authorizedRedirectURLs`, says that a patch appends to `authorizedRedirectURLs`, or doesn't read the Application again after the change.
