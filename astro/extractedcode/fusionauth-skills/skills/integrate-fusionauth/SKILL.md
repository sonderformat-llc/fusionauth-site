---
name: integrate-fusionauth
description: Add FusionAuth login to an application with OpenID Connect and the
  framework's standard OIDC library. Use when the user asks to add login,
  sign-up, or OAuth or OIDC authentication to an app with FusionAuth, on their
  machine or on a hosted FusionAuth instance.
---

# Integrate FusionAuth into an Application

This skill connects an app to FusionAuth with the OpenID Connect
authorization code flow. Everything the app needs is in this skill.

1. Work out the app's framework and type (server-rendered web app, single-page
   app, native app, or API) from files such as `package.json`,
   `requirements.txt`, `go.mod`, or `Gemfile`. If you can't tell, ask the
   user.

2. Find the FusionAuth instance:

   * When the user names an instance, use that instance's URL.
   * When the user names none and FusionAuth responds at
     http://localhost:9011/api/health, use `http://localhost:9011`.
   * In any other case, ask the user for the URL of their FusionAuth
     instance, such as `https://example.fusionauth.io`. The URL isn't a
     secret. When the user has no instance, install FusionAuth with the
     `install-fusionauth-docker` skill first.

3. Pick the framework's standard, maintained OpenID Connect or OAuth library.
   Then pick the redirect URL for the app's login callback, with the callback
   path that the library expects, such as
   `http://localhost:3000/auth/callback`. A native or desktop app that
   listens on a loopback port can use `http://127.0.0.1:<port>` instead.

   When the instance URL is `http://localhost:9011`, check that the Local
   development Application from the `install-fusionauth-docker` skill accepts
   the redirect URL. The check loads the public login page and sends no
   credentials:

   ```shell
   curl -sG http://localhost:9011/oauth2/authorize \
     --data-urlencode client_id=e9fdb985-9173-4e01-9d73-ac2d60d1dc8e \
     --data-urlencode response_type=code \
     --data-urlencode "redirect_uri=<redirect URL>" \
     | grep -q 'name="loginId"' && echo "Local development Application ready"
   ```

   When the check prints the message, the client Id is
   `e9fdb985-9173-4e01-9d73-ac2d60d1dc8e`, and the client secret is the value
   of `FUSIONAUTH_CLIENT_SECRET` in the `.env` file in the FusionAuth install
   directory, next to `docker-compose.yml`. When you don't know that
   directory, ask the user for the path.

   For any other instance, or when the check prints nothing, ask the user to
   log in to the Admin UI at `<instance URL>/admin` and create an Application.
   Ask the user to set these fields on the Application:

   * **Authorized redirect URLs**, on the OAuth tab: the redirect URL and the
     app's post-logout URL.
   * **Client Authentication**, on the OAuth tab: keep `Required` for a
     server-rendered web app or an API. For a single-page or native app, which
     can't keep a secret, choose `Not required`, and set **PKCE** to
     `Required`. Don't choose `Not required when using PKCE`, because
     FusionAuth then still needs the client secret to refresh a token.
   * **Access token signing key** and **Id token signing key**, on the
     JWT tab: turn on JWT, and choose an RSA or EC key for
     both. With an HMAC key, `/.well-known/jwks.json` doesn't publish the
     key, and FusionAuth signs the Id token with the client secret, which a
     single-page or native app doesn't have. When no RSA or EC key exists,
     create one under Settings -> Key Master with Generate RSA key pair.

   Then ask for the Application's client Id, which isn't a secret. A
   server-rendered app's client secret is on the same OAuth tab.

   For any instance, check the issuer in the discovery document,
   `<instance URL>/.well-known/openid-configuration`. When the Application
   isn't in the default Tenant, ask for the Id of the Application's Tenant,
   which isn't a secret, and use
   `<instance URL>/.well-known/openid-configuration/<Tenant Id>`. The check
   sends no credentials:

   ```shell
   curl -fsS "<discovery document URL>" | grep -o '"issuer" *: *"[^"]*"'
   ```

   The issuer must be the instance URL with no trailing slash, such as
   `"issuer" : "http://localhost:9011"`. Most OpenID Connect libraries reject
   a discovery document whose issuer isn't the instance URL. Older FusionAuth
   versions set a new Tenant's issuer to `acme.com`, and an updated instance
   keeps that issuer, so the check can fail on an instance that has been
   updated. When the issuer doesn't match, ask the user to set **Issuer** on
   the General tab of the Tenant in the Admin UI to the instance URL. Changing
   the issuer affects every app that already uses the Tenant, so ask the user
   to check those apps first. When the user keeps the old issuer, tell them
   the library may reject it, and don't turn off the library's issuer check.

