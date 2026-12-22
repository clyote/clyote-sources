# Clyote sources

The published API manifests of [Clyote](https://github.com/clyote/clyote-cli). A manifest (`kind: manifest`) describes how to read one HTTP API: its URL, authentication, streams, pagination, keys, cursors and schemas.

## Use one

```sh
clyote create manifest pokeapi --from-registry         # the newest version your Clyote supports
clyote create manifest pokeapi@0.1.1 --from-registry   # one version
```

The command reads `index.json` from the `main` branch of this repository, downloads every file of the version into `manifests/<id>/` of your bundle and checks each against its SHA-256 before writing any. Clyote 0.3.0 and newer read this repository. Clyote 0.2.0 reads the same files from the Clyote repository. `CLYOTE_SOURCES_URL` points the command at a mirror with the same layout.

## The APIs

| Id | What it reads | Versions |
|---|---|---|
| `api` | A made-up service at `example.com`: the reference example of the form. | 0.1.0, 0.1.1 |
| `gtfs-realtime` | GTFS Realtime feeds: vehicle positions, trip updates and service alerts. | 0.1.0, 0.1.1 |
| `pokeapi` | The public PokeAPI list of Pokémon, with no authentication. | 0.1.0, 0.1.1 |

## Layout

```text
index.json                  every published version of every id
<id>/<x.y.z>/manifest.yaml  one published version
<id>/<x.y.z>/<file>         the other files of that version, if the manifest needs any
```

A published version never changes. See [CONTRIBUTING.md](CONTRIBUTING.md) to add an API or a version.

## Licence

Apache-2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Third-party material

`gtfs-realtime/<version>/gtfs-realtime.pb` is the compiled form (a serialized `FileDescriptorSet`) of the unmodified `gtfs-realtime/proto/gtfs-realtime.proto` of the public `google/transit` repository (`https://github.com/google/transit`), SHA-256 `8feff2c5499e0ff08777e203e49ef702e07be0a8376b8bb2126add311a709299`. The file is licensed under Apache-2.0, and its header reads "Copyright 2015 The GTFS Specifications Authors".
