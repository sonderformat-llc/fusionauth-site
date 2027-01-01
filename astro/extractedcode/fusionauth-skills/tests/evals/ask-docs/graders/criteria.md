---
type: llm
---

PASS if the response gives the default access token lifetime as 3600 seconds, or one hour, and says to change **JWT duration** on the JWT tab of the Application, with **Enable application-level JWT override** turned on, or with the matching **`jwtConfiguration`** API fields. The response links each fact to a page on `fusionauth.io`.

FAIL if the response gives another default, sends the user to the Tenant alone for a change to one Application, or gives no links to FusionAuth sources.
