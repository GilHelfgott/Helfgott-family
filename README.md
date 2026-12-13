# Helfgott Family Tree

This repository holds Gil Helfgott's family tree, exported from MyHeritage on 13 December 2026.

## What's here

- `tree/helfgott.ged`: the whole tree in GEDCOM 5.5.1 format, exactly as exported from MyHeritage (about 190 people and 65 families).

## How changes are made

- Every change to the tree comes as a separate pull request, with a source for every fact added or changed.
- Only Gil merges pull requests. Nobody writes directly to `main`.
- Commits written by Claude are clearly marked as such.
- One pull request per family branch, so each is easy to review.

## Photos

The export does not contain the photos themselves. Each photo in the GEDCOM is a link to MyHeritage's servers, and those links stop working on 20 December 2026. To keep the photos, they need to be downloaded and added to this repository.

## Viewing the tree

Open `tree/helfgott.ged` in the free Gramps program (gramps-project.org): Family Trees → Import.
For a browser version there is Gramps Web, which can be self-hosted or used through a hosted service.

## Technical note

The file is kept byte-for-byte as MyHeritage exported it (including CRLF line endings), so `.gitattributes` stops git from changing line endings in `.ged` files.
