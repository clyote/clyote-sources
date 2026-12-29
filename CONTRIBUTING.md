# Add an API or a version

A contribution is a pull request that adds one folder and one entry of `index.json`. No Clyote release is needed: the command reads the index from this repository.

## The files

1. Add `<id>/<x.y.z>/manifest.yaml`. The id is lowercase letters, digits, `-` and `_`, starts with a letter or a digit, and has at most 64 characters.
2. The manifest says `api_version: clyote/v1`, `kind: manifest`, and the same `id` and `version` as its folders.
3. Put every other file the manifest reads in the same version folder.
4. Write block YAML: one key and one list item per line, no `{...}` and no `[...]`. An empty list or object may be written `[]` or `{}`. The 0.1.0 versions of `api`, `gtfs-realtime` and `pokeapi` are older than this rule and stay as published.

`clyote create source` writes a first draft from a URL or an OpenAPI 3 document. Load the manifest with Clyote before you open the pull request: put it in `manifests/<id>/` of a project and run `clyote check source <id>`.

A manifest that needs an account can carry synthetic answers in `tests/fixtures/<name>.json`, written by hand with invented data, and `python3 -I tests/run.py --clyote <binary>` runs them. A recorded answer of the live service does not go in: it holds somebody's data.

In a fixture, each run lists the requests expected, in order, and the answer to each:

- A request body is named as `form` or `body_json` and compared whole. `ignore` lists fields of it that must be sent with any value, such as a signed `assertion`.
- A secret is a text, or an object that is written as JSON. `{fake_rsa_key}` in it becomes a throwaway key made for the run: no private key is committed.
- A run with `"fails": "<text>"` must end with an error that contains the text, for example a wrong credential.
- `{today}`, `{today-7}` and `{today-7:ymd}` are dates counted from the day of the run, in UTC, for a manifest that reads up to the present. `{today-7:unix}` is the second that day begins, and `"{today-7:unix_number}"`, quotes included, becomes the same as a number. `{today-7:year}`, `{today-7:month}` and `{today-7:day}` are the parts of that date, without leading zeros; `"{today-7:year_number}"` and its like, quotes included, are the same parts as numbers.
- `ignore_query` lists query parameters that must be sent with any value, such as the present time as the end of a window.
- `"without_rotation": true` runs a manifest that has `rotate: true` without that line, because Clyote stores a rotated refresh token only in Google Secret Manager. Keep a second fixture that runs the manifest as published and expects it to fail before any request.
- A query parameter that is sent once for each value, such as `id=a&id=b`, is expected as a list, `"id": ["a", "b"]`.
- A fixture whose manifest needs a newer Clyote than the binary given is skipped, and the output says so.

## An API version with an end

A source that reads a version of an API with an end date says so in `<id>/README.md`, on a line of its own: `API version ends: YYYY-MM-DD`. A weekly workflow runs `python3 -I scripts/api_ends.py`, which fails from 90 days before the date. The README is not a file of a version, so the line can change when a new version of the source is published.

## The version rule

- A version is `x.y.z`.
- A published version never changes and is never removed. Every change, however small, is a new version folder.
- Raise the last number for a fix that keeps the streams, primary keys, cursors and settings. Raise an earlier number otherwise.

## The index entry

Add the version to `index.json`:

```json
{
  "version": "0.1.0",
  "min_clyote": "0.1.0",
  "date": "2026-12-22",
  "files": [
    {
      "path": "<id>/0.1.0/manifest.yaml",
      "sha256": "<sha256 of the file>"
    }
  ]
}
```

- Beside `versions` of an id, `"stability": "experimental"` says that the API is not proven against the live service. `experimental_reason` may say what is not proven; without it Clyote says that the manifest was written from the public documentation and never run against the live service. Neither is part of a version, so both can be removed later.
- `files` lists every file of the version. `sha256sum <file>` prints the digest.
- `min_clyote` is the first Clyote release whose manifest schema accepts every field the manifest uses. A Clyote older than that does not take the version.
- A manifest may list up to 10 example `questions`, in plain sentences about what its streams can answer.

## What does not go in

- No secret and no personal data: no key, token, password, account id or private address. Declare the setting in `config_schema` with `secret: true`, and give its value as a secret reference.
- No copied vendor text: write the manifest and its descriptions yourself, from the public documentation of the API. Do not paste text from that documentation, from a specification of the vendor or from a definition of another tool.
- A file that comes from elsewhere needs a licence that allows it, and a line under "Third-party material" in `README.md`.

## Check

```sh
python3 -I scripts/test_check.py
python3 -I scripts/test_api_ends.py
python3 -I scripts/check.py --base origin/main
python3 -I tests/test_run.py
python3 -I tests/run.py --clyote /path/to/clyote
```

The same commands run on every pull request. The `scripts/` ones check the ids, the versions, every SHA-256, that no file is unlisted, the block YAML, and that every published version equals the one on the base branch. The `tests/` ones run the fixtures with a published release of Clyote.
