# Helfgott Family Tree

This repository holds Gil Helfgott's family tree, exported from MyHeritage on 13 December 2026.

## View the tree

**[Open the interactive family tree](https://gilhelfgott.github.io/Helfgott-family/)**: search by name, open and close branches, and tap a person for dates, places, notes and sources. It works on phones too.

The viewer (`index.html`) reads `tree/helfgott.ged` straight from this repository, so it shows the current tree as soon as a change is merged.

**Photos:** the MyHeritage export does not contain the photos themselves; each photo in the GEDCOM is a link to MyHeritage's servers, and those links stop working on 20 December 2026. To keep a photo, download it and put it in `photos/`, named by the person's tree ID (for example `photos/I500003.jpg`; the viewer shows each person's ID at the bottom of their details). Pictures linked from the GEDCOM with a relative path are shown too.

### Direct line

```mermaid
flowchart BT
  I500003["Gil Helfgott"]
  I500001["Moshe Helfgott"]
  I500004["Avigdor Helfgott<br/>1920–1991"]
  I500050["Mojżesz Helfgott<br/>1893–1936"]
  I500051["Chaya (Frymet) Weisenberg<br/>1889–1943"]
  I500005["Yocheved Siemiatycka<br/>1922–2015"]
  I500052["Mosze Siemiatycka<br/>1884–1942"]
  I500053["Feiga Levital<br/>b. 1890"]
  I500002["Anat Perlman"]
  I500010["Chaim Perlman<br/>1922–1990"]
  I500046["Yechiel Perlman"]
  I500047["Zipora"]
  I500011["Leah Daichowski<br/>1924–2016"]
  I500048["Zvi (Hirsch) Daichowski<br/>1892–1965"]
  I500049["Hinda Winer<br/>1898–1984"]
  I500004 --> I500050
  I500004 --> I500051
  I500001 --> I500004
  I500005 --> I500052
  I500005 --> I500053
  I500001 --> I500005
  I500003 --> I500001
  I500010 --> I500046
  I500010 --> I500047
  I500002 --> I500010
  I500011 --> I500048
  I500011 --> I500049
  I500002 --> I500011
  I500003 --> I500002
  style I500003 stroke-width:3px
```

## What's here

- `tree/helfgott.ged`: the whole tree in GEDCOM 5.5.1 format, exactly as exported from MyHeritage (about 190 people and 65 families).
- `index.html`: the web viewer linked above.
- `photos/`: pictures of people, named by their tree ID.

## How changes are made

- Every change to the tree comes as a separate pull request, with a source for every fact added or changed.
- Only Gil merges pull requests. Nobody writes directly to `main`.
- Commits written by Claude are clearly marked as such.
- One pull request per family branch, so each is easy to review.

## Other ways to view the tree

Open `tree/helfgott.ged` in the free Gramps program (gramps-project.org): Family Trees → Import.
For a browser version of Gramps there is Gramps Web, which can be self-hosted or used through a hosted service.

## Technical note

The file is kept byte-for-byte as MyHeritage exported it (including CRLF line endings), so `.gitattributes` stops git from changing line endings in `.ged` files.
