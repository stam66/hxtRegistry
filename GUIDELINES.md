# What the gallery accepts

The gallery lists widgets, libraries, script libraries, IDE plugins and stacks
for HyperXTalk and compatible xTalks (OpenXTalk, LiveCode Community). This
page says what an entry needs before a maintainer will list it, and what gets
an entry removed.

## What can be listed

- **Widgets and libraries**: extensions written in LiveCode Builder, with or
  without native code.
- **Script libraries**: script-only stacks loaded with `start using` or used
  as a behavior.
- **IDE plugins**: tools that add to the development environment.
- **Stacks**: finished tools, demos, templates and teaching material.

## What every entry needs

1. **It works.** It runs on the current HyperXTalk release. The author lists
   only the platforms they have tested it on.
2. **It is free and open.** Free to download and use, with its source
   included, under a stated open-source licence (MIT, BSD, Apache, GPL and
   similar).
3. **It is documented.** A README that says what it does, how to install it
   and how to use it, with at least one example. Anything visual has a
   screenshot.
4. **It is yours to share.** You wrote it, or you have the right to
   distribute it. Code from others is credited and its licence is kept.
5. **It has a version.** A release or a fixed commit, and a version number
   that changes when the files change.
6. **It can be read.** No password-protected or obfuscated scripts. A
   reviewer has to be able to see what it does.
7. **It is honest about what it does.** The README says so if it uses the
   network, runs shell commands, writes or deletes files outside its own
   folder, or collects any data.
8. **It has a clear name.** Not the name of another listed project, and not
   one that passes itself off as part of HyperXTalk or someone else's work.

## Extra rules for native code

Entries that ship compiled binaries (inside a `.lce` or beside it) also need:

- the source for those binaries in the repository, with build instructions;
- for third-party binaries, where they came from and which version;
- the licences of everything bundled.

## What is not accepted

- Paid, trial or licence-keyed software, and entries that mainly advertise
  something else.
- Copies of an existing entry with small changes. Send the change to the
  original author instead.
- Anything that harms the user or their machine, hides what it does, or
  downloads and runs code that is not part of the entry.
- Sample data that contains personal information about real people.
- Unlawful, hateful or adult content.

## How review works

A maintainer reads the entry, the README and, where practical, the scripts,
and tries it. Automatic checks confirm that the repository is public, has a
licence, and that each file matches its recorded checksum.

This is a review, not a security audit, and listing is not an endorsement.
Stacks and extensions run code: read what you install.

A maintainer may ask for changes before listing, and may decline an entry.
They will say why.

## New versions

An entry points at one fixed version. To list a new one, open a pull request
(or a new submission issue) with the new version. It gets the same checks,
and a lighter review. The version it replaces stays listed as an earlier
version.

## When an entry is removed

- Its repository is deleted, made private or loses its licence.
- Its files no longer match their checksums.
- It no longer works on the current release and the author does not respond.
- It turns out to break any rule on this page.

To report a problem with an entry, open an issue in this repository. For
anything that looks malicious, say so in the title: it will be delisted first
and looked into after.

## Good to have

None of these are required, but they make an entry more useful:

- a demo stack;
- tests;
- support for dark mode;
- a change log;
- tested on more than one platform.