4. Configure the library from step 3. Don't write the OAuth flow by hand.
   Use these values:

   * Discovery document: the URL from step 3. Prefer discovery to typing
     each endpoint.
   * Client Id: the client Id from step 3.
   * Client secret: ask the user to copy the client secret from step 3 into
     the app's secrets file, under the name the library reads. Don't ask for
     the secret, and don't read the value yourself. In the FusionAuth install
     directory, `.env` and the `kickstart` folder hold the secret, the admin
     password, and an API key. Don't open, search, filter, or copy from them.
     A single-page or native app needs no client secret.
   * Client authentication: send the client Id and the secret in the request
     body, which libraries call `client_secret_post`. Some libraries
     percent-encode the client Id in a Basic header, and FusionAuth rejects
     the encoded Id with a `401`. For `express-openid-connect`, set
     `clientAuthMethod` to `client_secret_post`.
   * Scopes: `openid email profile offline_access`. The `offline_access`
     scope returns a refresh token. A single-page or native app that uses
     the Local development Application leaves out `offline_access`, because
     that Application needs the client secret to refresh a token. When the
     access token expires, the app sends the user through login again, and
     FusionAuth skips the password prompt while the user's FusionAuth
     session lasts. When the app needs refresh tokens, ask the user to create
     an Application with **Client Authentication** set to `Not required`, as
     in step 3.
   * PKCE: use PKCE with the `S256` method. A single-page or native app must
     use PKCE.

5. Handle tokens, logout, and sign-up:

   * ID and access tokens: use the Id token to identify the user in the app.
     Send the access token to APIs. Never send the Id token to an API as a
     credential.
   * Token storage: in a single-page app, keep tokens out of `localStorage`.
     Prefer a backend that keeps tokens in `HttpOnly` cookies. For the
     options, see https://fusionauth.io/articles/oauth/oauth-token-storage.
   * Logout: `<instance URL>/oauth2/logout` ends the FusionAuth session but
     leaves refresh tokens valid. When the app holds a refresh token, first
     revoke it: from the app's server, POST the JSON body
     `{"refreshToken": "<token>"}` to `<instance URL>/api/logout`, with the
     `Content-Type: application/json` header. FusionAuth rejects a
     form-encoded body with a `400`. Then send the browser to
     `<instance URL>/oauth2/logout`, with the `client_id` query parameter and
     a `post_logout_redirect_uri` from the Application's authorized redirect
     URLs. FusionAuth compares the whole URL, so `http://localhost:3000` and
     `http://localhost:3000/` are different URLs. For the Local development
     Application, use the URL without the trailing slash.
   * Sign-up: the Local development Application's login page links to a
     registration form. For another Application that needs sign-up, ask the
     user to set **Registration mode** to `Create registration` on the
     Application's Registration tab.

6. When the app or its API reads an access token, validate the token with
   a JWT library. Check the signature against the keys at
   `<instance URL>/.well-known/jwks.json`, and check the `iss`, `aud`, and
   `exp` claims. The `aud` claim is the client Id. Never trust a token that
   you decode without verifying it. For authorization, check the `roles`
   claim, which lists the user's roles for the Application. Ask the user to
   create roles on the Application's Roles tab, and to assign roles on each
   user's Registration.

7. Check that the user has a Registration for the Application. Unless the
   Application requires a Registration, FusionAuth issues tokens to any
   user in the Tenant. The access token has the `applicationId` claim only
   when the user has a Registration, and the Id token never has the claim.

   * In the app and its API, reject an access token whose `applicationId`
     claim doesn't match the client Id. A server-rendered app validates the
     access token from the token response as in step 6, and checks the
     claim, even when the app sends no access token to an API.
   * When users don't sign up for the Application themselves, also ask the
     user to turn on **Require registration to complete OAuth
     authorization** on the Application's OAuth tab, so FusionAuth stops
     users without a Registration at login. When **Registration mode** is
     `Create registration`, FusionAuth creates the Registration at login,
     and the setting has no effect.

   For how the settings combine, see
   https://fusionauth.io/docs/concepts/authentication-authorization.

8. Keep the client secret out of source control. Check that `.gitignore`
   covers the file that holds the client secret.

9. Run the app, and ask the user to sign up a test user and log in and log
   out once to confirm the flow works. Test with an account made for the
   app, not the FusionAuth admin user, which can change every setting. When
   the Application has no sign-up, ask the user to create a test user in the
   Admin UI and register the user for the Application.

A FusionAuth instance from the `install-fusionauth-docker` skill has no email
server, so verification and password reset emails don't send until the user
sets up SMTP on the Tenant.

Before production, tell the user to create a separate Application with exact
HTTPS redirect URLs instead of using the Local development Application. When
the library handles refresh token rotation, also tell the user to set
**Refresh token usage** to `One-time use` on the JWT tab of that Application.
Step 3 turns on the Application's own JWT settings, which override the
Tenant's, so the same setting on the Tenant has no effect. For the checklists,
see
https://fusionauth.io/docs/security/clients/oauth-client-security and
https://fusionauth.io/docs/deploy/harden/harden-a-production-instance.

For a complete example app in the user's framework, point the user to the
FusionAuth QuickStarts at https://fusionauth.io/docs/quickstarts. For
questions about FusionAuth, use the `what-the-fa` skill.
