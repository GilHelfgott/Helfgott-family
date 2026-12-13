# עץ משפחת הלפגוט

## View the tree

**[Open the interactive family tree](https://gilhelfgott.github.io/Helfgott-family/)**: search by name, open and close branches, and tap a person for dates, places, notes and sources. It works on phones too.

The viewer (`index.html`) reads `tree/helfgott.ged` straight from this repository, so it shows the current tree as soon as a change is merged.

**Photos:** put a picture in `photos/`, named by the person's tree ID (for example `photos/I500003.jpg`; the viewer shows each person's ID at the bottom of their details). Pictures linked from the GEDCOM with a relative path are shown too.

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

הריפו הזה מחזיק את עץ המשפחה של גיל הלפגוט, שיוצא מ-MyHeritage ב-13 בדצמבר 2026.

## מה יש כאן

- `tree/helfgott.ged`: העץ כולו בפורמט GEDCOM 5.5.1, כמו שיצא מ-MyHeritage (כ-190 אנשים ו-65 משפחות).

## איך עובדים

- כל שינוי בעץ מגיע כ-Pull Request נפרד, עם מקור לכל פרט שנוסף או השתנה.
- רק גיל ממזג PRs. אף אחד לא כותב ישירות ל-`main`.
- קומיטים ש-Claude כתב מסומנים כך בבירור.
- PR אחד לכל ענף משפחה, כדי שיהיה קל לבדוק.

## איך לראות את העץ

אפשר לפתוח את `tree/helfgott.ged` בתוכנת Gramps החינמית (gramps-project.org): ‏Family Trees ← Import.
לגרסה בדפדפן יש את Gramps Web, שאפשר להריץ לבד או בשירות מתארח.

## הערה טכנית

הקובץ שמור בדיוק בבתים שבהם יצא מ-MyHeritage (כולל שורות CRLF), ולכן `.gitattributes` מונע מ-git לשנות סופי שורות בקבצי `.ged`.
