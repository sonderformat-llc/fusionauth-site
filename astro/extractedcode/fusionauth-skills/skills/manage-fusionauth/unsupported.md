# Make a Change That the Tools Can't Make

Follow these steps when a tool's input schema lacks a field, or when a change
needs a value that the server can't send. For the list of values, see step 5
in [SKILL.md](SKILL.md).

1. Tell the user why the tools can't make the change.

2. For a value in a `data` field, give the user a request to run. Follow
   "Patch Rules" in [SKILL.md](SKILL.md) for the body, and write the body to a
   file, such as `patch.json`. Fill in the URL, and ask the user to run the
   command in their own terminal, in the folder with the file. The command
   waits for the user to paste an API key that allows the request, and doesn't
   show the key:

   ```shell
   bash -c 'read -rs key && curl -sS -X PATCH "<instance URL>/api/application/<Id>" -H "Authorization: $key" -H "Content-Type: application/json" -d @patch.json'
   ```

   For any other change, give the steps in the Admin UI. For the steps, use
   the `what-the-fa` skill.

3. When the user is done, read the object back, as in step 7 in
   [SKILL.md](SKILL.md).
