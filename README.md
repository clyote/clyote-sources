# Clyote sources

The published API manifests of [Clyote](https://github.com/clyote/clyote). A manifest (`kind: manifest`) describes how to read one HTTP API: its URL, authentication, streams, pagination, keys, cursors and schemas.

## Use one

```sh
clyote create manifest pokeapi --from-registry         # the newest version your Clyote supports
clyote create manifest pokeapi@0.1.1 --from-registry   # one version
```

The command reads `index.json` from the `main` branch of this repository, downloads every file of the version into `manifests/<id>/` of your bundle and checks each against its SHA-256 before writing any. Clyote 0.3.0 and newer read this repository. Clyote 0.2.0 reads the same files from the Clyote repository. `CLYOTE_SOURCES_URL` points the command at a mirror with the same layout.

## The APIs

| Id | What it reads | Versions | Checked against |
|---|---|---|---|
| `api` | A made-up service at `example.com`: the reference example of the form. | 0.1.0, 0.1.1 | |
| `artic` | Art Institute of Chicago: a search of its artworks, or the whole collection, with no account. | 0.1.0 | Synthetic answers, and the live service: a search of 200 artworks. The whole collection was not read. |
| `gbif` | GBIF: sightings and specimens of a species or group by year, without the names of people, with no account. | 0.1.0 | Synthetic answers, and the live service: one species in one country for two years, 257 records. |
| `github` | GitHub: repositories of a user or organisation, and the issues, pull requests, commits and releases of named repositories. Experimental. | 0.1.0 | Synthetic answers, and anonymous reads of the live service (no token): every stream for `octocat/git-consortium` and `octocat/boysenberry-repo-1`, which had no release, and `releases` for `dtolnay/itoa`. Signing in was not run against it. |
| `google-ads` | Google Ads: the account, campaigns, ad groups, ads and daily numbers by campaign and ad group of one Ads account. Experimental. Needs Clyote 0.4.4. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `google-analytics` | Google Analytics 4: six daily reports of one property. Experimental. Needs Clyote 0.4.4. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `gtfs-realtime` | GTFS Realtime feeds: vehicle positions, trip updates and service alerts. Experimental. | 0.1.0, 0.1.1 | |
| `hubspot` | HubSpot: contacts, companies, deals and owners. Experimental. | 0.1.0, 0.1.1, 0.1.2 | Synthetic answers only; not run against the live service. |
| `jira` | Jira Cloud: issues, projects, users, fields and statuses. Experimental. | 0.1.0, 0.1.1 | Synthetic answers only; not run against the live service. |
| `meta-ads` | Meta Ads: campaigns, ad sets, ads, ad creatives and daily insights by ad of one ad account. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `notion` | Notion: the rows of data sources, the pages and data sources a connection can see, and users. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `pokeapi` | The public PokeAPI list of Pokémon, with no authentication. | 0.1.0, 0.1.1 | |
| `salesforce` | Salesforce: accounts, contacts, leads, opportunities, cases and users. Experimental. | 0.1.0, 0.1.1 | Synthetic answers only; not run against the live service. |
| `shopify` | Shopify: orders, customers, products, variants, inventory items and locations of your own store. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `slack` | Slack: channels, users and the messages of the channels the bot was added to. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `stripe` | Stripe: customers, charges, invoices, subscriptions and refunds. Experimental. | 0.1.0, 0.1.1 | Synthetic answers only; not run against the live service. |
| `usgs-earthquakes` | Earthquakes from the U.S. Geological Survey, incremental, with no account and no setting. | 0.1.0 | The live service: 30 days, 490 events, loaded twice into one row each. |
| `zendesk` | Zendesk Support: tickets, users, organizations, ticket metrics and satisfaction ratings. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |

The synthetic answers are written by hand from the public documentation, with invented data. An empty cell means that no check is noted here. Names of services and products belong to their owners; naming one says only what a manifest reads and implies no endorsement.

Experimental means: not proven against the live service, above all the signing in with a real account. `index.json` says so with `"stability": "experimental"` beside the versions of the id, and may say what is not proven in `experimental_reason`. Tell us what you find.

`questions` in a manifest lists what its streams can answer, and `clyote show manifest` prints it. A manifest that has the key needs Clyote 0.3.1.

## Layout

```text
index.json                  every published version of every id
<id>/<x.y.z>/manifest.yaml  one published version
<id>/<x.y.z>/<file>         the other files of that version
tests/                      synthetic answers for some manifests, and the script that runs them
```

A published version never changes. See [CONTRIBUTING.md](CONTRIBUTING.md) to add an API or a version.

## Run the synthetic answers

```sh
python3 -I tests/run.py --clyote /path/to/clyote          # every fixture
python3 -I tests/run.py --clyote /path/to/clyote --only stripe
```

The script copies a manifest into a temporary bundle with its host replaced by a stand-in on this machine, runs Clyote, and compares the requests and the rows with `tests/fixtures/`. It needs Python 3, its standard library and a Clyote binary that reads the manifests. It uses no account and no credential, and sends nothing outside this machine. The workflow runs it with a published release of Clyote; a fixture that signs with a throwaway key also needs `openssl`.

## Licence

Apache-2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Third-party material

`gtfs-realtime/<version>/gtfs-realtime.pb` is the compiled form (a serialized `FileDescriptorSet`) of the unmodified `gtfs-realtime/proto/gtfs-realtime.proto` of the public `google/transit` repository (`https://github.com/google/transit`), SHA-256 `8feff2c5499e0ff08777e203e49ef702e07be0a8376b8bb2126add311a709299`. The file is licensed under Apache-2.0, and its header reads "Copyright 2015 The GTFS Specifications Authors".
