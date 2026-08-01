# treemd

Print your repo tree as clean markdown, respecting `.gitignore`, in one command with zero dependencies.

Every good README has a "project structure" section, and keeping it accurate is nobody's favorite job. `tree` is not installed on macOS by default, it does not know about `.gitignore`, and its output is either 4000 lines of `node_modules` or a pile of `--ignore` flags you tune by hand every time. treemd reads the `.gitignore` files that are already in your repo and prints exactly the tree a reader cares about.

<!-- tree -->
```
treemd/
|-- .gitignore
|-- LICENSE
|-- README.md
`-- treemd.py
```
<!-- /tree -->

## Install

One file, Python 3 standard library only.

```
curl -O https://raw.githubusercontent.com/botaoishere/treemd/main/treemd.py
python treemd.py
```

## Usage

```
python treemd.py                         # current repo, gitignore aware
python treemd.py --depth 2               # just the shape
python treemd.py --dirs-only --counts    # directories with file counts
python treemd.py --all                   # show ignored files too
python treemd.py --annotate              # leave comment slots to fill in
python treemd.py --out README.md --in-place   # keep the section in sync
```

Real output from a project with a typical `.gitignore` (`dist/`, `*.log`, `!keep.log`, `logs/**`, `node_modules`, `/root-only.txt`):

```
tmtest/
|-- docs/
|   `-- guide.md
|-- logs/
|-- src/
|   |-- deep/
|   |   `-- util.ts
|   `-- app.ts
|-- .gitignore
|-- keep.log
`-- README.md
```

`dist/` and `node_modules` are gone, `debug.log` is gone but `keep.log` survives the negation, `logs/` is emptied by the `**` rule, and `/root-only.txt` is dropped only at the root. That is the whole selling point: no flags, it just matched what git matches.

## Keeping the section current

Put the markers in your README once:

```
<!-- tree -->
<!-- /tree -->
```

Then `python treemd.py --out README.md --in-place` rewrites everything between them. Wire it into a pre-commit hook and the structure section stops drifting.

## Flags

| Flag | What it does |
| --- | --- |
| `--depth N` | Stop descending after N levels |
| `--dirs-only` | Directories only |
| `--all` | Ignore `.gitignore` (`.git` is always skipped) |
| `--annotate` | Append a `#` comment slot to each top level entry |
| `--counts` | Show file counts per directory |
| `--out FILE` | Write the markdown block to FILE |
| `--in-place` | With `--out`, inject between the markers instead of overwriting |

## The gitignore matcher

Implemented from scratch, no dependencies: negation with `!`, directory only rules with a trailing `/`, `**` crossing separators while `*` and `?` do not, anchored patterns containing a `/`, character classes, nested `.gitignore` files scoped to their own directory, and last-match-wins ordering so a later `!` can un-ignore an earlier match. `.git` is always skipped whatever the rules say.

## License

MIT
