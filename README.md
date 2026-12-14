# Helfgott Family Tree

This repository holds Gil Helfgott's family tree. It started as an export from MyHeritage on 13 December 2026 and is kept up to date here.

## View the tree

**[Open the interactive family tree](https://gilhelfgott.github.io/Helfgott-family/)**: search by name, open and close branches, and tap a person for dates, places, notes and sources. It works on phones too.

After every merge, the website is rebuilt from the per-person files (the "Website" action), so it shows the current tree a minute or two after a change is merged.

**Photos:** all 97 photos and documents from the MyHeritage tree are in `photos/`, and each person's file links to theirs (`2 FILE photos/I500004.jpg`), with the caption, date and notes MyHeritage had for it. The viewer shows them in each person's details, under "Photos and documents", and the profile photo at the top. To add one, put the file in `photos/` and add a `1 OBJE` block to the person's file:

```
1 OBJE
2 FORM jpg
2 FILE photos/I500004-4.jpg
2 TITL What the photo shows
```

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

- `tree/people/`: one file per person, named by name and birth year (for example `tree/people/avigdor-helfgott-1920.ged`). Without a known birth year the file is named by the name alone, Hebrew names stay in Hebrew, and two people with the same name and year get `-2`, `-3` and so on. The file holds the person's tree ID (its first line, for example `0 @I500004@ INDI`), names, dates, places, notes, sources, photo links, and the families they belong to.
- `tree/families/`: one file per family (for example `tree/families/F500001.ged`): husband, wife, children and marriage.
- `tree/sources/`: one file per source (archive, website, record collection) that the people files cite.
- `tree/header.ged`: the GEDCOM header.
- The whole tree in one GEDCOM 5.5.1 file (about 200 people and 70 families) is **built automatically** from the files above and is not kept in the repository, so pull requests never conflict over it. Download the current one from [the website](https://gilhelfgott.github.io/Helfgott-family/tree/helfgott.ged); every pull request's check also offers the tree as that pull request would make it, under "Artifacts" on the check's page. On your own computer, `python3 tools/gedtree.py build` writes it to `tree/helfgott.ged`, which git ignores.
- `tools/gedtree.py`: the script that splits and builds the tree.
- `index.html`: the web viewer linked above.
- `photos/`: photos and documents, named by the tree ID of the person they belong to (`I500004.jpg`, then `I500004-2.jpg` and so on).

## Editing a person

Each person's file is plain GEDCOM: one fact per line, with a level number at the start (`1 BIRT`, then `2 DATE 6 APR 1920` and `2 PLAC Tarnów, Poland` under it). A line break inside a note is written as a new line starting with `CONT`.

- To change a person, edit their file in `tree/people/`.
- If you change a person's name or birth year, rename the file to match (the automatic check will tell you the expected name, or run `python3 tools/gedtree.py rename`).
- To add a person, add a new file there named `<name>-<birth year>.ged`, starting with `0 @I<new number>@ INDI`, and add them to their family in `tree/families/` (`CHIL`, `HUSB` or `WIFE`). Their own file lists the same family with `FAMC` (family they were born into) or `FAMS` (family they married into).
- Commit only the files you changed. Don't commit `tree/helfgott.ged`: it is built after the merge. Every pull request gets the automatic checks.

### Automatic checks

These stop a pull request from passing:
- a link that points to a person or family that doesn't exist, or a link written on one side only (a child listed in a family without the family listed in the child's file, and the other way round);
- two records with the same ID;
- a person file whose name doesn't match the name and birth year inside it;
- a linked file (`FILE`) that isn't in the repository;
- an external source, added or cited in the pull request, with no copy of the document in the repository (see [CONTRIBUTING.md](CONTRIBUTING.md#sources-keep-a-copy-of-every-document));
- a pull request title that doesn't start with one of the labels in [CONTRIBUTING.md](CONTRIBUTING.md#pull-request-titles);
- `tree/helfgott.ged` committed in the pull request (it is built after the merge, not kept in the repository);
- a file that isn't valid GEDCOM 5.5.1: not UTF-8, a line that isn't a level number, an optional `@ID@`, a tag and a value, a level that goes up by more than one, a tag that is neither a standard GEDCOM tag nor a custom one starting with `_`, the whole tree built from the files without `HEAD` first and `TRLR` last, or a line in it longer than 255 characters including its line ending (the GEDCOM 5.5.1 limit, counted in characters);
- the whole tree built from the files not readable by a second, independent GEDCOM parser ([python-gedcom](https://pypi.org/project/python-gedcom/) in strict mode), or that parser finding a different number of people, families or sources.

These only warn, because sometimes the tree is right anyway:
- impossible dates: death before birth, a child born before a parent, after the mother's death (or more than a year after the father's), or when a parent was under 13 or over 70;
- possible duplicates: two people with the same name and birth year, or someone listed as their own ancestor;
- a fact added or changed in the pull request with no source;
- a date not written in GEDCOM date format (for example `12 MAR 1920`, `ABT 1890`, `BET 1917 AND 1920`), which other programs may not understand.
- a line in the whole tree longer than 255 bytes including its line ending, which is still valid GEDCOM but may be cut by programs that count bytes (a Hebrew letter takes 2 bytes).

To work on a copy of the repository on a computer (Python 3 needed):

```
python3 tools/gedtree.py check    # run the checks (add --base main to also check new facts for sources)
python3 tools/gedtree.py build    # write the whole tree to tree/helfgott.ged (not committed)
```

To open the viewer on your own computer, run `build` first, then serve the folder (for example `python3 -m http.server`) and open `index.html` from it.

This repository is now the source of truth for the tree, not MyHeritage. Don't split a new MyHeritage export into these files: it would overwrite every change made here.

## How changes are made

The full rules are in [CONTRIBUTING.md](CONTRIBUTING.md). In short:

- Every change to the tree comes as a separate pull request, with a source for every fact added or changed.
- Every pull request title starts with its kind: `[New fact]`, `[Correction]`, `[Sources]` or `[Technical]`.
- Every external document a fact rests on is kept in this repository, with its original web address as the reference, because links break.
- Every pull request shows the documents it rests on in its description, and an automatic comment shows each changed person in the viewer before and after the change.
- Only Gil merges pull requests. Nobody writes directly to `main`.
- Commits written by Claude are clearly marked as such.
- One pull request per family branch, so each is easy to review.

## Other ways to view the tree

Download [helfgott.ged](https://gilhelfgott.github.io/Helfgott-family/tree/helfgott.ged) and open it in the free Gramps program (gramps-project.org): Family Trees → Import.
For a browser version of Gramps there is Gramps Web, which can be self-hosted or used through a hosted service.

## Technical note

The tree was split from the MyHeritage export of 13 December 2026, and nothing was lost: rebuilding gives back the same people, families, sources, notes and photo links. Two problems in the export were fixed on the way. Hebrew letters that MyHeritage had cut in half across lines are whole again, and line breaks inside some source notes, which MyHeritage wrote in a way most programs can't read, are now standard GEDCOM.

The whole tree is written as standard GEDCOM 5.5.1: UTF-8 with a byte order mark, CRLF line endings, and long values continued on `CONC` lines. `.gitattributes` stops git from changing line endings in `.ged` files.
