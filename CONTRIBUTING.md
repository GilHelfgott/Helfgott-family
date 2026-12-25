# How to change the tree

These rules hold for everyone who changes this repository, people and AI agents alike.

## Pull requests

- Every change comes as its own pull request. Only Gil merges, and nobody writes directly to `main`.
- One pull request per finding or per family branch, so each is easy to review.
- Commits written by an AI agent say so (for example a `Co-Authored-By` line).

### Pull request titles

Every title starts with one of these labels, so it is clear at a glance what kind of change it is:

| Label | Use it for | Example |
|---|---|---|
| `[New fact]` | a fact or a person that isn't in the tree yet, with the document that shows it | `[New fact] Chaskel Helfgott's death in Tarnów, 1905` |
| `[Correction]` | fixing something in the tree that is wrong | `[Correction] Cypora Pincowska was born on 28 July 1880` |
| `[Sources]` | a document or a source for a fact that is already in the tree, without changing the fact | `[Sources] Link the birth record scans to the births` |
| `[Technical]` | anything that isn't the tree itself: the viewer, the checks, the tools, these instructions | `[Technical] Check that GEDCOM files are valid` |

When one pull request does two kinds of thing, use the label of the main one, and say in the description what else it does. The automatic check fails when a title doesn't start with one of these labels.

### Pull request descriptions

Gil should be able to review a change without opening any files:

- **Show the document.** Put each document the change rests on in the description as a picture, from its copy in this repository at the pull request's latest commit: `![Death act 140/1905](https://raw.githubusercontent.com/GilHelfgott/Helfgott-family/<commit>/photos/I500114.jpg)`. A PDF gets a link instead. This holds also when the document was already in the repository and the change only links it.
- **Say what changes in the tree**, person by person: what is added, what is corrected, and from which document.
- **Check the preview.** On every pull request an automatic comment, "How this looks in the tree", shows each changed person in the viewer before (`main`) and after (with the change), with their details open, and every document the change links. It updates on every push. Look at it before asking for review: if the "after" picture doesn't show the change as intended, fix the change. Changes to the viewer itself (`index.html`) also need before and after pictures of the people they affect: name them on a line of the description like `Preview: 500046 500064` (up to six tree IDs, without the I), and on the next push the comment pictures them instead of the default two. The line is used only by pull requests that change the viewer and no tree files.

## Sources: keep a copy of every document

Links break and archives take pages down, so every external source used in the tree is kept **in this repository**, not only as a link.

When a fact comes from a document outside the repository (a scan in an archive, a Yad Vashem Page of Testimony, a record on a website):

1. **Check that copies are allowed.** Read the site's terms of use. The repository is public, so a document goes in only if the terms allow copies of it to be kept and shared. If they don't, keep the link only and write why in the source record (step 3).
2. **Save the document in `photos/`**, named by the tree ID of the person it is mostly about: `photos/I500114.jpg`, then `photos/I500114-2.jpg` and so on. JPG, PNG or PDF.
3. **Describe it in a source record** in `tree/sources/`, with the original web address kept as the reference, and link the copy:

   ```
   0 @S600064@ SOUR
   1 TITL Tarnów Jewish civil register, death act 140/1905 (Chaskel Helfgott)
   1 PUBL Archiwum Narodowe w Krakowie, Tarnów Jewish register of deaths 1905, https://www.szukajwarchiwach.gov.pl/...
   1 TEXT What the document says, in English
   1 OBJE
   2 FORM jpg
   2 FILE photos/I500114.jpg
   2 TITL Death act 140/1905
   ```

   If the terms don't allow a copy, leave out the `OBJE` and write instead:

   ```
   1 NOTE Not stored in this repository: <why, for example "the site's terms don't allow copies">
   ```

4. **Cite it on the fact**, in the person's (or family's) file, so the fact links to the copy:

   ```
   1 DEAT Y
   2 DATE 4 JUL 1905
   2 SOUR @S600064@
   3 PAGE Act 140/1905
   ```

5. **Link it to the person** too, so it shows under "Photos and documents" in the viewer:

   ```
   1 OBJE
   2 FORM jpg
   2 FILE photos/I500114.jpg
   2 TITL Death act 140/1905
   2 _TYPE Death record
   ```

The viewer then shows a "Source" link next to the fact that opens the copy in this repository, and the original web address in the person's sources.

The automatic check enforces this: a linked `FILE` must be a file in this repository, and a source with a web address that a pull request adds or cites needs a copy in the repository or a `Not stored in this repository` note.

## Editing the tree

How the files are laid out, how to edit a person and how to run the checks is in the [README](README.md#editing-a-person). In short: edit the files in `tree/people/`, `tree/families/` and `tree/sources/`, and commit only those files. Don't commit `tree/helfgott.ged`: the whole tree is built automatically after a merge, so pull requests never conflict over it, and the check fails if a pull request includes it.

Every fact added or changed needs a source. When the tree and a document disagree, say so in a note on the fact, and change the fact only in a `[Correction]` pull request.

### Every fact has a QUAY

Every source citation of a fact, and every source cited on a person or a family as a whole, carries a `QUAY` (quality of the evidence), from 0 to 3, under the `SOUR` line:

```
1 BIRT
2 DATE 15 OCT 1895
2 SOUR @S610430@
3 PAGE Act 430/1895
3 QUAY 3
```

- **3:** a primary record made at the time of the event, such as a civil register act, a certificate, or a gravestone photo (for the death, the burial and the names on the stone, not an exact birth date or place worked out from it); the event a self-declared record itself documents, such as an emigration on a ship list; also what Gil knows first-hand.
- **2:** secondary evidence, such as a self-declared detail in a record (an age, a birth date or place, parents' names), a later transcription of a gravestone, a Page of Testimony, a yizkor book, an obituary, an index or database, or a fact a primary record gives only second-hand (for example a birth year from the age in a death act).
- **1:** questionable evidence, such as a memoir, an interview, a personal communication, or what the family recorded in the tree this repository started from (source `S690002`) before a document is attached.
- **0:** no document and no family knowledge. A fact with neither still gets a citation with `QUAY 0`, to a source record that says no document was found, until one is. Someone else's family tree is also 0: it is a lead for where to look, never a source, and facts are not copied from it.

This holds for every citation in a person or a family file, including a citation under a note, and each citation has exactly one QUAY. The one exception is a reference-only link that no fact rests on, such as a grave's page on a gravestone site: write it as plain `NOTE` text, not as a `SOUR` citation, so it carries no QUAY. The automatic check lists facts with no source, citations with no QUAY or more than one, and QUAY values other than 0 to 3. It warns for now; once every existing fact has a QUAY it fails instead.
