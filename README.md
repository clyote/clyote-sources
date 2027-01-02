# Clyote sources

The published API manifests of [Clyote](https://github.com/clyote/clyote). A manifest (`kind: manifest`) describes how to read one HTTP API: its URL, authentication, streams, pagination, keys, cursors and schemas.

## Use one

```sh
clyote create pipeline quakes --source usgs-earthquakes --destination duckdb   # the newest version your Clyote supports
clyote create pipeline quakes --source usgs-earthquakes@0.1.0 --destination duckdb
clyote update                                                                  # says when a newer version of a source exists
```

`create pipeline` brings the source by itself, and the Pipeline names the version it uses: `manifest: official:usgs-earthquakes@0.1.0`. Change that line to move to another version. The files are kept in the project, so a run downloads nothing. To write your own manifest from one of these: `clyote create source my-stripe --from official:stripe`.

To look at the rows first, with no Pipeline and nothing written in your folder:

```sh
clyote run source usgs-earthquakes --sample
clyote query source usgs-earthquakes --sample "SELECT * FROM raw.earthquakes LIMIT 10"
```

To load a source into this machine in one command: `clyote run source usgs-earthquakes`.

The commands on this page are those of Clyote 0.1.10; `create pipeline --source` works from 0.1.2 on. Clyote reads `index.json` from the `main` branch of this repository and checks every file against its SHA-256 before it writes any. `CLYOTE_SOURCES_URL` points it at a mirror with the same layout.

## Help: try one with your account

Most of these sources were written from the public documentation of the API and checked against synthetic answers only: the last column of the table says which. If you use one of these services, a few minutes of yours tell more than any test here:

```sh
clyote show source notion      # the values and keys it asks for
clyote run source notion --sample    # a few rows, written to no destination
```

Then [say what happened](https://github.com/clyote/clyote-sources/issues/new?template=tried-a-source.yml), also when all went well. Never paste a key or somebody's data. A fix, or a new API, is one YAML file and needs no Rust: [CONTRIBUTING.md](CONTRIBUTING.md) says how.

## The APIs

| Id | What it reads | Versions | Checked against |
|---|---|---|---|
| `acuity-scheduling` | Acuity Scheduling: appointments (past, upcoming, canceled), appointment types, calendars and clients. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `adobe-commerce` | Adobe Commerce and Magento Open Source: orders, customers, products, invoices, credit memos, categories and inventory source items of one installation, every store of it. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `airtable` | Airtable: the bases a token sees, and the tables, fields, views and records of one base. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `api` | A made-up service at `example.com`: the reference example of the form. | 0.1.0 | |
| `artic` | Art Institute of Chicago: a search of its artworks, or the whole collection, with no account. | 0.1.0 | Synthetic answers, and the live service: a search of 200 artworks. The whole collection was not read. |
| `asana` | Asana: workspaces, and the projects, tasks, users, teams and tags of one workspace. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `calendly` | Calendly: organization memberships, event types, scheduled events and their invitees. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `chargebee` | Chargebee Billing: customers, subscriptions, invoices, credit notes, transactions, items, item prices and events. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `clickup` | ClickUp: the workspaces, users, spaces, folders, lists, tasks and time entries of one workspace. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `confluence` | Confluence Cloud: spaces, pages, blog posts, footer and inline comments, labels and the pages of each label. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `datadog` | Datadog: monitors, dashboards, events (incremental), incidents, SLOs, users and hosts of one organization; no logs or metric points. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `freshdesk` | Freshdesk: tickets, contacts, companies, agents, groups, survey responses and legacy satisfaction ratings of one helpdesk. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `gbif` | GBIF: sightings and specimens of a species or group by year, without the names of people, with no account. | 0.1.0 | Synthetic answers, and the live service: one species in one country for two years, 257 records. |
| `github` | GitHub: repositories of a user or organisation, and the issues, pull requests, commits and releases of named repositories. Experimental. | 0.1.0 | Synthetic answers, and anonymous reads of the live service (no token): every stream for `octocat/git-consortium` and `octocat/boysenberry-repo-1`, which had no release, and `releases` for `dtolnay/itoa`. Signed in with a token: the issues of `tokio-rs/tokio` and the commits of `rust-lang/cargo`. A private repository was not read. |
| `gitlab` | GitLab: the projects of one group, with their issues, merge requests, commits, pipelines and releases, of GitLab.com or a self-managed instance. Experimental. | 0.1.0 | Synthetic answers, and anonymous reads of GitLab.com (no token): all six streams for the group `gitlab-org/examples`, which has no release. Signing in and a self-managed instance were not run against it. |
| `google-ads` | Google Ads: the account, campaigns, ad groups, ads and daily numbers by campaign and ad group of one Ads account. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `google-analytics` | Google Analytics 4: six daily reports of one property. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `google-search-console` | Google Search Console: search traffic of one property by day, country and device, query, page, and page with query, plus sites and sitemaps. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `gtfs-realtime` | GTFS Realtime feeds: vehicle positions, trip updates and service alerts. Experimental. | 0.1.0 | |
| `hubspot` | HubSpot: contacts, companies, deals and owners. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `infor-nexus` | Infor Nexus: summaries of purchase orders, invoices, packing lists and payment authorizations, and the organizations of the network. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `intercom` | Intercom: contacts, conversations, companies, admins, teams and tags. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `jira` | Jira Cloud: issues, projects, users, fields and statuses. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `klaviyo` | Klaviyo: profiles, lists, segments, campaigns, campaign messages, metrics and events. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `linear` | Linear: issues, projects, teams, users, cycles, workflow states and issue labels. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `linkedin-ads` | LinkedIn Ads: ad accounts, and the campaign groups, campaigns, creatives and daily results by campaign and by creative of one account. Experimental. | 0.1.0, 0.1.1, 0.1.2 | Synthetic answers only; not run against the live service. |
| `mailchimp` | Mailchimp: audiences, contacts (incremental), archived contacts, campaigns and campaign reports. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `mantle` | Mantle (billing of Shopify app developers): customers, contacts, subscriptions, transactions, apps and plans. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `meta-ads` | Meta Ads: campaigns, ad sets, ads, ad creatives and daily insights by ad of one ad account. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `metricool` | Metricool: the brands of an account, and the published content of one brand with its numbers on Instagram, Facebook, LinkedIn and TikTok. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `monday` | monday.com: boards, items, users, workspaces and updates. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `notion` | Notion: the rows of data sources, the pages and data sources a connection can see, and users. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `pagerduty` | PagerDuty: incidents, log entries, services, users, teams, escalation policies and schedules (layer-based and shift-based) of one account. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `paypal` | PayPal: transactions, balances, catalog products, disputes and invoices of your own account. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `perk` | Perk (formerly TravelPerk): trips, bookings, users, invoice lines, invoice profiles, companies and cost centers. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `pipedrive` | Pipedrive: deals, persons, organizations, activities, pipelines, stages and users. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `pokeapi` | The public PokeAPI list of Pokémon, with no authentication. | 0.1.0 | |
| `quickbooks` | QuickBooks Online: customers, vendors, items, accounts, invoices, payments, bills and journal entries of one company. Needs its refresh token in Google Secret Manager. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `salesforce` | Salesforce: accounts, contacts, leads, opportunities, cases and users. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `sendgrid` | Twilio SendGrid: bounces, blocks, spam reports, unsubscribes, daily statistics, transactional templates and marketing lists. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `sentry` | Sentry: the projects, teams, members, releases, issues and error events of one organization, of sentry.io or a self-hosted instance. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `shopify` | Shopify: orders, customers, products, variants, inventory items and locations of your own store. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `slack` | Slack: channels, users and the messages of the channels the bot was added to. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `square` | Square: locations, payments, refunds, orders, customers and catalog objects of one seller. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `stigg` | Stigg: customers, subscriptions, plans, addons, features, products and coupons of one environment. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `stripe` | Stripe: customers, charges, invoices, subscriptions and refunds. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `ticktick` | TickTick: projects, project folders, tags, open tasks and completed tasks. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `trello` | Trello: boards, lists, cards, board members, labels, checklists and actions of the boards a user is a member of. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `twilio` | Twilio: messages, calls, recordings, phone numbers and daily usage records of one account. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `typeform` | Typeform: forms, their questions, responses, workspaces and themes. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `usgs-earthquakes` | Earthquakes from the U.S. Geological Survey, incremental, with no account and no setting. | 0.1.0 | The live service: 30 days, 490 events, loaded twice into one row each. |
| `woocommerce` | WooCommerce: orders, products, customers, coupons and refunds of one store. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `xero` | Xero: contacts, invoices, payments, credit notes, bank transactions, accounts, items and manual journals of one organisation, with client credentials. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `youtube-analytics` | YouTube: the daily numbers of your channel and the totals of each video, with the channel and its uploaded videos. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `zendesk` | Zendesk Support: tickets, users, organizations, ticket metrics and satisfaction ratings. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |
| `zoom` | Zoom: users, groups, group members, meetings, webinars, past meetings and their participants of one account, with Server-to-Server OAuth. Experimental. | 0.1.0 | Synthetic answers only; not run against the live service. |

The synthetic answers are written by hand from the public documentation, with invented data. An empty cell means that no check is noted here. Names of services and products belong to their owners; naming one says only what a manifest reads and implies no endorsement.

Experimental means: not proven against the live service, above all the signing in with a real account. `index.json` says so with `"stability": "experimental"` beside the versions of the id, and may say what is not proven in `experimental_reason`. Tell us what you find.

`questions` in a manifest lists what its streams can answer, and `clyote show source` prints it.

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
