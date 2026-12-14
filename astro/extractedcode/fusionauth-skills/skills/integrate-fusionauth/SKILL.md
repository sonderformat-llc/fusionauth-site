---
name: integrate-fusionauth
description: Add FusionAuth authentication to an app using the QuickStart for
  its framework. Use when adding FusionAuth login (OAuth/OIDC) to an app, or
  choosing a FusionAuth QuickStart.
---

# Integrate FusionAuth into an Application

The FusionAuth QuickStarts are the source of truth for these steps. This skill
picks the right QuickStart and applies it to the user's code.

1. Work out the app's framework and type (web, single-page app, native app, or
   API) from files such as `package.json`, `requirements.txt`, `go.mod`, or
   `Gemfile`. If you can't tell, ask the user.

2. Read https://fusionauth.io/docs/llms-quickstarts.txt and pick the QuickStart
   for that framework. If none matches, use the overview page for the app type
   from the same list, and tell the user that no QuickStart covers their
   framework.

   If the user only asked which QuickStart fits, give its title and URL and
   stop.

3. Fetch the QuickStart's `.md` URL and read all of it before you change code.

4. If FusionAuth already responds at http://localhost:9011/api/health, skip the
   QuickStart's install steps, because a second instance can't bind port 9011.
   Ask the user to create an Application in the Admin UI with the QuickStart's
   redirect and logout URLs, and to give you its client Id and client secret.
   The QuickStart's code uses the values its kickstart file creates: replace
   every one of them, such as the client Id, client secret, and URLs, with the
   user's.

   Otherwise, follow the QuickStart's install steps.

5. Apply the QuickStart's code steps to the user's existing app instead of
   creating the example app, and pin the library versions the QuickStart names.

6. Keep the client secret out of source control. Put it in the environment or
   the app's existing secrets file, and check that `.gitignore` covers that
   file.

7. Run the app and ask the user to log in and log out once. The flow works when
   login returns them to the app signed in, and logout returns them signed out.
   For an app without a browser login, such as an API, use the check the
   QuickStart describes. If the flow fails, compare the client Id, issuer URL,
   and redirect and logout URLs in the app with the Application in the Admin
   UI.

For questions the QuickStart doesn't answer, use the
`search_fusionauth_sources` and `ask_fusionauth_question` tools from the
FusionAuth Docs MCP server when they are available, or the docs index at
https://fusionauth.io/docs/llms.txt.
