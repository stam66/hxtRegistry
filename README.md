# HyperXTalk Gallery

A place to find and share widgets, libraries, IDE plugins and stacks for
HyperXTalk and other xTalks.

This repository holds no projects, only a short description of each one. The
files stay in their authors' own GitHub repositories. From the descriptions it
builds:

- a searchable gallery (a static site on GitHub Pages), where each entry's
  README is its documentation page;
- `index.json`, the same list for programs to read, so an IDE can offer
  "browse and install" without a server.

## Add your project

Open an issue with the **Submit an entry** form. It asks for your repository
and a few details, and a pull request with your entry is drafted for you. If
you don't use GitHub, use the **I don't use GitHub** form and attach a zip.

Your repository needs a licence file and a README. [GUIDELINES.md](GUIDELINES.md)
says what an entry needs to be accepted.

You can also write the entry yourself and open a pull request:

    python3 tools/registry.py new OWNER/REPO --type widget

With a release on GitHub, that lists the release's files. Without one, name
the files to offer:

    python3 tools/registry.py new OWNER/REPO --type script-library --path mylib.hyperxtalkscript

Then fill in anything marked `TODO` and check it:

    python3 tools/registry.py check --remote

## What an entry looks like

One file, `entries/<id>.json`:

```json
{
  "id": "hxtpopover",
  "name": "hxtPopover",
  "summary": "Popover widget for HyperXTalk, written in LiveCode Builder",
  "type": "widget",
  "author": { "name": "Stam Kapetanakis", "github": "stam66" },
  "repo": "stam66/hxtPopover",
  "license": "MIT",
  "version": "0.3.2",
  "ref": "v0.3.2",
  "platforms": ["mac"],
  "tags": ["popover", "ui"],
  "screenshot": "https://...",
  "files": [
    {
      "asset": "com.hyperxtalk.widget.popover.lce",
      "label": "Popover widget",
      "kind": "extension",
      "size": 35875,
      "sha256": "eb81efcb..."
    }
  ]
}
```

| Field | |
|---|---|
| `id` | Lower-case letters, digits and hyphens. Also the file name. |
| `summary` | One line, 160 characters at most. |
| `type` | `widget`, `library`, `script-library`, `plugin` or `stack`. |
| `ref` | The release tag the files come from, or a full commit id. |
| `files` | Each has `asset` (a file of that release) or `path` (a file in the repository at that commit), a `kind` (`extension`, `script`, `stack`, `archive`, `other`) and its `sha256`. May be empty for a project that is several files working together: the page then links to the repository. |
| `platforms` | Optional. Only those the author has tested: `mac`, `windows`, `linux`, `ios`, `android`, `web`, `server`. |
| `minEngine`, `tags`, `screenshot`, `install` | Optional. `install` replaces the standard install note. |

An entry always points at one fixed version: a release tag, or a commit. A new
version is a pull request that changes `version`, `ref` and the checksums
(`registry.py new OWNER/REPO --print` writes them out).

## What review means

A maintainer looks at each entry before it is listed, against
[GUIDELINES.md](GUIDELINES.md): that it is what it says, has a licence and
documentation, and that the files match their checksums.
That is a review, not a security audit. Stacks and extensions run code, and a
binary stack cannot be read the way a script can.

Every pull request, and a weekly run, checks each entry against GitHub: the
repository is public and not archived, the version exists, and every file
still has the recorded checksum.

## `index.json`

    {
      "schema": 1,
      "generated": "2026-12-15T10:00:00Z",
      "registry": "OWNER/REPO",
      "entries": [ ... ]
    }

Each entry is as above, plus `url` (the repository), `readme` (the path of its
rendered README on the site, or null), and for each file a `name` and a
download `url`. A program that installs a file should check its `sha256`.

## Build it locally

    python3 tools/registry.py build
    python3 -m http.server -d site 8000

Only Python 3 is needed. Set `GITHUB_TOKEN` if you run into GitHub's limit on
anonymous requests. `build --offline` skips the READMEs.

## Setting up a copy

1. Settings > Pages > Source: **GitHub Actions**.
2. Settings > Actions > General: allow GitHub Actions to create pull requests
   (the submission form needs it).
3. Create the labels `submission` and `needs-host`.
