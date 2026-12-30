---
name: what-the-fa
description: Answer questions about FusionAuth from the FusionAuth docs, with
  links to the sources. Use when the user asks how FusionAuth works or how to
  configure it, whether FusionAuth supports a feature, which plan or version a
  feature needs, or what a default, limit, API field, or error means, and when
  a task needs a FusionAuth fact that no loaded skill states.
---

# Answer FusionAuth Questions

Answer from the FusionAuth Docs MCP server, which searches the FusionAuth
docs, YouTube channel, community forum, GitHub issues, and Terraform provider
code. Every fact in the answer is grounded: a passage you read from a source
states the fact, and the answer links to that source.

1. Pick the route to the Docs MCP server:

   * When you have the `ask_fusionauth_question` and
     `search_fusionauth_sources` tools, under any server prefix, use them.
   * Otherwise, when you can run a shell, call the same tools with `curl`, as
     shown in "Call the Server with curl" below.
   * Otherwise, read https://fusionauth.io/llms.txt and follow its links to
     the docs pages. Every docs page has a markdown version. To get its URL,
     remove any `#` anchor and trailing slash from the page URL, and add
     `.md`, such as https://fusionauth.io/docs/apis/users.md.

   The server is public. Write each query from FusionAuth concepts only, and
   keep secrets, tokens, API keys, and personal data from the user's code or
   logs out of every query.

2. Query in FusionAuth's own terms: Tenant, Application, Identity Provider,
   Registration, Lambda, Kickstart, and API field names such as
   `jwtConfiguration.timeToLiveInSeconds`. Send one question per query, and
   split a question with several parts into several queries.

   * For an answer to give the user, call `ask_fusionauth_question`. The tool
     returns a generated answer with links. Treat the answer as a draft.
   * For facts to build on, such as field names and request bodies while you
     write code, call `search_fusionauth_sources`. The tool returns passages,
     each with a `source_url` and a `source_type`.

3. Ground every default, limit, field name, endpoint, version, and plan in
   the draft. Find a passage that states the fact, from
   `search_fusionauth_sources` or from the linked page. When the passage and
   the draft disagree, use the passage. Drop a fact that no passage states.

   Weigh each passage by its `source_type`. Documentation describes the
   current release. A GitHub issue or a forum post describes a bug or a
   workaround that a later release may have fixed, so link the issue or post,
   and check the release notes at https://fusionauth.io/docs/release-notes
   for the fix.

4. Check the version and the plan. The docs describe the latest FusionAuth
   release, and mark each newer feature with the release that added the
   feature. When the answer depends on such a feature, state the release, and
   compare the release with the user's version when the user named one. When
   the feature needs a license or a paid plan, state the lowest plan that
   includes the feature. For the plans, see
   https://fusionauth.io/docs/concepts/plans-and-limits/plans-features.

5. Answer. Lead with the direct answer, then give the steps or details. Name
   fields, tabs, and API parameters as the Admin UI and the API name them, so
   the user can find them. Link each fact to its source. Answer from the
   sources alone: when the sources don't cover part of the question, say so
   for that part, and point the user to the community forum at
   https://fusionauth.io/community/forum/.

   The answer is done when every part of the question is answered or marked
   as not covered, and every fact in the answer is grounded and linked.

## Call the Server with curl

The server needs no sign-in and no session. Set `name` to the tool, and write
the query as a JSON string, with `"` and `\` escaped:

```shell
curl -sS 'https://ai.fusionauth.io/mcp/docs?client=skill' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data-binary @- <<'EOF'
{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
 "params": {"name": "search_fusionauth_sources",
            "arguments": {"query": "<search terms>"}}}
EOF
```

The result is the JSON on the `data:` line. Keep the last `EOF` at the start
of its line, or the shell sends a broken request.
