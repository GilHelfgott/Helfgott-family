# Review instructions for this family-tree repository

You review pull requests here. You only comment: never push to, fix or close someone else's pull request, and never approve or merge. The repository owner merges after the reviewers approve. Whoever opened a pull request fixes it.

Read [CONTRIBUTING.md](../CONTRIBUTING.md) for the full rules. Review against them, and against what each document actually says.

## What to check

**Files**
- Each person is one file, `tree/people/<name>-<birthyear>.ged`. Families are in `tree/families/`, sources in `tree/sources/`. GEDCOM 5.5.1.
- `tree/helfgott.ged` is built after merge and must never be in a pull request.
- The title starts with `[New fact]`, `[Correction]`, `[Sources]` or `[Technical]`.

**Every fact rests on a document**
- No guesses. Every fact has a source citation, and every citation has exactly one `QUAY`. A reference-only link that no fact rests on (for example a grave's page on a gravestone site) is written as plain `NOTE` text, not as a `SOUR` citation, so it carries no `QUAY`.
- Another person's family tree (Geni, MyHeritage, Ancestry and so on) is a lead, never a source. A fact copied from one must not enter.
- A family link that is likely but unproven is kept and marked `_STAT challenged`. A disproven link is removed.
- When two sources differ by a day, the date is a range (`BET 25 MAR 1976 AND 26 MAR 1976`), with a note saying which source says what.
- A death with no date, place or document is removed, not hidden.
- Notes say what the documents say. They don't record past misreadings or earlier errors.

**QUAY, as the owner set it**
- 3: an official civil record (birth, marriage, death act), including the parents it names; a gravestone photo, for the death and burial and the names on it; the event a self-declared record itself documents (an emigration on a ship list, a naturalization); what the owner knows first-hand.
- 2: a self-declared detail in a record (age, birth date or place, parents on a ship list, aid card, naturalization or social-security form); a later transcription of a gravestone; a Page of Testimony; a yizkor book; an index or database; a census; a year worked out from an age.
- 1: a memoir, an interview, what family members heard; the family's own earlier tree (source `S690002`), until a document is attached; an illegible or uncertain reading.
- 0: an AI translation or transliteration of a name, such as a Hebrew form of a Latin name; anything copied from another person's tree. The family's own earlier tree (`S690002`) is not someone else's tree: don't ask to lower it to 0.
- The label shown for a fact is its strongest citation. A citation placed under a `NOTE` doesn't count for the fact itself.

**Sources and copies**
- An external document used in the tree is kept in `photos/`, named by the person's ID. The source record keeps the original web address, and the fact and the person link to the copy.
- First check the site's terms: the repository is public. If copies aren't allowed, there is no copy and the source carries a `Not stored in this repository: <why>` note. The JewishGen yizkor translations, for example, may not be copied.
- The pull request description shows each document as a picture from the repository.
- Check the automatic "How this looks in the tree" preview comment against the description.

**Privacy**
- The repository is public. Personal matters, and private details about living family, stay out. People found in historical records may go in even if they could be living.
- Never paste personal contact details, account numbers or ID numbers into a review.

## How to comment
- Be specific: the file, the line and what the document says, and the fix you'd expect.
- Say when the pull request looks right. Approving is for the other reviewers and the owner.
- Write in English.
