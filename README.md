# forge-audit

Read-only multi-forge topology and sync-drift auditor.

Inventories repos from a forge (`gh` in v0.1; `tea`/`glab` planned) and compares
two inventories to report repos missing or behind in the mirror.

## Usage

```bash
python -m forge_audit list gh --org hummbl-io -o gh.json
python -m forge_audit drift gh.json gitea.json
```

The list command exits with status 1 on collection or save errors. A successful
request can return an empty inventory. Check the exit status before comparing
snapshots. File output replaces a regular file only after the new snapshot
has been written. Symbolic link destinations are refused. On POSIX the new
file is private to its owner.

Treat inventory files and drift output as private. Use synthetic names when
[reporting security issues](https://github.com/hummbl-io/forge-audit/security/advisories/new).

## License

MIT.
