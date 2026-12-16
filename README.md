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
      "role": "install",
      "size": 35875,
      "sha256": "eb81efcb..."
    }
  ],
  "history": [
    { "version": "0.3.1", "ref": "v0.3.1", "files": [ ... ] }
  ]
}
```

| Field | |
|---|---|
| `id` | Lower-case letters, digits and hyphens. Also the file name. |
| `summary` | One line, 160 characters at most. |
| `type` | `widget`, `library`, `script-library`, `plugin` or `stack`. |
| `ref` | The release tag the files come from, or a full commit id. |
| `files` | Each has `asset` (a file of that release) or `path` (a file in the repository at that commit), a `kind` (`extension`, `script`, `stack`, `archive`, `other`), a `role` (below) and its `sha256`. May be empty for a project that is several files working together: the page then links to the repository. |
| `package` | Optional. The project's reverse-DNS name, such as `com.example.library.mylib`. Needed when the files install together as one folder (below). |
| `history` | Optional. Earlier versions, newest first. Each has `version`, `ref`, `files` and optionally `minEngine`, written as in the entry itself. |
| `platforms` | Optional. Only those the author has tested: `mac`, `windows`, `linux`, `ios`, `android`, `web`, `server`. |
| `minEngine`, `tags`, `screenshot`, `install` | Optional. `install` replaces the standard install note. |

### What each file is for

Every file has a `role`, so a program that installs an entry knows what to do
with it:

| `role` | |
|---|---|
| `install` | Part of the project. Installed. |
| `optional` | Installable, but only if the user asks for it (a compatibility layer, say). |
| `demo` | An example to open and try. Not installed. |
| `source` | Source code for a built file. Not installed. |
| `other` | Anything else worth offering as a download. |

How an `install` or `optional` file is installed follows from its `kind`:

- `extension` (a `.lce`): through the extension manager.
- `script`: as a library, or as a plugin when the entry's `type` is `plugin`.
- `stack`, in an entry of type `stack`: downloaded and opened.

If the entry has a `package` name, its `script` and `other` files are instead
kept together in one folder, `<package>.<version>`, in the user's extensions
folder. That is how a script with a `manifest.xml` beside it is installed. An
`other` file can only be installed this way, and an `archive` never is: list
the files inside it.

### Versions

An entry points at one fixed version: a release tag, or a commit. Earlier
versions it has had stay available under `history`. To move an entry to a new
version:

    python3 tools/registry.py update ID

That reads the newest release, records the checksums, and moves the version
the entry had into `history`. For an entry whose files come from the
repository and not a release, it uses the newest commit and needs
`--version`. Send the result as a pull request.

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
      "schema": 2,
      "generated": "2026-12-15T10:00:00Z",
      "registry": "OWNER/REPO",
      "entries": [ ... ]
    }

Each entry is as above, plus `url` (the repository), `readme` (the path of its
rendered README on the site, or null), and for each file a `name` and a
download `url`; the files under `history` have them too. A program that
installs a file should check its `sha256`, and should refuse a `schema` number
it does not know.

## In the IDE (prototype)

Two stacks show the gallery inside HyperXTalk. Open either with
`go stack "<path>"`, with the Browse tool selected. Each shows the same page in
a browser widget; hosted that way, the page adds Install, Update, Uninstall and
Open demo buttons.

`ide/hxtGallery.hyperxtalkscript` works in a released IDE. It does the
installing itself and keeps its own record of what it installed.

`ide/hxtGallery-hxtpm2.hyperxtalkscript` is only the window. The work is done
by the IDE's package manager library, hxtpm, from version 2, which is on the
branch `feat/hxtpm-gallery` of github.com/stam66/HyperXTalk and not in a
release yet. To try it, load that branch's library over the bundled one for
the session, then open the stack:

    set the script of stack "com.hyperxtalk.library.hxtpm" to line 2 to -1 of URL "file:<path to hxtpm.livecodescript>"

With hxtpm 2, any other interface can call the same handlers
(`hxtpmAvailable`, `hxtpmInstall`, `hxtpmUpdate`, `hxtpmUninstall`,
`hxtpmInstalled`, `hxtpmOpenDemo`).

In both, the page only ever passes an entry's id. The list is read from
`index.json` directly, files are downloaded from GitHub only, each is checked
against its `sha256`, and the user is asked before anything is installed or
removed.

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
