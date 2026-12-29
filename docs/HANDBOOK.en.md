# Baukasten – Handbook

Baukasten is a tool for building internal web apps in the browser: define the
data, assemble pages from building blocks, publish. If you can program, you add
logic in Python. Technically, Baukasten is a Django application that runs on
Kubernetes.

This handbook is also available in the application: **Help** in the top right
corner. The language switch (**DE | EN**) changes between the German and the
English version.

## Where to start

| You want to … | Read |
|---|---|
| use an existing app | [1. Using apps](#1-using-apps), five minutes |
| build your first own app | the [guided introduction](#guided-introduction-your-first-app) in Baukasten, or [Quick start](#quick-start-your-first-app-in-15-minutes), then [2. Building apps](#2-building-apps) |
| show data from a database or Databricks | [Data from databases and Databricks](#data-from-databases-and-databricks) |
| access data from another program | [API](#api) and the API documentation in the application |
| show Tableau dashboards | [Tableau](#tableau) |
| connect AI agents such as n8n | [MCP server](#mcp-server-ai-agents-n8n) |
| program logic | [Scripts](#scripts) and [3. Developing](#3-developing) |
| look at finished examples | [Example apps](#example-apps) |
| try Baukasten in Kubernetes on your own computer | [Local Kubernetes](#local-kubernetes-docker-desktop) |
| install or operate Baukasten | [4. Operating](#4-operating) |
| get a quick answer | [Frequently asked questions](#frequently-asked-questions) |

## The concepts in one picture

```
Baukasten
└── App  "Inventory"                    ← an application for one purpose
    ├── Tables     "Devices", "Rooms"   ← which data exists
    │   └── Fields  Name, Price …           ← what belongs to every entry
    │       └── Entries  "Projector", "Oscilloscope" …   ← the actual data
    ├── Pages      "Overview", "Devices" ← what users see
    │   └── Blocks  List, Chart, Form …
    ├── Scripts    Python or JavaScript  ← your own logic
    ├── Queries    SQL against databases ← data from outside
    ├── API keys                         ← access for other programs
    ├── Translations                     ← the app's texts in other languages
    └── Versions                         ← saved states of the app's structure
```

## The four parts

| Part | For whom |
|---|---|
| [1. Using apps](#1-using-apps) | everyone who works with finished apps |
| [2. Building apps](#2-building-apps) | designers: business departments that create apps |
| [3. Developing](#3-developing) | developers: scripts, Python extensions, API, MCP, Python library, code structure |
| [4. Operating](#4-operating) | operations: installation, Kubernetes, data sources, Keycloak, security |

At the end you find [Frequently asked questions](#frequently-asked-questions),
[Current limitations](#current-limitations) and a [Glossary](#glossary).

---

## Example apps

| App | Shows | Create with |
|---|---|---|
| Inventar (inventory) | tables, forms, metrics, charts, data source, Python and JavaScript scripts | `python manage.py demo` |
| Aufnahme-Einwilligung (recording consent) | a process across several people: create an event, send a link, agree or decline, evaluation; also for guests without an account | `python manage.py beispiel_einwilligung` |
| Personaleinsatz (shift planning) | scheduling staff into shifts by drag and drop, lines with priorities, confirmations when overbooking, week overview, Kanban board; a tasks page with filter bar, checklist, sliders and calendar | `python manage.py beispiel_einsatzplanung` |
| Agenten-Berichte (agent reports) | reports from n8n agents, Teams workflows and Copilot with text, emojis, tables and charts in the report feed, see [Reports from n8n, Teams and Copilot](#reports-from-n8n-teams-and-copilot) | `python manage.py beispiel_berichte` |
| 31 plant apps | invented apps from a steering-systems plant, from the shop floor to plant management: canteen, shift log, andon, 5S, TPM, 8D, SPC, SMED, replenishment, qualification matrix, safety, cost centres, OEE, ramp-up, ideas, visitors, energy, gauges, LPA, shop-floor board and, for the line, defective parts & quarantine, hourly board and daily vehicle check (scanning, photos, shop-floor display), shift start & workstation release, line TV, process deviations, traceability, tool life, fault knowledge and automatic shift report; plus the shared master data. Overview in `beispiele/werk/README.md` | `python manage.py beispiel_werk` |

The example apps are built in German. With [translations](#translating-an-app)
they can also be shown in English.

**Recording consent** in detail:

- On the start page "Veranstaltungen" (events), the person responsible creates an
  event: title, date, location, type of recording and purpose.
- The script "Teilnahme-Link erzeugen" (runs after saving) fills in the link
  `/a/einwilligung/p/teilnahme/?event=<number>` and the person responsible.
  Neither field appears in the form.
- The page "Teilnahme" (participation) is not in the menu. A page script reads
  the number from the address and shows title, date, recordings, purpose and the
  previous answer of the signed-in person.
- The buttons "Ich stimme den Aufnahmen zu" (I agree) and "Ich lehne ab"
  (I decline) each start a Python script. It stores name, email, decision and
  time. There is exactly one answer per person and event; a new answer replaces
  the old one.
- **Guests without an account**, built only with Baukasten features: the script
  "Teilnahme-Link erzeugen" gives every event a secret code with `token()` and
  fills in the guest link `/a/einwilligung/p/gast/?code=<code>`. The page "Gast"
  is a [public page](#public-pages) with two input fields (name, email) and the
  buttons to agree or decline. The page script "Gast-Seite füllen" looks up the
  event for the code; the button scripts store the answer with origin "Gast" and
  remember its number in `session`. If the guest reloads the page, they see their
  decision; clicking again changes the answer instead of creating a second one.
  Everything can be changed in the Designer.
- Limits of the guest link: nobody checks whether the name is correct; whoever
  has the link can answer in someone else's name. A guest can only change their
  answer in the same browser; in another browser or after deleting cookies they
  count as a new person, and another entry is created. The guest link is valid
  until the event is deleted or the app is no longer published.
- Answers are only created through these pages: creating, editing and deleting
  are switched off in the table "Antworten" (answers).
- The start page and "Antworten" show how many agreed and declined, per event
  and as a list with CSV export.

**Important before real use:** permissions in Baukasten apply per app. Whoever
may open the participation page can also open the pages "Veranstaltungen" and
"Antworten" and thus sees who declined. For real consents, restrict the app to
the organisers. Pages can now be limited to groups ([Who sees a page](#who-sees-a-page)), but
that does not protect the data: also restrict read access to the table "Antworten"
([Who reads and changes a table](#who-reads-and-changes-a-table)). If the app is restricted to the
organisers, the guest link still works: public pages need no permissions for the
app, only that it is published.

## Quick start: your first app in 15 minutes

As an example you build an app for leave requests. You need the "Designer"
permission (see [Permissions](#permissions)). Prefer to be guided directly in the
interface? Start the [guided introduction](#guided-introduction-your-first-app).

**1. Create the app (1 minute).** On the start page click "Build a new app", or open
"Designer" in the top right and use "Create new". Enter the name *Leave* and an icon, for
example 🌴, then "Create app". You land on the app overview with three numbered boxes.

**2. Define the data (5 minutes).** In the box "1 Data: tables" create the table
*Requests*. It automatically gets the field "Label". On the right,
under "Add field", add these fields:

| Label | Type | Required |
|---|---|---|
| From | Date | yes |
| To | Date | yes |
| Days | Whole number | yes |
| Status | Choice, values: *open*, *approved*, *rejected* (one per line) | yes |

**3. Generate a page (1 minute).** Click "Generate a page from this table" at the
top. The page "Requests" now has a list with search, "New", "Edit" and
"Delete". "Open app" shows it the way users see it. Create two or three requests
to try it out.

**4. Design the start page (5 minutes).** Back in the Designer, open the page
"Start". In the page designer:

- remove the text block (click it, "Remove" on the right),
- put two *metrics* next to each other, width "½" each: "Requests total"
  (count) and "Days requested" (sum of the field *Days*),
- add a *donut chart* "By status", grouped by *Status*,
- "Save".

**5. Publish (1 minute).** In the app under "3 Settings and sharing", tick
"Published". Without a selection under "Groups", all signed-in people now see
the app; with a selection only members of those groups.

**6. Save a version (30 seconds).** Under "Versions", save a version with the
note *first draft*. If a later redesign goes wrong, "Restore" brings this state
back.

That's it. Next steps, if you like: a [script](#scripts) that checks the status
after saving, or the [API](#enabling-the-api) so that Excel or another program
can read the requests.

---

## 1. Using apps

### Signing in

Open the address of Baukasten. Depending on the setup you sign in with your
company account ("Sign in with company account", via Keycloak) or with a local
user name and password.

### Home page

After signing in you see a greeting with today's date, optionally your pinned
widgets (**My widgets**, loaded asynchronously; "+ Widget" opens an Android-style
picker grouped by app, with search and preview – one click pins a widget, "×"
removes it; **"Arrange"** moves widgets by dragging or with the arrows and sets their
width: ⅓, ½, ⅔ or full. "Done" saves the arrangement, "Cancel" discards it; on a
phone all widgets are stacked; you can choose from evaluations, lists, cards, checklists,
notices, queries, outputs and custom blocks) and your apps as tiles, each with its own color, the number of pages
and important notices (`notice` blocks) from its pages. You only see apps that
are published and shared with you; designers also see their drafts and an error
badge when scripts or data syncs failed.

- **Search:** the search field at the top finds apps and their pages; arrow keys select, Enter
  opens. **Ctrl+K** (Mac: ⌘K) jumps here from any page, on the start page "/" works too.
- **Favourites:** the star at the top right of a tile marks the app as a favourite; favourites
  come first.
- **New:** the "New" badge marks apps that have been added for you: newly created, installed,
  published or shared with you. It disappears as soon as you open the app, at the latest 14 days
  after you first saw it on the start page. On your first visit to the start page, all existing
  apps count as known.
- **Recently opened:** the last five apps you used, each with the page you opened last.
- **For designers:** **"Build a new app"** opens a small window right on the start
  page: enter name, icon and description, "Create app", and you land in the new app in
  the designer. Automations and apps from a file are still created on the designer overview (link
  in the window). **"Continue editing: ‹App›"** takes you straight to the app you
  last changed in the designer (last 90 days, only apps you may still edit). Merely opening an app
  does not count. If you have not changed anything yet, the button is missing. The full designer
  overview is reachable via "Designer" in the top bar.

  ![Window “Build a new app” on the start page](bilder/startseite-neue-app.png)
- **For me to do:** entries where you are in a field of type **Person** that are still open. An
  entry counts as done when a choice field shows "erledigt", "abgeschlossen", "geschlossen",
  "fertig", "storniert", "abgelehnt", "abgebrochen" (or done, closed, cancelled, rejected). You
  see at most eight, last changed first, and only from tables you may read.

![Search on the start page with results](bilder/startseite-suche.png)

Below the
tiles, **Quick access** leads to the handbook, your profile, the API
documentation and, for designers, custom blocks. A click on a tile opens the
app; the logo in the top left always takes you back.

### Working in an app

The pages of the app are listed at the top. What a page shows was decided by the
person who built the app. Typical are:

- **Lists:** entries with a search field. "New" creates an entry; "Edit" and
  "Delete" are at the end of each row, if allowed.
- **Forms:** capture new entries directly on the page. Required fields are
  checked when saving.
- **Evaluations:** metrics, charts (with click cross-filtering), line charts
  (optionally with ±1σ confidence band, threshold line and anomaly points),
  timelines, plus data-science blocks: **scatter / bubble plots** (with trendline,
  r and R²), **boxplots** (quantiles and outliers), **heatmaps / correlation
  matrices** and **spec charts** (Vega-Lite JSON on a table or `DataQuery`). They
  always calculate with the current data.
- **CSV export:** downloads the entries of a table for Excel, with all fields. If the page is
  currently filtered, only the filtered ones.
- **Tableau dashboards**, if your company uses Tableau.

### Language

The interface is available in German and English. Switch with "DE | EN" in the
top right; the choice is remembered. Without your own choice, your browser's
language applies. The Baukasten interface is translated; an app's contents
(page titles, field names, choices, block texts) appear in English only if its
designer has entered [translations](#translating-an-app). Entered data stays as
it was typed.

### Light and dark

The icon next to "DE | EN" switches the appearance: automatic (half circle,
follows the operating system), light (sun), dark (moon). The same is possible
in your profile under "Settings". The browser remembers the choice; it applies
to all pages, including the administration under `/admin/` and the API
documentation.

### Installing as an app

Baukasten can be installed like an app on a phone, tablet or PC: with its own icon
on the home screen, without an address bar, in its own window. Every page has
**"Install as app"** at the bottom.

- **Android (Chrome), Windows and macOS (Chrome, Edge):** the button opens the
  browser's install dialog.
- **iPhone and iPad:** in Safari tap the share icon and then "Add to Home
  Screen"; the button explains this.
- **Firefox:** via the browser menu, if Firefox offers it.

A real installation only works over **HTTPS**, i.e. with the address provided by
operations (e.g. `https://baukasten.example.com`). Over an `http` address on the
local network the browser only creates a shortcut. The installed app always shows
the current state; without a connection a "No connection" notice appears. App
data is not stored on the device.

### Page transitions

When switching pages, Baukasten fades smoothly: the header stays in place, the
marker under the active tab moves along, and the content slides in in reading
direction (forward to the right, back to the left). This works in Chrome, Edge
and Safari; other browsers switch without animation. If "reduce motion" is
switched on in the operating system, there is no animation.

### Tour

On the first visit, a short tour starts on important pages. The question mark in
the top right starts it again. Esc ends it.

### My profile

A click on your name in the top right opens your profile. It shows everything
that belongs to you:

- **Permissions:** how many apps you may use, whether you are a designer,
  whether you may open the administration (`/admin/`), and your groups. Groups
  that every person has automatically are marked "Default".
- **My apps:** all apps you may open and those you created yourself.
- **My API keys:** every key you created, with app, permissions and last use.
  You can delete your own keys here.
- **My scripts:** with the result of the last run and the latest errors, so you
  notice problems early.
- **My queries and blocks.**
- **Build apps with AI** (designers only): your personal AI access, see
  [Building apps with AI](#building-apps-with-ai-mcp-for-the-designer).
- **Settings:** language, appearance (light, dark, system), show tours again
  and, for a local account, change your password.

---

## 2. Building apps

The Designer is visible to people with the permission to use it (see
[Permissions](#permissions)). The link "Designer" is in the top right. In the
Designer you see apps you own or were invited to as a co-editor (see
[Co-editors](#owners-and-co-editors)).

### An app in three steps

1. **Create the app:** in the Designer enter name and icon, "Create".
2. **Define the data:** create a table (for example "Devices") and give it
   fields.
3. **Generate a page:** in the table click "Generate a page from this table". This
   immediately gives you a list with search, create, edit and delete.

Then adjust pages in the page designer and publish the app.

### Guided introduction: your first app

The guided introduction walks you through building a leave-request app in about
20 minutes, directly in Baukasten instead of only in the handbook. Start it in
the Designer ("New here? → Start introduction") or on the home page under quick
access ("Introduction").

A **companion** then sits in the bottom right corner. It blocks nothing; you work
as usual and it shows what comes next:

| # | Step | What you learn |
|---|---|---|
| 1 | create the app "Urlaub" (name and icon are pre-filled) | creating apps |
| 2 | create the table "Anträge" (requests) | tables |
| 3 | fields From, To (date), Days (number), Status (choice) | field types |
| 4 | generate a page from the table | ready-made list pages |
| 5 | enter two requests in the app | the app from the users' point of view |
| 6 | start page with a metric and a chart | page designer, evaluations |
| 7 | "after saving" script: calculate days, set status "offen" | scripts (code to copy is included) |
| 8 | publish | sharing |
| 9 | save a version | versions |

- **"Here"** jumps to the page where the step happens; there **"Show me
  where"** scrolls to the spot and makes it light up briefly.
- A step **ticks itself off** as soon as the app contains it. What counts is
  what is in the app, not which buttons you pressed. If you do things in a
  different order, you still move on.
- The practice app is the first app you create after starting. It is a normal
  app: keep it, change it or delete it.
- At the end the companion suggests next steps: translations, co-editors, API
  and MCP. "End introduction" hides it at any time; it can be restarted in the
  Designer.
- While the introduction runs, the short page tours do not start by themselves
  (the question mark in the top right still starts them).

### Tables and fields

A table describes one kind of entry. Each field is one piece of information per
entry. The first field serves as the entry's name, for example in references.

| Field type | Input | Note |
|---|---|---|
| Text | single line | up to 500 characters |
| Long text | multiple lines | |
| Formatted text (HTML) | HTML or Markdown | bold, lists, tables, links, images; sanitised when saved, embedded images are stored by Baukasten itself. Lists show the beginning as text, the detail view and the report feed show it formatted |
| Whole number | number without decimals | usable for sum and average |
| Decimal number | number with decimals | usable for sum and average |
| Date | date picker | usable for timeline and line chart |
| Yes/No | checkbox | |
| Choice | fixed values | one value per line under "Choices" |
| Email, Link | validated input | |
| Reference to a table | an entry of another table | choose the target table under "Refers to" |
| Photo | camera or image file | on a phone the camera opens; large photos are shrunk before upload, up to 5 MB (JPEG, PNG, GIF, WebP). Lists link the photo, cards and the detail view show it |
| Person | picker with search | an account in Baukasten; stores the user name, shows the full name. Whoever is in such a field sees the entry on the start page under "For me to do". With Keycloak only selectable after the person's first login |
| Checklist | per item OK, not OK or not applicable | see [Checklist and approval](#checklist-and-approval) |

Every field has a technical short name (for example `anschaffung`). It is
derived from the label, stays fixed afterwards and is used in the API and in
Python extensions. In the Designer it is shown in grey next to the label.

For every field you can also decide whether it appears **in lists** and **in
the form**. Fields that a script fills (for example a generated link) are
switched off in the form; their value is kept when editing. Fields of type
"Link" are clickable in lists. The order of the fields (↑ and ↓ in the table) also applies to columns
and the form. Only change a field's type while no data has been entered yet.

**Calculated fields (formula):** For numeric fields ("Whole number" and "Decimal
number") you can enter an arithmetic expression under **"Formula (optional)"**,
e.g. `preis * menge`, `round(ausschuss - prognose, 2)`, `abs(ist - soll)` or
`max(0, bestand - mindestbestand)`. Allowed are `+`, `-`, `*`, `/` and the
functions `round`, `abs`, `min` and `max` referencing the short names (`key`) of
other fields in the same table. The value is evaluated safely via the abstract
syntax tree (AST, without `eval`) whenever a record is saved (form, API, CSV import, script).
The field does not appear in the form. If a value is missing or the formula divides by 0, it stays empty.
If you add or change the formula later, existing entries are only recalculated the next time they are
saved.

**Calculating with dates:** In formulas, date fields count as days. A field of type
"Date" can have a formula itself, e.g. "Next due" = `letzte + intervall` (interval in
days) or "Next calibration" = `add_months(letzte, 12)` (the 31st becomes the last day
of a shorter month). A number field with `ende - start` gives the duration in days.
Values that change every day ("days since the last accident") are not formulas, as
formulas only run on save – use the metric "days since/until" instead (see
[Blocks](#blocks)).

Per table you can switch off whether entries may be created, edited or deleted.
This applies to the interface and to the API.

**Important:** if a field is deleted, it disappears from lists and forms; values
already entered stay stored. If a table is deleted, its entries are gone for
good.

**Default value:** under **"Default value (optional)"** you enter what a new form
already shows in the field. It is only a suggestion the person can change; the API, scripts and CSV
import do not set it. Use a fixed value (for a choice one of its values, for a reference the name of
the entry, for yes/no `ja` or `nein`) or one of these words (German, like the other keywords).
Photo and checklist have no default value.

| Word | Value | Field type |
|---|---|---|
| `heute` | today's date | Date |
| `schichttag` | the day the current shift started (at 2 am that is yesterday) | Date |
| `aktuelle-schicht` | name of the current shift, e.g. "Früh" | Text, choice, reference |
| `aktuelle-stunde` | the hour that has begun, e.g. "06:00" | Text, choice, reference |
| `meine-linie`, `meine-station` | this device's workplace, see [Shift and workplace](#shift-and-workplace) | Text, choice, reference |
| `ich` | the signed-in person | Person |

If a value is missing (no shift running, no workplace set) or is not among the choices, the field
stays empty. Values from the address (`?field=value`) take precedence and understand the same words.

### Checklist and approval

**"Checklist" field type:** check items as part of an entry, for example first-article inspection, 5S
rounds or shift handover. The items are either fixed at the field (under the choices, one per line)
or come from a table (under "Refers to"; its first field is the text).

- **Items per station:** if the item table and the form share a field with the same key, for example
  `station`, only items with that value and items without a value appear. Best pass the value in the
  address (`…/neu/?station=10`, e.g. from the "Scan" block). If someone changes the station in the
  form, nothing is saved; the matching list is shown instead.
- **Filling in:** "not OK" needs a remark. In a required field every item must be answered. If no
  items apply, a required field cannot be saved.
- **Evidence:** the item texts are stored with the entry; later changes to the items do not touch it.
- **Evaluating:** lists show "5 of 6 OK · 1 not OK", the detail view a table. Conditions, filters and
  charts use the status: `pruefung = nio`, `= io` or `= offen`. In Python scripts
  `checkliste_status(entry["pruefung"])` returns `"nio"`, `"io"` or `"offen"`.
- **API and scripts** send a list or, in short, `{"Check size": "io"}`; items not named then stay as
  they are. The AI chat never fills in checklists.
- **Not to be confused:** the "Checklist" *block* ticks off entries of a table (yes/no field). The
  *field type* records check results inside one entry.

**Approval by role:** at a choice field in the Designer (table → click the field → "Approval") you
decide who may set a value, e.g. "Released" only the group "Quality". For a new field the section
appears once it is saved with its choices.

| Setting | Effect |
|---|---|
| Groups | only their members set the value; none selected: everyone with write access |
| Four eyes | not the person who created the entry |
| Lock | while the value is set, only authorized people change, delete or reset the entry |

- The rules apply everywhere: form, Kanban, status bar, JavaScript, CSV import, AI chat, "Data" in the
  Designer and `/admin/`. App editors and administrators are **not** exempt; they need the group.
- **API and MCP keys and guests** can never set protected values or change locked entries. Tables with
  rules cannot be filled from a data source.
- **Python scripts of the app may do anything**, including approve. They run with the rights of the
  app, not of the person. A button script that approves must check by itself, e.g.
  `if "Quality" not in user["groups"]: raise ScriptError("Quality only")`.
- The evidence (who set the value and when) appears below the status bar, in the detail view and in
  the form. It cannot be changed.
- If an entry has no creator (API, guest), "four eyes" has no effect.
- A group that does not exist authorizes nobody. Renaming a team updates the rules; for Keycloak
  groups adjust the rule in the Designer.
- App editors can change the rules. The audit log records it. A field with rules can only be deleted
  after its rules are removed.
- **Versions and files:** if a restored state drops or changes rules, a notice says so and the audit log
  records it. The AI access may not restore such states and may not add rules to existing fields.
- **Form left open for long:** if someone has approved in the meantime and you only change other fields,
  the approval stays; a message names the current value. If you pick another value yourself, it counts,
  provided you may set it.
- In `/admin/` only the choices count in such fields, spelled exactly. Type and choices are changed only
  in the Designer.

### Page designer

On the left you pick blocks, in the middle you arrange them, on the right you
configure the selected block.

- **Add:** drag a block onto the page or click it.
- **Move:** drag a block to another place on the page, or use "Move forward" /
  "Move back" on the right.
- **Duplicate and remove:** on the right, for the selected block. The copy is placed right after it.
  A step cannot be undone; before saving, "Discard" when switching pages or reloading brings back the
  saved state.
- **Keyboard:** the arrow keys go from block to block, Enter selects, `Alt` + arrow key moves,
  `Del` removes, `Esc` clears the selection, `Ctrl+S` saves.
- **Width:** a page has twelve columns. Blocks take a quarter, a third, half,
  two thirds or the full width. On narrow screens they are stacked.
- **Refresh automatically:** every block can reload itself on the open page, from "every 10 seconds"
  to "every 5 minutes". The default is "Off".
- **Preview:** the canvas shows every block with real data before you save.
- **Save:** changes only apply after "Save". "Preview" opens the whole page in a
  new tab, with your unsaved changes. A notice at the top marks it as a preview.
  Nothing is saved or published, and the preview is view-only: forms, buttons and
  page scripts are switched off. To see what users see right now, open the page itself.
- **Not saved?** Your browser remembers the title and the blocks. The next time you open the page, the
  designer offers "Restore" or "Discard". If someone else has saved the page in the meantime, saving
  is refused until you reload.
- **"Show in menu":** without the tick the page is missing from the menu and from the "Page tiles",
  for example because it is only opened from a list. This does not protect it, the link still works.
- **Display:** "Shopfloor" in the bar at the top shows the page large, for line
  PCs, terminals and phones (see [Shop floor](#shop-floor-scanning-photos-large-display)).
- **Switch page:** if the app has several pages, a list of all pages sits at the
  top next to "Back to …". It takes you straight to another page without going
  back to the app overview. If you haven't saved yet, the designer asks first:
  "Save and switch", "Discard" or "Stay here".

![Page designer: blocks on the left, the page with real data in the middle, settings on the right](bilder/designer-hell.png)

![Preview with unsaved changes, marked as preview](bilder/designer-vorschau-entwurf.png)

### Shop floor: scanning, photos, large display

For apps used right at the production line: line PCs, terminals with a hand
scanner, or phones.

- **"Shopfloor" display** (page designer, top): large text, buttons and input
  fields at least 52 pixels high, large checkboxes, nothing depends on mouse
  hover. Usable with gloves. Forms opened from such a page are large as well.
- **"Scan" block:** the input has focus right away. Hand scanners act
  like a keyboard: scan, the scanner presses Enter, done. On a phone (Chrome,
  over HTTPS) a "Camera" button appears as well. Settings:
  - *Field with the code:* text, number, choice or reference. For a reference
    the code is looked up in the name (first field) of the linked table, e.g.
    the vehicle number "STP-01". Case does not matter; control characters from
    DataMatrix codes are removed.
  - *After scanning:* "Open entry" (the entry's form, or a target page with
    `?id=…`; several matches filter the list) or "Create a new entry with the
    code filled in".
  - *Target page:* besides `?id=…` it also gets the scanned code as `code=…`. A
    list with the condition `Part ID = {code}` then shows everything about that
    part. With "also open the target page if nothing was found" it opens for an
    unknown code as well, then only with `code=…`.
  - *Create unknown codes:* if "Open entry" finds nothing, the form for a new entry with the code
    appears.
  - *Further defaults:* e.g. `datum=heute; schicht=aktuelle-schicht`. The words
    for default values apply (see [Tables and fields](#tables-and-fields)).
  - Permissions as usual: whoever may not read the table cannot scan; the
    forms check creating and editing.
- **"Photo" field type:** see the field table above. Photos are stored in the
  database like images in formatted text; whoever may use the app can see them.
  API and scripts can send a photo as `data:image/jpeg;base64,…`.
- **Examples:** the plant apps "Fehlerteile & Sperrung", "Stunden-Tafel" and
  "Fahrzeug-Tagescheck" (`python manage.py beispiel_werk`).

<img src="bilder/shopfloor-handy.png" alt="Shop-floor page on a phone: scan a part and report it" width="320">

![Deciding on defective parts: key figures and entries by status](bilder/shopfloor-entscheiden.png)

### Shift and workplace

**Shift model.** Administrators enter one shift per line under `/admin/` → Settings → "Shift
model". Without an entry this applies:

```
Früh=06:00-14:00
Spät=14:00-22:00
Nacht=22:00-06:00
```

The model is the same for all apps and every day. Gaps are allowed (then no shift is running),
overlaps are not. The **shift day** is the day the shift starts: what the night shift records at
2 am belongs to the day before.

**"Workplace" block.** It shows "This workplace: Line … · Station …" and lets you
choose both, once when setting up the line PC. The choices come from a field of your app (choice
or reference, e.g. "Line" in the table "Reports"). The workplace is remembered **in the browser**,
not with the person: it applies to every shift at this device and in all apps. Paired devices
bring their own workplace; there the block only displays it.

**Together:** fields with the default `meine-linie` and `aktuelle-schicht` fill themselves, and a
list with `Line = my-line` shows only that line's entries at every line, with a single page for all
lines. The workplace is a convenience, not access control: whoever may read the table can change it.

### Boards: screens on the shop floor

A **board** is a screen at the line that shows pages without anyone signing in:
full screen, in turn, view only. The pages do not have to be public, and should
not be. The whole concept with pictures, troubleshooting and a checklist for the
first screen: [Boards](TAFELN.en.md).

1. **Create a device:** Designer → **Devices**, enter a name and the location.
2. **Release pages:** tick the pages; the number sets the order. You can choose
   pages of the apps you may edit. Notes below each page say what differs on a
   board. Page change: 5 to 3600 seconds.
3. **Pair:** "Create new code", open `/tafel/` on the screen, type the code. It
   is valid for 15 minutes and once. The pairing lasts until you revoke it or the
   device is off for more than a year.

The board picks a text size so that the page fits without scrolling if possible; longer pages are shown section by section.
So keep board pages short: a few key figures, short lists. The footer shows the Baukasten logo with app and page on the left,
page number and clock on the right. The narrow bar above it fills up until the next page change. If the network fails,
the last picture stays and "No connection since …" appears above it.

What a board may and may not do:

- **Only released pages** of published apps, never pages marked "App owner only".
  Tables that only certain groups may read stay locked.
- **Tables of other apps** with their photos only if they are
  [shared](#master-data-for-several-apps) with the app of the page. Names behind references appear
  if the table behind them is shared too.
- **Change nothing.** Buttons, forms and filters are missing. Python scripts of
  the page run read-only and without `session`, JavaScript scripts not at all.
- **External websites for viewing only:** a page with the "Embed" block shows someone else's website, filling the
  screen if it is alone on the page (the height you set is then ignored). Clicks and keys do not reach it, and signing in does not work. Operations approve the
  host in `EMBED_HOSTS`. If the website forbids embedding, the board shows the reason:
  [Showing external websites](TAFELN.en.md#showing-external-websites).
- **No performance of individual people**, not even through names in a list.
  Everyone on the shop floor can read along.

**Revoke access** (or switching "Active" off) takes effect at once; the screen
notices within 20 seconds. A device is managed by the person who created it and
by administrators. Anyone who edits an app also sees other people's boards showing
its pages under "Devices" and can withdraw the release. Pairing, revoking and
releases are recorded in the audit log.

**Board mode for signed-in people:** below every page there is "Board mode" (or
add `?ansicht=tafel` to the address): the same page in full screen without header
and footer, with your permissions and usable. Leave it with "Leave board mode" or `Esc`.

### Who sees a page

At the top of the page designer it says **"Visible to: everyone"**. A click
opens the list of groups. With nothing ticked, everyone who may use the app sees
the page. With groups ticked, only their members see it, e.g. the page "Costs"
only for the group "Controlling".

- For everyone else the page is missing from the menu, page links and the
  widgets on the home page; opening it directly is refused (error 403). If the
  first page is locked, the app opens with the first page the person may see.
- Whoever is refused sees the page "You don't have permission for this". It
  names the app and who looks after it, and leads back to the app (if the
  person may use it) or to the home page.
- The owner, co-editors and administrators always see all pages, except those
  marked "App owner only" (see below).
- A public page ("Reachable without signing in") is visible to anyone; the groups
  do not matter then.
- **App owner only:** this tick sits at the very top of the list, e.g. for a
  review or admin page. Then only the app owner and administrators see the
  page, co-editors don't. The groups don't apply, and the page is never
  reachable without sign-in. For everyone else the same applies as above
  (missing from the menu, error 403 when opened); in the designer co-editors
  can't open the page either, it is listed there with 🔒 and "owner only". Only
  the owner and administrators can set or clear the tick, also when restoring a
  version or file. In the text form it is `nur-eigentümer: ja`.
- **Important:** this protects the page, not the data. Whoever may use the app
  still reaches its tables through other pages and the export. The data itself
  is protected by [table permissions](#who-reads-and-changes-a-table).

### Who reads and changes a table

The settings of a table (Designer → table) have two lists of groups:

- **May read:** who may see entries, in lists, figures, charts, calendars and
  all other blocks, in the edit form and in the CSV export. Everyone else sees
  the note "You lack permission for the table …" instead of the block; export
  and editing are refused (error 403).
- **May change:** who may create, edit and delete entries (on top of the
  switches "Creating allowed" etc.). Whoever may only read sees no buttons to
  create, edit or delete.

With nothing ticked, it applies to everyone who may use the app. Editors of the
app may always do everything.

- **Create without reading:** a form needs only the right to change. So anyone
  can send a report that only, e.g., Controlling may read. Editing or deleting
  existing entries needs both rights.
- **Guests** on public pages belong to no group: they do not see restricted
  tables, and forms only work when "May change" is empty.
- **JavaScript scripts** run with the rights of the signed-in person and follow
  the table permissions.
- **Not restricted** are Python scripts, saved SQL queries and API keys. Editors
  create them, and they run with the editors' rights. A query reading a
  protected table therefore belongs on a page only the right groups can see.
- References to an entry of a protected table still show its name.

### Master data for several apps

Maintain lines, machines or stations once and use them in other apps, including
for a figure on a board.

1. **Share:** in the app that owns the table, Designer → table → "Share with other
   apps (read only)", tick the apps. You can choose apps you may edit yourself.
2. **Use:** in the other app, blocks and the field type "Reference to a table" offer
   the table as "App › Table". In scripts it is `app.table("plant:lines")` (short
   names of app and table).

What applies:

- The other app **only reads**. Creating, changing, deleting, importing and CSV
  export work only in the app that owns the table. The other app's API and MCP do
  not return it.
- Whoever may use the other app sees the entries there, even without access to the
  first app. The table's "May read" still applies. Guests of public pages never
  see them.
- If the table itself refers to another table, that name appears only if that
  table is shared too, otherwise "#12".
- **Sharing withdrawn or app deleted:** blocks show a notice, references keep their
  value and show "#12" instead of the name. "Used by" tells you beforehand which
  apps are affected.
- Sharing is not part of versions and files. A duplicated or imported app needs
  its own sharing; until then a warning lists what stays empty. After that the
  references work again by themselves.

### Public pages

At the top of the page designer, the tick **"Reachable without signing in"** makes
a page public: anyone with the link can open it, even without an account and
without permissions for the app. Use it for registration forms, surveys or
consents from external people. The app's page list then shows "public".

What guests may and may not do:

- **Only this page.** All other pages of the app lead to the sign-in; the menu
  only shows public pages to guests.
- **Forms** on the page may be submitted: the entry is stored in the form's
  table (if "creating allowed" is on). Editing, deleting and CSV export remain
  reserved for signed-in people.
- **Script buttons** on the page may be triggered. Scripts receive
  `user = None` for guests; validate input in the script itself. JavaScript
  scripts do not work for guests.
- **Careful with data:** lists, cards, metrics, charts and queries on a public
  page show their data to everyone. The Designer warns as soon as the tick is
  set.
- The app must be published. At most 120 requests per minute and address are
  possible (`PUBLIC_RATE`).

**Input for scripts.** The block **Input field** (group "Scripts") has a name,
for example `firstname`. When someone clicks a script button on the same page,
all input fields are sent along; the script reads them as `params["firstname"]`.
The browser already checks required fields. Values from the address
(`?firstname=Ada`) pre-fill the field.

**Recognising visitors without an account.** Scripts have `session`, a small
store per visitor and app that survives page loads (session cookie, guests
included). A button script remembers, for example, `session["answer"] = new["id"]`;
the page script then shows the stored answer after a reload and hides the
inputs. This prevents duplicate entries from clicking twice. The store only
applies in this browser.

**Secret links.** For pages like "Gast" in the example app that should only work
with a specific link: create a random code with `token()` in a script, store it
on the entry, append it to the link as `?code=…` and check it on the page with
`app.table("…").first(gast_code=params["code"])`.

### Blocks

| Group | Block | Purpose |
|---|---|---|
| Content | Heading | title in three sizes, optionally with a subtitle |
| | Text | paragraph with line breaks |
| | Notice | coloured box: information, success, warning, important |
| | Image | image from an https address or from `/static/` |
| | Greeting | "Hello <name>" with date |
| | Expandable section | a heading that expands a text when clicked, e.g. for questions and answers |
| Data | List | table with search, paging, create, edit, delete; optionally sorted by a field (e.g. highest first), with selected columns in your own order and with a page that an entry opens (`?id=…&code=<name>`). "CSV import" sits next to "New" |
| | Cards | the same entries as cards, with the same sorting and target page; the first field is the heading, plus up to four more fields shown "in lists" and the first photo |
| | Form | capture a new entry directly on the page |
| | CSV export | download the entries of a table with all fields; a filter on the page applies as well |
| | CSV import | load entries from a CSV file into the table, with preview, see [below](#csv-import) |
| | Scan | capture a code with a hand scanner or the phone camera, then open the entry or create a new one with the code, see [Shop floor](#shop-floor-scanning-photos-large-display) |
| | Search box | quick search on a field, optionally jumping to a target page; filters there like the filter bar |
| | Workplace | show and set the line and station of this device, see [Shift and workplace](#shift-and-workplace) |
| | Detail view | all fields of a single entry (`?id=…`), including those hidden in lists and forms, e.g. as the target page of a list; long text spans the full width and keeps its line breaks |
| | Related list | entries of another table that refer to the current entry (`?id=…`) |
| | Filter bar | up to four fields to filter by; applies to all blocks of the same table on the page, see [Filtering](#filtering) |
| | Report feed | entries with formatted text as a timeline, newest first, with a quick filter by source (e.g. agent), see [Reports from n8n, Teams and Copilot](#reports-from-n8n-teams-and-copilot) |
| | Slider | one slider per entry that changes a number field right away (e.g. progress in %), with range and step |
| Planning | Shift planning | assign entries (e.g. staff) to targets (e.g. shifts) by drag and drop, per day; with capacity, groups with priority and confirmations, see [Planning with drag and drop](#planning-with-drag-and-drop) |
| | Week overview | assignments and capacity per target and day of a week, coloured by open, full, overbooked; a click opens the day’s planning |
| | Kanban board | move entries between the values of a choice field (e.g. status) by drag and drop, optionally with a maximum per column |
| | Calendar | monthly view by a date field, optionally with an end date (several days) and colour by a choice field; “+” creates an entry for that day |
| | Checklist | tick a yes/no field, with progress; done items can be hidden |
| | Gantt chart | entries as bars between start and end date over four weeks, optionally grouped and coloured |
| | Status bar | progress and approval steps of an entry (`?id=…`) by a choice field; a click on a step sets the value if you may edit |
| Evaluation | Key figure | count, sum, average or "days since the last / until the next date", optionally with a unit, traffic light (yellow/red from, "what is bad?") and comparison with the previous period (e.g. this week against last week, with trend arrow). With a comparison, the number itself also counts only the last days you set |
| | Progress | value relative to a target |
| | Bar chart | count, sum or average per value of a field, as a ranking or in the order of the choices (e.g. hours of a shift); optionally with a comparison value per bar (mark, e.g. target) or as Pareto with cumulative share. Shows the 12 largest values, in the order of the choices up to 24 |
| | Donut chart | shares of the five most frequent values, the rest as "Other" |
| | Pivot table | pivot summary: count, sum or average by a row and a column field |
| | Timeline | entries per month, by a date field or the creation date |
| | Line chart | count, sum or average per day, week or month as a line, optionally with confidence band (±1σ), threshold and anomaly markers; with an upper and a lower limit it becomes a control chart (UCL/LCL), points outside are marked red |
| | Scatter plot | X/Y numeric fields (or live query) with bubble size, colour groups, trendline, Pearson r and R² |
| | Boxplot & distribution | median, quartiles (Q1, Q3), mean, whiskers and 1.5 × IQR outliers, optionally grouped |
| | Heatmap & correlation | Pearson correlation matrix across all numeric fields or colour-coded crosstab |
| | Histogram & drift | frequency distribution in 3–20 intervals (bins) with optional group comparison and **Population Stability Index (PSI)** for data drift detection |
| | Spec chart (Vega-Lite) | bars, line, area or points from a table or live query. The "Chart assistant" sets chart type, axes and calculation (also median, minimum, maximum) by selection; below it you can edit the JSON specification (`mark`, `encoding`) by hand |
| Navigation | Button | opens a page or a link, or runs a script or Python action |
| | Page tiles | tiles for all pages of the app |
| Layout | Divider, Spacer | structure the page |
| Integration | Web request | fetches JSON from an allowed address and shows it |
| | AI chat | chat window with an AI model (LiteLLM, model farm …) that can look things up in the app's tables with the person's rights and suggest entries to save, see [AI chat](#ai-chat) |
| | Database query | live data from a data source, see [below](#data-from-databases-and-databricks) |
| | Embed | dashboard or page of another system (Power BI, Grafana …) in an iframe, only from hosts in `EMBED_HOSTS`; plugins add further providers. On boards [for viewing only](TAFELN.en.md#showing-external-websites) |
| | Tableau view | embeds a dashboard from your Tableau Server or Tableau Cloud, optionally with filters from the address (see [Tableau](#tableau)) |
| Scripts | Output | shows values, text or tables that a script sets |
| | Input field | text, email, number, long text, slider, date, choice or yes/no that a script button sends along (`params["…"]`; yes/no as `"1"` or empty) |
| Custom blocks | see below | |

**Reading values:** Point at a bar, pie segment, point or cell of a chart with the mouse and a
box shows the label and exact value (with unit, if set). On tablets and phones, tap; tap elsewhere
to close it. With the keyboard, Tab moves to the chart, the arrow keys step through the values,
Esc closes.

![Line chart with a box showing date and value](bilder/tooltip-linie-hell.png)

**Many entries:** Some blocks show only part of a large table, mostly without a notice. Checklist, slider
and Gantt chart take the 200 oldest matching entries, the Kanban board the 500 oldest, calendar and pivot
table the 2,000 oldest. New entries are then missing. Narrow such blocks down with a condition, for example
`Status != Done` (see [Filtering](#filtering)). Scatter plot and spec chart calculate with the 500 newest
entries, boxplot, heatmap and histogram with the 1,000 newest.

#### CSV import

- **File:** UTF-8 (in Excel "CSV UTF-8"), separated by semicolon, comma or tab, first row with the column
  names, at most 2 MB and 2,000 rows.
- **Mapping:** columns named like a field (label or short name) are already mapped. Everything set to
  "— ignore —" is left out.
- **Values:** dates as `2026-12-24` or `24.12.2026`, decimal numbers with comma or point, also with
  thousands separators (`1.234,50` or `1,234.50`). A single separator is the decimal one: `1.234` is 1.234, not 1234. Yes/no as `yes`/`no` or `1`/`0`, references by name or number of the entry,
  persons by user name.
- **Always new entries:** the import does not change existing ones. Loading the same file twice gives you
  everything twice.
- **Errors:** one invalid row aborts the entire import, unless you tick "Skip invalid rows".
- **Afterwards:** formulas are calculated. "After saving" scripts and webhooks do not run on import.

A CSV export is not a backup and cannot always be loaded again: persons appear with
their display name, dates in the English interface as `12/24/2026`, formatted text is shortened and photos only appear as "📷 Photo".

### Filtering

The **Filter bar** shows an input for up to four fields of a table: choice and
reference fields as a list, yes/no as yes/no, dates as a from–to range, text as
“contains”. A change filters right away. The filter is part of the address, e.g.
`?aufgaben.status=Offen&aufgaben.faellig.von=2026-11-01`, so it can be shared as a
link. It applies to **all** blocks of the same table on the page: list, cards, key
figure, progress, charts, timeline, line chart, pivot table, Kanban board, calendar, Gantt chart,
checklist, sliders, related list, report feed and CSV export. Other parameters of the address are kept
when filtering.

**Filtering by click:** a click on a bar, a legend entry of a donut chart or scatter plot, a group in the
boxplot or a row of the heatmap sets the same filter for the whole page. A second click removes it.

**Fixed condition per block:** List, cards, key figure, progress, the charts (except spec chart),
pivot table, Kanban board, calendar, Gantt chart, checklist, sliders and report feed have the setting
**"Only entries that match"**. One condition per line, all must match. Up to 50 lines are allowed;
with more, the block shows an error instead of data:

```
Status != Erledigt
Fällig < today
```

Fields by label or short name; comparisons `=`, `!=`, `<`, `<=`, `>`, `>=`,
`contains`, `is empty`, `is not empty`. `=` and `!=` take several values separated by
commas. The right side may also be another field (`Stock < Minimum stock`). Date words:
`today`, `weekstart`, `monthstart`, `quarterstart`, `yearstart` (German: `heute`,
`wochenanfang` …), each with `+N`/`-N` days (`today+7`). Yes/no fields with
`yes`/`no` (`ja`/`nein`). The condition only applies to its block; the filter bar
comes on top.

Shift, workplace and address are available as well:

| Condition | shows |
|---|---|
| `Date >= shiftstart` | from the shift day of the current shift (in a gap: the last one); also `shiftstart-1` |
| `Shift = current-shift` | the current shift |
| `Line = my-line`, `Station = my-station` | this device's [workplace](#shift-and-workplace) |
| `Part ID = {code}` | the parameter `?code=…` from the page's address |

The German words (`schichtbeginn`, `aktuelle-schicht`, `meine-linie`, `meine-station`) work too.
Shift name, line and station are for text, choice and reference; references compare the name (first
field) of the entry. For a reference, `{id}` is the entry's number, any other parameter its name. If such
a value is missing, the line matches nothing, even with `!=`; if no workplace is set, the block says where
to set it. Text from the address is only compared, never read as a condition. This is not access
control: anyone can change the address.

A **“New” link can prefill fields**: `…/t/<table>/neu/?faellig=2026-12-24` fills in
the field “faellig” in the form (this is what the “+” in the calendar does). A “Form” block
takes `?field=value` from its page's address in the same way.

### Planning with drag and drop

The blocks of the **Planning** group work with tables you create yourself. In the
example “Personaleinsatz” (`python manage.py beispiel_einsatzplanung`):

| Role | Example | needs |
|---|---|---|
| Source: who is scheduled | staff (Mitarbeitende) | a name field; optionally extra info and a yes/no field “active” |
| Target: where to | shifts (early, late, night per line) | a number field for the capacity; optionally a reference to a group |
| Group with priority | lines (Linien) | a number field “priority” (1 = most important) |
| Assignment | shifts worked (Einsätze) | reference to the source, reference to the target, optionally a date |

With a date, **Shift planning** plans per day (browse at the top right, address
`?datum=2026-11-19`); the targets are then templates that apply every day. Without
a date the assignment is permanent, e.g. “who belongs to which team”.

- **Schedule:** drag an entry from the list on the left onto a target. Without a
  mouse (phone, keyboard): tap the entry or select it with Enter, then
  “Schedule here”.
- **Move:** drag a scheduled name onto another target.
- **Remove:** × next to the name, or drag the name back into the list on the left.
- **Confirmations** in a dialog, configurable on the block:
  - The target is already full. “When a target is already full”: *Ask*
    (default), *Prevent* or *Allow*.
  - The person is already scheduled elsewhere on the same day.
  - A group with a higher priority still has open places.

  Scheduling someone into the same target twice is never possible.

Groups are sorted by priority (priority 1 at the top). You choose the fields for
capacity, group and priority in the page designer; for the priority it offers the
fields of the table the group field refers to.

The **Week overview** uses the same settings and shows “scheduled / capacity” per
target and day: red when unstaffed or overbooked, yellow when partly staffed, green
when full. Totals per day are at the bottom, utilisation, open and overbooked
places at the top. With “Clicking a cell opens this page”, a click leads to the
day’s planning.

The **Kanban board** shows entries in columns by the values of a choice field.
Moving a card changes the value. With “Maximum cards per column” Baukasten asks
for confirmation when a column is full.

Saving uses the person’s permissions: if creating, editing or deleting is
switched off in the assignment table, scheduling, moving or removing doesn’t work
either. Everything appears in the audit log. In the designer preview the blocks
are view-only.

### Custom blocks

If the built-in blocks are not enough, there are two ways without programming.
Both are under **Designer → Custom blocks**; the results are available in the
page designer of all apps.

**Templates** are pre-configured standard blocks. Configure a block in the page
designer, enter a name on the right under "Reuse" and click "Save as template".
The template appears on the left under "Templates". Inserting it creates an
independent copy: later changes on a page do not change the template, and vice
versa. In another app you choose the table and fields again.

**HTML blocks** consist of your own HTML and settings you define yourself:

- *Settings:* one per line in the format `Label = default value` (optionally typed:
  `Label : number = 5`, `checkbox`, `textarea` or `select(a, b)`) or as a JSON list.
  Each setting becomes an input field in the page designer.
- *HTML:* wherever `{{ label }}` appears, the configured value is inserted
  later. The placeholder is the label in lower case, spaces become underscores
  (`Contact Person` → `{{ contact_person }}`). In the editor you can click
  placeholders to insert them, use starter snippets, and inspect the live preview
  including security-sanitization notices.
- *Always available:* `{{ nutzer }}` (signed-in person), `{{ app }}` (name of
  the app), `{{ datum }}` (today's date).

Unlike a template, an HTML block stays linked: if you change its HTML, all pages that use it change. If
you delete it, these pages no longer show it.

Example:

```
Settings:
  Title = Maintenance
  Text = On Friday the system is unavailable from 4 pm.

HTML:
  <div class="card">
    <h3>{{ title }}</h3>
    <p>{{ text }}</p>
  </div>
```

For security, the HTML is cleaned when saving and on every display. Common tags
are allowed (`div`, `span`, `p`, `h1`–`h4`, `strong`, `em`, `ul`, `ol`, `li`,
`a`, `img`, `table` and related) with the attributes `class`, `title`, `style`,
`href` for links, `src` and `alt` for images. Removed are scripts, event
attributes such as `onclick`, embedded foreign content (`iframe`) and addresses
that do not start with `https://`, `/`, `mailto:` or `#`. Configured values are
always inserted as text, never as HTML.

You can reuse the interface's classes, for example `card`, `btn`,
`btn-secondary`, `muted`, `small`, `badge`, `notice`.

If you need more (query data, calculate), write a block in Python, see
[Python extensions](#python-extensions).

### Publishing and sharing

In the app's settings:

- **Published:** users only see the app once this is ticked. Before that it is
  a draft and visible only to its designers.
- **Groups:** without a selection, all signed-in users may use the app. With a
  selection, only members of those groups. With Keycloak, the groups come from
  there; [teams](#teams) you maintain yourselves in Baukasten and select here the same way.

### Owners and co-editors

Whoever creates an app is its **owner**. In the app's Designer, section
"Co-editors":

- The owner invites designers or adds a whole group. To invite someone, type
  two letters of their name, user name or email and pick the person from the
  list; typing the user name directly still works. The list only shows people
  who can be invited (designer permission, plus automator for automations), and
  only the owner and administrators get to see it. With Keycloak sign-in an
  account exists only after the first sign-in to Baukasten: people who have
  never signed in are not in the list and need to sign in once first. Invited
  people need the designer permission; group members without it cannot edit the
  app.
- Co-editors may change the app, with these exceptions: only the owner and
  administrators (superusers) change the list of co-editors, protection class and
  data owner, the AI models and the tick "App owner only" on pages, empty a whole
  table and delete the app.
- Other designers do not see the app in the Designer. They may use it like
  everyone else once it is published and shared with their group.
- Apps without an owner (created before this feature, or whose owner's account
  was deleted) stay open to all designers, including deleting them. Any designer
  can take such an app over with "Take over app"; afterwards others need an
  invitation.
- Administrators change the owner under `/admin/` → Apps.

![Inviting co-editors: picker with search](bilder/mitbearbeiter-auswahl.png)

### Teams

Groups from Keycloak (oneIdm) can only be changed by IT, and Baukasten takes them over again on
every sign-in. For fine-grained permissions within an app there are therefore **teams**: groups
whose members you maintain yourselves in Baukasten, without a request. Sign-in leaves teams alone.

- **Create:** designers under **Teams** (Designer home page or `/teams/`), with a name and a short
  description. Whoever creates a team is **responsible** for it. A team cannot take the name of a
  group that already exists (including one from Keycloak), nor the names of the groups with a
  special role ("Baukasten-Designer", "Automatisierer", default groups such as "Viewer").
- **Maintain members:** the responsible person, their **deputy** and administrators. Type two
  letters and pick the person from the list; people who have never signed in appear only after
  their first sign-in.
- **Rename, hand over, delete:** only the responsible person and administrators. The deputy only
  maintains members. If the responsible person has left, administrators set a new one under
  `/admin/` → Group origins.
- **Use:** a team is a group like any other. Select it wherever groups are selected: the app's
  groups, "Visible to" of a page, read and write groups of a table, co-editor group,
  [approval rules](#checklist-and-approval) of a choice field. The team page shows where the team
  has permissions.
- **Deleting** is only possible once the team is no longer used anywhere. Otherwise an app shared
  only with the team would suddenly be open to everyone.
- **Audit log:** every change (member added or removed, responsible person changed, renamed,
  deleted) is recorded as "share" in the audit log; the team page shows the latest entries, all of
  them are under `/admin/` → Audit log.
- **Same name in Keycloak:** if Keycloak sends a group with exactly the same name as a team, the
  person does **not** join the team. The only way into a team is the team page.
- In the profile, every group that is a team is marked "Team".

### Protection class and data owner

Every app has a **protection class** (SC1, SC2 or SC3) and a **data owner**: the person from the
business side who is responsible for the data and for who sees it. This can be the owner of the app
herself. Both are shown in the app's Designer in the card **Protection class and data owner**. No
rules yet: the protection class is recorded and displayed, it does not block anything. What will
apply per class later is described in the [permissions concept](RECHTE_UND_SCHUTZKLASSEN.md) (German).

- **New apps:** when creating an app (Designer and the "Build a new app" dialog on the home page)
  the protection class is required, **SC2** is preselected.
- **Existing apps** are SC1 and show "Please classify" until someone saves the classification.
  Imported apps take the protection class from the file and also show "Please classify"; a copy
  keeps the classification and data owner of the original.
- **Effective protection class:** the maximum of the app's own classification and the
  [data sources](#data-from-databases-and-databricks) its queries or scripts
  (`db.query("source", …)`) use. Adding an SC2 source makes
  the app SC2; the card shows which source raises it.
- **Who changes it:** the owner and administrators (as with co-editors). Only administrators
  (superusers) can set an app to **SC3**, also when creating it.
  **Downgrading** requires a reason, which is recorded in
  the audit log.
- Versions and exports contain the protection class, not the data owner. Restoring a version or
  loading a definition does not change the protection class.

### Translating an app

You build an app in one language, the source language (German). For every other
interface language (currently English) you enter translations; whoever switches
to **EN** at the top then also sees the app in English.

1. In the app's Designer, section "Translations", click **Edit translations**.
2. The page automatically lists all texts of the app: app name and description,
   tables, field labels, choices, fixed check items, page titles and the texts of blocks
   (headings, notices, labels, buttons). Next to each text it says where it
   occurs.
3. Enter the translation and save. Empty fields show the original text. "Only
   show missing translations" hides what is done.

Good to know:

- **Same text, same translation.** If "Status" occurs in three places, one
  translation is enough.
- **Text changed, translation gone.** If someone changes the original text, the
  translation is missing until it is entered again.
- **Data stays as it is.** A choice "Zustimmung" stays "Zustimmung" in the
  database, the API, the CSV export and in scripts; only the display and the
  form show "Consent". Filters and scripts work the same in every language.
- **Not translated** are entered data (for example the title of an event),
  texts set by scripts (`ui.set`, `message`), custom HTML blocks and the
  Designer itself. In Python scripts, `app.t("Text")` helps;
  `user["language"]` tells which language the person chose.
- **For translators without Designer access:** "Download as CSV", fill in the
  `en` column in Excel, upload it again under "Import CSV". Only filled cells for
  texts that exist in the app are taken over.
- **Let an AI enter them:** With an [AI access](#building-apps-with-ai-mcp-for-the-designer), Claude Code for
  example translates one app or all your apps in one go. Ask for something like: "Enter the missing English translations
  in all my apps." Existing translations stay; they are only replaced if you explicitly ask for it. The
  translations take effect immediately, in published apps too, so have a quick look at **EN** afterwards.
- **Not in the list** are plain numbers and symbols (`%`) and settings that Baukasten
  evaluates: conditions, column lists, limits, prefilled values.
- Translations are part of versions and app exports.

### Versions

A version records the **structure** of an app: settings, tables, fields, pages,
scripts, queries and translations. The entered data is not part of it, nor are co-editors,
API keys, subscriptions, AI models, the data owner and the sharing with boards and other
apps.

- **Save:** in the app under "Versions", optionally enter a note and click
  "Save version". Versions are numbered consecutively.
- **Inspect differences (version diff):** below each saved version, "differences
  to the current state" expands to list all changes (`+` restored, `−` removed,
  `~` modified — for tables, fields, pages, scripts and queries).
- **Restore:** brings settings, fields and pages back to the saved state.
  Before that, the current state is automatically saved as a new version, so
  going back can itself be undone. Who may use the app stays as it is.
- **Data is kept:** entries are never deleted. Tables that did not exist in the
  old version remain with their data; Baukasten points this out. Fields that
  did not exist then disappear from the interface, their values stay stored.
- **Download and import:** "Download" delivers the version as a file. On the
  Designer's start page, "Create app from file" creates a new app from it, for
  example to move an app from the test to the production environment. The new
  app is a draft at first. A file may be at most 5 MB.
- **Groups in the file:** The file names the groups of the app, its pages and its tables. If a
  group does not exist at the destination, Baukasten creates it without members and names it in a
  notice. Until members are added, only editors of the app see what the group protects. Have
  members added or choose other groups in the Designer. Baukasten rejects more than 50 missing groups. Older
  files do not name the app's groups yet: there, check who sees the app before publishing.
- **Load a file into an existing app:** In the "Versions" card, under
  "Import downloaded version", choose a file. The app takes the state
  of the file; the current state is saved as a version first, entries are kept.
  An automation can only be loaded into an automation and vice versa.
- **Older files:** Files and stored versions from older Baukasten versions are
  raised to the current format automatically when loaded; a notice says so.
  Blocks that do not exist in this version are named as well: they stay stored and
  only appear after a matching update. Files from a
  *newer* Baukasten are rejected: update Baukasten first.

Versions are not created automatically with every change. Save one before you
start larger redesigns.

### View data

**View data** (app overview in the designer, per table, or on a table's page)
shows all stored entries of every table, unfiltered: page filters and conditions
do not apply here. Search by text or by an entry's number (`#12`); each page
shows 50 entries. Every row links to editing and to its history in the audit
log, and the CSV export is at the top. Only people who may edit the app see this
view; it is not a page of the app and appears neither in the menu nor in exports.

![View data: all entries of a table with search, edit, history and CSV export](bilder/daten-ansicht.png)

**Deleting entries:** delete a single entry with **Delete** in its row, next to
"Timeline". For several, tick the entries you want to remove (the box in the column
header selects every entry on the current page) and click **Delete selected**. After a confirmation they are gone; each one is listed in the
audit log.

**Deleting all data of a table:** below the list, the card **Delete all data of the
table** empties the selected table at once, e.g. after a test phase. Structure,
fields, pages and permissions stay. Only the app's owner (and admins) may do this; to
confirm, type the table's name exactly, only then does the button become active. If
other tables reference this one, a notice says so: their references will point
nowhere afterwards. The audit log gets one entry with the number of deleted entries.
This cannot be undone; download the data with **Download as CSV** first if you still need it.

If an entry is locked by an [approval](#checklist-and-approval) and you may not change it,
Baukasten deletes nothing at all in both cases and names the reason.

Photos and images that no entry and no page of the app uses any more after deleting
are removed as well.

![Deleting all data of a table: type the name to confirm](bilder/daten-loeschen.png)

### Apps as text (.baukasten)

Besides the JSON file, every version is also available as **text**: "as text"
next to "Download" delivers a `.baukasten` file. It holds the same content but
is written for people: one line per field, one per block setting, scripts as
plain indented code.

```
app "Urlaubsanträge"
  symbol: 🏖️

tabelle antraege "Anträge"
  person verweis "Person" -> mitarbeitende pflicht
  art auswahl "Art" [Urlaub, Gleitzeit, Sonderurlaub] pflicht
  tage zahl "Tage" nicht-im-formular formel="bis - von + 1"

seite start "Übersicht"
  stat 4
    label: Offene Anträge
    entity: antraege
    where: status = Offen
```

- **What for:** keep apps in Git and read changes in reviews, make small
  changes by hand (add a choice, rename a label), let an AI change apps.
- **Loading:** a `.baukasten` file can be chosen wherever a JSON file can:
  "Create app from file" and "Import downloaded version". Errors name
  the line and column.
- **Field types:** text, langtext, html, zahl, kommazahl, datum, janein,
  auswahl, email, link, verweis, foto, person, checkliste. All keywords are German, also in the
  English interface.
- **Approval rules** are indented below the field:
  `freigabe "Freigegeben" gruppen=[Qualität] vier-augen sperre`. If they are missing in the text,
  existing rules stay when loading; only the Designer removes them.
- **Block ids** are not in the text; Baukasten assigns new ones when loading.
  The version diff does not count that as a change.

| Part | Keywords |
|---|---|
| `app` | `symbol`, `beschreibung`, `art` (`app`, `automatisierung`), `schutzklasse`, `gruppen`, `übersetzungen` (JSON) |
| `tabelle` | `anlegen`, `bearbeiten`, `löschen`, `api` (`ja`/`nein`), `lesen`, `schreiben` (groups, e.g. `[Qualität]`) |
| Field (one line) | `-> table` or `-> app:table`, `[choices or check items]`, `pflicht`, `nicht-in-liste`, `nicht-im-formular`, `formel="…"`, `vorbelegung="…"` |
| `seite` | `navigation`, `öffentlich`, `darstellung` (`standard`, `shopfloor`), `gruppen`, `nur-eigentümer` |
| Block (header line) | type and width (3, 4, 6, 8, 12), `name=…` for scripts, `aktualisieren=…` in seconds; its settings below |
| `skript` | `sprache`, `auslöser` (`seite`, `button`, `speichern`, `zeitplan`, `täglich`, `ständig`, `manuell`), `seite`, `tabelle`, `intervall`, `uhrzeit`, `werktags`, `zeitlimit`, `aktiv`, `code` |
| `abfrage` | `quelle`, `sql`, `cache`, `sync-tabelle`, `schlüsselspalte`, `sync-intervall` |

Indent with spaces, not tabs. Multi-line text and code are indented below `code: |`. Lines starting
with `#` are comments.

On the server or in a pipeline, commands do the same. Without `--app`, `einspielen` (load) creates a
new app; `umwandeln` (convert) turns JSON into text and vice versa:

```
python manage.py textform export <app> -o app.baukasten
python manage.py textform pruefen app.baukasten
python manage.py textform einspielen app.baukasten --app <app>
```

### Audit log

Every app has an **audit log**: who changed what, when, and through which channel. It is
recorded automatically, whether through the interface, the Designer, the API, the MCP
server, an AI access, the AI chat, a script, an automation or `/admin/`.

| What | What the log contains |
|---|---|
| Entries created, changed, deleted | every changed field with old and new value |
| Structure: settings, tables, fields, pages, scripts, queries, API keys | which setting changed how; for code and page layout only that they changed |
| Protection class, data owner, AI models, subscriptions (webhooks) | the change, with the reason when downgrading; keys never appear |
| Sharing: co-editors, user groups, app claimed, permissions on tables and pages, tables for other apps, pages on boards | who or what was added or removed |
| Automations started or stopped | by whom, via button, webhook or MCP |
| Version restored, app imported, AI change, sync with a data source, CSV import, table emptied | **one** summarising entry, not one per field or row |
| Table or app deleted | one entry (for tables with the number of entries); the app's name stays in the log |
| CSV export of a table, a query or the log itself | "exported", who and when, plus the active filters (e.g. `Filter: geraete.kategorie=IT`); the number of rows is not recorded |

The **person** is the account; **with** names an API key, AI access or script, and guests
appear as "Gast". If an "after saving" script changes an entry, both the person *and* the
script are recorded. Changed formulas are not recorded, translations only when an AI enters them
through the Designer MCP (as a count).

**Viewing:** In the app's Designer, card "Audit log" → "Full log". There you
can filter by entries, structure or exports, search, and download everything as CSV (this
download is logged as well). In an entry's
form, "Timeline" shows its latest changes. Both are visible only to people who may edit the
app. Administrators find the log of all apps, including deleted ones, under `/admin/` →
Audit log. Only there you find what belongs to no app: teams, devices (paired, access
revoked), AI accesses and the Baukasten settings. It cannot be changed or deleted there.

Reading through the API or the MCP server is **not** logged, only CSV exports from the
interface and the Designer.

**Retention:** The log contains changed values, i.e. personal data too. Entries are deleted
after `AUDIT_RETENTION_DAYS` days (default 365, `0` = never). Agree on the period with your
data protection officer.

### Duplicating and deleting an app

At the top right of an app's (or automation's) Designer page, **"Duplicate app"**
clones the entire structure (tables, fields, formulas, pages, scripts, queries and
translations — without records) into a new draft `"<Name> (Copy)"`. The copy belongs to you. What
is not part of a [version](#versions) is not copied, only the data owner is kept.
The groups that may use the app also apply to the copy.

You delete an app in the Designer's app list ("Delete") or at the very bottom of
the app ("Delete app"). Only the owner and administrators can do this. Tables,
data, pages, versions and API keys are deleted. This cannot be undone. Download
a version first if you want to keep the structure.

### Enabling the API

In the app under "Interface (API)":

1. Tick the tables that should be reachable and click "Save access".
2. Create a key. It is shown **only once**; copy it immediately. Without the
   tick "May write", the key can only read.
3. Give the key to the program or person who needs it.

**API documentation.** "Open API documentation" (in the app under "Interface
(API)", in your profile or under `/api-doku/`) shows a page for every app with
all addresses, all fields with their type and a Swagger interface in which every
request can be tried out directly: click "Authorize", enter the key, then "Try
it out" and "Execute" on a request. **Careful:** requests you try out act on
real data. The documentation is generated automatically from the tables and is
therefore always up to date.

The same section also shows the address of the app's [MCP server](#mcp-server-ai-agents-n8n)
for AI agents. How the API works in detail is described in [Part 3](#api).

### Events to other systems (webhooks)

In the app's Designer under "Interface (API)", section "Events to other systems", a designer
creates a **subscription**: an address, the events and optionally a table. The background
service then sends JSON by POST for every event, retrying on errors (after 1, 5, 15, 60 …
minutes, alert after eight attempts). This lets n8n, Power Automate or an ERP adapter react to
changes without polling.

| Event | when |
|---|---|
| `record.created`, `record.updated`, `record.deleted` | entry created, changed, deleted (through any channel except the CSV import; the sync with a data source only reports deletions) |
| `app.published` | the app was published |
| `script.failed` | a script of the app or automation failed (including time limit and abort, not stopping it by hand); `script`, `name` and `error` give the script and the cause |

```json
{"id": "…", "event": "record.created", "time": "2026-11-29T10:15:00+01:00",
 "app": "stoerungen", "table": "meldungen", "record": {"id": 42, "data": {"titel": "Line 3 stopped"}}}
```

Every message carries `X-Baukasten-Signatur: sha256=<HMAC>` over the body, made with the
subscription's secret (shown only when it is created). The receiver checks it before trusting
the content. `X-Baukasten-Ereignis` names the event, `X-Baukasten-Zustellung` the number of the
delivery. On a retry the `id` in the body stays the same, so the receiver can spot duplicates.
No connection and responses from 400 count as errors. With a table selected, only its entries are
reported, not `app.published` and `script.failed`. For deletions, `record` holds the last state.
Target addresses must be listed in `HTTP_ALLOWED_HOSTS`. The event is created in
the same transaction as the change; anything rolled back is never sent.
### Reports from n8n, Teams and Copilot

Agents in n8n, Teams workflows (Power Automate) or Copilot often write reports only
into a Teams channel. Baukasten accepts **the same message** in addition and shows it
in the **Report feed** block: searchable, filterable by agent and with charts, tables
and emojis as in Teams.

**Try it quickly:** `python manage.py beispiel_berichte --schluessel` creates the app
"Agent reports" with sample reports and prints an API key with write permission (only
this once).

**Set it up yourself:**

1. Create a table, e.g. "Reports", with the fields **Title** (text), **Agent** (text,
   optional) and **Content** (formatted text (HTML)).
2. Enable the table under "Interface (API)" and create a key with "May write".
3. Add the **Report feed** block to a page and choose the field "Agent" as "Source".
   A quick filter then appears for each agent.

**Inbox:** `POST /api/v1/<app>/<table>/eingang/` with the key in the header
`Authorization: Bearer bk_…`. The content goes into the first field of type
"Formatted text", the heading into a field with the short name `titel` or `title`
(otherwise into the first text field). If the sender sends no heading, the first
heading of the content becomes the title, otherwise the beginning of the text. You fill
other fields by their short name, as a JSON key or in the address
(`…/eingang/?agent=Sales`).

| Sender sends | Example | becomes |
|---|---|---|
| HTML (`Content-Type: text/html`) | `<h2>Weekly report 📈</h2><p><b>71</b> orders</p>` | HTML, sanitised |
| Text or Markdown (`text/plain`) | `**71** orders ✅` | HTML |
| Teams webhook (JSON) | `{"title": "…", "text": "<b>…</b>"}` | HTML; text without HTML counts as Markdown |
| Adaptive Card (Teams workflows) | `{"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {…}}]}` | text blocks, headings, facts as a table, images, tables, links |
| MessageCard (old connectors) | `{"@type": "MessageCard", "sections": [{"facts": […]}]}` | sections, facts, images, links |
| Graph message (Teams channel) | `{"body": {"contentType": "html", "content": "…"}, "hostedContents": […]}` | HTML with the images sent along |

**In n8n:** next to the Teams node, add an "HTTP Request" node: method `POST`, the inbox
address, under "Headers" `Authorization` with `Bearer bk_…`, as body the same HTML or
JSON as for Teams. If you already have a webhook call to Teams, copy it and change only
the address and the header.

**Images and charts:** best sent **embedded**, as
`<img src="data:image/png;base64,…">` (in n8n e.g. from the binary field of a chart
node). Baukasten stores such images in the database and shows them under
`/a/<app>/bild/…` only to people who may use the app (for apps with public pages also
to guests). PNG, JPEG, GIF and WebP up to 5 MB per image are allowed; SVG is not taken
over for security reasons. Images with an `https://` address stay links. They must be
reachable for all viewers; image addresses from Teams itself need a Microsoft sign-in
and therefore often do not appear. A message may be at most 10 MB.

**Security:** formatted text is sanitised when saved and when shown: scripts, event
attributes (`onclick` …), embedded third-party content and unsafe addresses are
removed, as with [custom blocks](#custom-blocks).

**Copilot:**

- **Copilot Studio** can include the app's [MCP server](#mcp-server-ai-agents-n8n) as a
  tool. The tool `create_<table>` creates a report; HTML or Markdown in the content
  field is converted as with the inbox. With `list_<table>` Copilot reads existing
  reports, e.g. for "Summarise this week's reports". A key without write permission
  only allows reading.
- **Microsoft 365 Copilot** (declarative agent with API plugin) and custom connectors
  use the app's OpenAPI description (`/api/v1/<app>/openapi.json`); the inbox appears
  there as `<table>_bericht_ablegen`.

### AI chat

The **AI chat** block (group "Integration") puts a chat window on a page. Questions go to an
AI model. Where it comes from:

- **The app's AI models** (app overview in the Designer, card "AI models"): managers of the
  app (owner, admins) pick a **provider** (LiteLLM or Bosch Model Farm), enter the app's **API
  key** and choose **models**: "Load models from provider" fetches the list from the provider
  (`/v1/models`), or type the names. The key is stored encrypted, never shown again and is not
  part of versions, export or copies of the app. Address and highest protection class per
  provider are set by operations (`KI_LITELLM_URL` …, see
  [Configuration](#configuration)); an app's own address only works for hosts
  in `HTTP_ALLOWED_HOSTS`.
- **Connections for all apps** that operations set up under `/admin/` → **Connections** (kind
  "AI model", see [Connections](#connections)).

The app's own models take precedence. Any interface in the OpenAI format works, e.g. LiteLLM
in front of Azure OpenAI or an internal model farm.

- **Protection class of the data:** required. The chat only uses models whose highest
  protection class is at least as high. If none fits, the block shows a notice.
- **AI model:** choose from the app's models and the released connections; empty takes the
  first model allowed to process the protection class.
- **Instructions for the model:** what the assistant should do, e.g. "Help find defective
  parts and suggest causes. Answer in bullet points."
- **Look things up in tables:** the model gets read-only tools (search, read entry) for the
  app's tables, **with the rights of the signed-in person**. It never sees more than they do.
  "Only these tables" narrows it further. The model must support tools (checkbox "Kann
  Werkzeuge aufrufen" on the connection).
- **Create and change entries (only after the person confirms):** off by default. When on, the
  chat may fill in entries, e.g. "Add: brake caliper, 2 pieces, line 3, blocked" or "Set entry
  12 to done". It **never saves by itself**: below its answer a card shows the values (for
  changes old → new) with the buttons **Save** and **Discard**. Only "Save" creates or changes
  the entry.
  - The person's rights and the table's switches ("Creating allowed", "Editing allowed") apply: where
    they may not create or change, the chat does not get the tool at all, and saving checks
    again.
  - Values are checked like the form (required fields, choices, dates, references). If something
    does not fit, the model is told and asks instead of making things up.
  - Formula fields, photos, checklists and fields not shown in the form are not filled. The chat
    cannot delete anything. It does not see shared tables of other apps.
  - A suggestion is valid for one hour and can be saved only once. If someone changed the entry
    in the meantime, it is not overwritten; ask the chat again.
  - The [audit log](#audit-log) shows the person, with "AI chat" as the channel.

If the model cannot call tools, the chat only answers questions without looking anything up
or suggesting entries. Below each answer the chat shows which tables it looked at. Only the browser keeps the
history, until the tab is closed; Baukasten stores no questions or answers. Each person can
ask at most `KI_ANFRAGEN_PRO_TAG` questions per day (default 200); for costs, `/metrics`
only counts totals per app, never per person.

### Data from databases and Databricks

Apps can show data from existing databases, for example PostgreSQL, SQL Server,
MySQL, MariaDB or a Databricks SQL warehouse. Which **data sources** exist is decided by
operations (see [Setting up data sources](#setting-up-data-sources)); in the
Designer you see them for every query under "Configured data sources". You
never get to see credentials.

**Create a query.** In the app under "Data sources", create a new query: name,
data source and SQL. Allowed is a single reading query that starts with `SELECT`
or `WITH`. "Save and test" shows the first rows of the result.

```sql
SELECT line, SUM(pieces) AS pieces, MAX(time) AS last_report
FROM plant.output
WHERE day = current_date()
GROUP BY line
```

Values that should change do not belong directly in the SQL; write them as
parameters `:name` and pass them from a script (see below).

There are two ways to use the data:

| | Show live | Mirror into a table |
|---|---|---|
| How | block "Database query" | query with "Mirror into table" |
| Freshness | on every page load, optionally automatically every 10 s to 5 min | at the configured interval, at most every minute, or at the push of a button |
| Load on the database | at most one query per cache time, no matter how many people watch | one query per sync |
| Further use | display only; in scripts with `db.saved(…)` | like any table: lists, charts, metrics, search, CSV export, API, scripts |
| Good for | current states, small results (up to 2,000 rows) | evaluations, larger amounts of data (up to 50,000 rows) |

**Show live.** In the page designer insert the block "Database query" and pick
the query; at the top right of the block, **"CSV"** downloads the current query
result as a CSV file (`/a/<app>/q/<query>/export.csv`). In addition, all data
science blocks (**Scatter plot**, **Boxplot**, **Heatmap**, **Histogram & drift**
and **Spec chart**) can run directly on a live `DataQuery` instead of an app table.
Under "Refresh automatically" (available for every block), the block
reloads regularly in the browser without reloading the page. "Cache the result (seconds)" on
the query decides how long a result is reused; this way 50 open browsers do not
query the database 50 times.

So that a slow data source does not slow down the app:

- The page appears immediately. The block briefly shows "Loading data …" and
  fills as soon as the result is there.
- If many people request the same query at the same time, it still goes to the
  data source only once; everyone gets the same result.
- If the data source is busy, the block waits and retries by itself.
- If the data source does not answer, the block shows the last state with a
  yellow notice instead of staying empty.
- Live queries may take at most 25 seconds (configurable by operations).
  Anything that takes longer should be mirrored.

**Mirror into a table.** On the query choose "Mirror into table" (or leave it
empty: the first sync creates a new table named after the query) and enter an
interval. The fields are created from the query's columns. With a **key
column** (for example `id`), changed rows are updated, new ones added and
vanished ones removed; entries keep their number. Without a key column, the
table is refilled on every sync. Mirrored tables are for reading: creating,
editing and deleting are switched off, because the next sync would overwrite
changes. If the query returns more than 50,000 rows, the sync fails and the table
stays as it was. If you delete the query, the table and its entries remain.

**Databricks.** A SQL warehouse that is asleep often needs a few minutes to
start. For live displays, a running warehouse is therefore suitable; otherwise
mirroring is the better choice: the background sync may wait up to 5 minutes.

**Rule of thumb:** mirror everything that may be minutes old. Use live only for
small results that really must be current to the second, and then with "Cache
result" of at least 30 seconds. Address tables as `catalog.schema.table`, or
operations sets catalog and schema in the data source.

### Scripts

With scripts you calculate values, fill blocks, check or complete entries and do
work in the background. They exist in **Python** (runs on the server) and
**JavaScript** (runs in the browser). They are created in the app under
"Scripts"; a test run shows output, errors with line numbers and which blocks
were filled. **Test runs work with real data.**

| Trigger | Python | JavaScript |
|---|---|---|
| When a page opens (a specific one or all) | ✓ before display | ✓ after loading |
| By button (button block, "Run script") | ✓ | ✓ without reloading the page |
| After an entry is saved | ✓ | – |
| Scheduled in the background | ✓ | – |

Rule of thumb: **Python** for data, queries with parameters, other systems or
background work. **JavaScript** when something should happen on the page
immediately at the push of a button.

**Filling blocks.** In the page designer, give the block a name under "Name for
scripts", for example `result`. A script then sets its content:

```python
open_count = app.table("requests").count(status="open")
ui.set("result", value=open_count, unit="open")
```

| Value | Applies to |
|---|---|
| `value`, `unit`, `label` | Output, Metric |
| `rows` (list of dictionaries) | Output: shown as a table |
| `text`, `title`, `subtitle` | Heading, Text, Notice, Output |
| `tone` (`info`, `success`, `warning`, `danger`) | Notice |
| `label` | Button |
| `values` (`{"field": value}`) | Form: pre-fill fields |
| `ui.hide("name")` | any block: hide |

For pure script results there is the block **Output** (group "Scripts"). It
shows a value, a text or a table, depending on what the script sets.

**After saving**, the script receives the entry as `record` and may change it;
the change is applied:

```python
if not record.get("location"):
    record["location"] = "Warehouse"
```

This applies to input via forms and via the API, not to the CSV import and the sync
with a data source. What a script saves itself
does not trigger further scripts, so no loops occur.

**Scheduled** scripts run at the configured interval, for example to condense
data at night or to fetch a value from another system. This requires the
[background service](#background-work) to run.

All commands are listed in the quick reference next to the code field and in
[Part 3](#scripts-reference).

### Automations

An **automation** is the second kind of app: no pages, no users, only Python
scripts running in the background. Typical uses are syncing with other systems,
exports, checks, or a service that constantly waits for something. Unlike the
scripts of normal apps they run **real Python**: all libraries of the shared
environment (such as `requests`, `openpyxl`), files in their own working
folder (deleted after every run), threads, runs of any length.

Only members of the group **Automatisierer** and administrators may create them
(see [Permissions](#permissions)). For them the card "Create new" on the
Designer start page has the tab "Automation". Normal users never see automations.

**When a script runs:**

| Trigger | Behaviour |
|---|---|
| Scheduled, every N minutes | slots N minutes apart. If the previous run is still working, the slot is dropped; the next run starts at the next slot after the end. Nothing is caught up. |
| Daily at a time | optionally Monday to Friday only, in Baukasten's time zone |
| Runs continuously | no time limit. If the script ends or crashes, it restarts by itself; after errors with a growing delay (10 seconds, 30 seconds, 2, 5, 10 minutes). "Switch off" stops it. |
| Manually or via webhook only | via the "Start now" button, the API or the MCP server |

A script **never runs twice at the same time**, not even when started by hand
while a scheduled run is working. Every run has a **time limit** in minutes
(default 30, at most 240), after which it is cancelled. Example: a script every
15 minutes needs 20 minutes. It runs at 10:00, the 10:15 slot is dropped (the
log records it as "skipped"), the next run starts at 10:30.

**Overview and live log.** The automation's page shows every script with its
schedule, state (running, waiting, off, error), last run and next slot, with
the buttons "Start now" and "Stop" ("Switch on" and "Switch off" for continuous
scripts). In the script editor everything the script prints with `print()`
appears in the live log after one or two seconds, together with the last 15
runs. "Save and start now" tries a change immediately. New code applies from
the next run; continuous scripts pick it up after switching off and on.

```python
import requests

response = requests.get("https://erp.example.com/api/orders",
                        headers={"Authorization": "Bearer " + secret("ERP_TOKEN")}, timeout=60)
response.raise_for_status()
new = 0
for order in response.json():
    if not app.table("orders").first(number=order["id"]):
        app.table("orders").create(number=order["id"], customer=order["customer"])
        new += 1
print(new, "new orders")
```

A continuous script is usually a loop:

```python
import time

while True:
    for file in new_files():          # your own function
        process(file)
    time.sleep(30)
```

When stopping and at the time limit, Baukasten raises `Stopped` in the script. There are
10 seconds to clean up (`except Stopped:` or `finally:`), then the run is killed.

**Tables as storage.** An automation can have tables, for example for results,
counters or "last seen". There are no pages for them; you see the data under
[View data](#view-data) or through the API.

**Starting from outside (webhook).** With an API key of the automation that may
write:

```
curl -X POST -H "Authorization: Bearer KEY" -H "Content-Type: application/json" \
  -d '{"order": 42}' https://baukasten.example.com/api/v1/<automation>/ausloesen/<script>/
```

Response `202`: start accepted; the run begins within a few seconds. `409`: a
start is already waiting for the script, or it runs continuously. The JSON body
is available in the script as `event["daten"]` (at most 256 KB). The
automation's MCP server offers the same starts as tools `start_<script>`, plus
`automation_status` with the state of all scripts.

**Credentials** never belong in the code. Operations sets them up as a secret
(see [Background work](#background-work)); the script reads them with
`secret("NAME")`.

**Libraries.** All automations share one environment: the libraries from
`requirements.in` and `requirements-automation.in`. If one is missing,
operations adds it to `requirements-automation.in`, regenerates the lock file and rebuilds the image.
There are deliberately no separate installations per script.

Versions, export and import, co-editors and deleting work as for normal apps.
An exported automation can only be imported by members of "Automatisierer".

---

## 3. Developing

### Running locally

Requirement: Python 3.11 or newer.

```
python -m venv .venv
.venv\Scripts\activate            (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.in -r requirements-automation.in

$env:DEBUG=1                      (cmd: set DEBUG=1, Linux/macOS: export DEBUG=1)
python manage.py migrate
python manage.py createsuperuser
python manage.py demo             (example app "Inventar"; --neu replaces it)
python manage.py beispiel_einwilligung   (example app "Aufnahme-Einwilligung")
python manage.py runserver
```

Then open http://127.0.0.1:8000 and sign in.

Automations, scheduled scripts and mirroring of queries are handled by the
background service. When developing, start it in a second terminal:

```
python manage.py hintergrund --dauerhaft
```

With `DEBUG=1`, `python manage.py demo` additionally creates a small example
data source `demo` (file `demo-datenquelle.sqlite3`) and the page "Live-Daten"
with a Python and a JavaScript script.

Tests: `python manage.py test` (with `DEBUG=1`).

### Code structure

```
config/              settings, URLs
builder/
  models.py          App, Entity (table), Field, Record (entry), Page,
                     CustomBlock, ApiKey, AppVersion
  hooks.py           extension points for Python
  kern/              rules for everything: policy.py (who may do what), forms.py (RecordForm is
                     built from a table's fields), audit.py (audit log), auth.py (Keycloak),
                     freigabe.py (approvals), checkliste.py, app_i18n.py, sanitize.py
  bausteine/         blocks.py (schema, data retrieval, layout validation), planning.py,
                     widgets.py, datascience.py, reports.py, tableau.py, embeds.py;
                     new blocks each in a folder of their own
  entwurf/           Designer: apps, tables, fields, pages, devices, AI models, tours
  laufzeit/          home page, pages, entries, CSV, public pages, boards, teams, profile
  schnittstellen/    api.py (JSON API), openapi.py, mcp.py (per app), mcp_designer.py
  anbindung/         datasources.py (queries, mirroring), connections.py, services.py (web requests
                     with host allow list), events.py (webhooks), ki.py (AI), alerts.py, plugins.py
  appformat/         versions.py, ai_designer.py (validation for the AI), dsl/ (text form)
  scripting/         python.py starts the isolated process, child.py runs inside it,
                     ops.py answers table requests, triggers.py decides when scripts
                     run, automation.py and worker.py for automations
  sdk/               public interface for plugins
  management/        commands for manage.py
  locale/en/         English translation of the interface
  static/builder/    CSS, JavaScript, font, logo; shared by many pages:
                     modal.js (dialog BaukastenDialog.confirm/alert on every page),
                     dnd.js (drag and drop BaukastenDnD, with mouse, touch and keyboard),
                     planning.js (BaukastenBlocks.act), runtime.js (JavaScript scripts)
  templates/         templates
  tests/             automated tests, one file per area
extensions/          your own Python extensions
plugins/             plugins included (example, machine data)
beispiele/           example apps
clients/python/      Python library baukasten-client for the API
tools/               checks for the CI
docs/                this handbook (German and English) and further documents
k8s/                 Kubernetes manifests (app, migrate-job, worker, optional redis,
                     lokal/ for Docker Desktop)
gunicorn.conf.py     processes, threads and timeouts of the web server
```

Every module is listed with one line in the [module map](MODULKARTE.md) (German). Old import
paths such as `builder.blocks` still work.

Two design decisions worth knowing:

- **Entries are stored as JSON** in a shared table (`Record.data`). This way a
  table changed in the Designer needs no database migration. For very large
  amounts of data or complex queries, a regular Django model is the better
  choice.
- **A page is a list of blocks** (`Page.layout`), each with `id`, `type`,
  `width` and `props`. `blocks.clean_layout` only accepts known blocks and known
  settings from the Designer.

### Python extensions

Every Python file in the folder `extensions/` is loaded at start-up. Examples
are in `extensions/beispiel.py`. After a change the application must restart (in
Kubernetes: roll out a new image).

```python
from builder import hooks
from builder.anbindung.services import http_json
```

| Decorator | Effect | Function signature |
|---|---|---|
| `@hooks.action("name", label="…")` | action triggered by a button | `(request, app)` → message text or `HttpResponse` |
| `@hooks.on_save(entity="…", app="…")` | runs after every save of an entry | `(record, created, user)` |
| `@hooks.block("name", label="…", icon="🧩", fields=[…], hint="…")` | custom block in the page designer; `fields` are its settings | `(request, app)` or `(request, app, props)` → text or `format_html(...)` |
| `@hooks.api("name", methods=("GET",), write=False)` | custom API endpoint | `(request, app, data)` → dictionary or list |

`entity` and `app` in `on_save` are the short names from the address (for
example `gerate` for "Geräte") and restrict the hook; without them it applies to
everything. It does not run on CSV import and on the sync with a data source.
Errors in a hook are logged and do not abort saving.

Entries are read and written through the model:

```python
from builder.models import Record

@hooks.action("stocktaking", label="Finish stocktaking")
def stocktaking(request, app):
    devices = Record.objects.filter(entity__app=app, entity__slug="gerate")
    active = devices.filter(data__aktiv=True).count()
    return f"{active} active devices counted."
```

**Web requests** to other systems go through `http_json(url)` or
`http_request(method, url, …)` from `builder.anbindung.services`. Calls only go to hosts
listed in the setting `HTTP_ALLOWED_HOSTS`; everything else is rejected, and redirects
are not followed. This also applies to the block "Web request".

### Plugins

Plugins extend Baukasten without changing the core: Python packages of their own that register
through an entry point and only use `builder.sdk` (background: ADR 0013). A plugin is worth it
when users should operate a connection in the Designer. Flows between systems belong in the
integration platform instead; they use the API, MCP and webhooks.

| Interface | For | Example |
|---|---|---|
| `NotificationChannel` | alert channel (`ALERT_CHANNEL`) | Webex, ServiceNow incident, SMS |
| `DataSourceDriver` | another kind of data source | Snowflake, Oracle, historian |
| `EventSink` | receive events | Kafka, MQTT, data lake |
| `EmbedProvider` | provider in the "Embed" block | Power BI with token, Grafana |
| `ScriptFunction` | `plugin("name", …)` in scripts | read material master data from SAP; with `automations_only=True` only in automations |
| `action`, `block`, `on_save`, `api` | actions, blocks, hooks, endpoints | as in the `extensions/` folder |

```python
# pyproject.toml:  [project.entry-points."baukasten.plugins"]  sap = "baukasten_sap:plugin"
from builder.sdk import Plugin, ScriptFunction


def material(app, number):
    return {"number": number, "text": "…"}          # e.g. read from SAP


plugin = Plugin(name="sap", version="1.0.0", sdk=">=1.0,<2",
                script_functions=[ScriptFunction("sap_material", material)])
```

Fastest start: `python manage.py plugin_neu <name>` creates a working plugin with tests, guide
in `docs/PLUGINS.md` (German). A complete example with every interface is in `plugins/beispiel/`. A plugin gets **into the
image** through `requirements-plugins.in` (package from the internal package index, with a
version range); then regenerate the lock file and build the image. Under `/verwaltung/plugins/`
administrators see what is loaded, what it contributes and which plugins failed to load.

For machine counters and faults there is `plugins/maschinendaten/`: a small program at the line writes them
to a table once per hour (guide, in German: `docs/anleitungen/maschinendaten.md`).

**Checking:** plugin repositories run the SDK's conformance tests in their CI:

```python
from builder.sdk.testing import PluginContract
import baukasten_sap

class SapConformance(PluginContract):
    plugin = baukasten_sap.plugin
```

Plugins are trusted code with all permissions of the application: only reviewed packages, and
only through the lock file with checksums.

### API

Every app has a JSON API for the tables enabled in the Designer. The complete,
always current description of every app is available in the interface under
`/a/<app>/api-doku/` (Swagger). For tools such as Postman, Insomnia or code
generators it is available as an OpenAPI file under
`/api/v1/<app>/openapi.json`, retrievable with a key of the app.

**Bruno, Postman, Insomnia:** these tools send neither a sign-in nor a key when importing
from a URL. The app's API page therefore shows an import link that is valid for 24 hours and
only shows the structure, no entries. In Bruno: *Import Collection → OpenAPI → URL*, paste the
link; then set the environment variable `token` to the key (`bk_…`). With an own CA (e.g. the
local cluster) switch on "Use custom CA Certificate" under *Preferences → General* in Bruno
with the CA file. Alternatively save the file via "Download OpenAPI file" and import it as a
file.

![API page of an app with all requests at a glance](bilder/api-doku.png)

Every request needs a key of the app:

```
Authorization: Bearer bk_…
```

| Method | Address | Effect |
|---|---|---|
| GET | `/api/v1/<app>/` | describes tables, fields (including their approval rules) and custom endpoints |
| GET | `/api/v1/<app>/openapi.json` | the same description as an OpenAPI file |
| GET | `/api/v1/<app>/<table>/` | list of entries |
| POST | `/api/v1/<app>/<table>/` | create an entry |
| GET | `/api/v1/<app>/<table>/<id>/` | read an entry |
| PUT | `/api/v1/<app>/<table>/<id>/` | replace an entry completely; missing fields become empty |
| PATCH | `/api/v1/<app>/<table>/<id>/` | change individual fields |
| DELETE | `/api/v1/<app>/<table>/<id>/` | delete an entry |
| POST | `/api/v1/<app>/<table>/eingang/` | store a [report](#reports-from-n8n-teams-and-copilot) sent as HTML, Markdown or Teams message |
| POST | `/api/v1/<app>/ausloesen/<script>/` | start a script of an [automation](#automations) |
| depends on endpoint | `/api/v1/<app>/x/<name>/` | custom endpoint from `extensions` |

`<app>` and `<table>` are the short names shown in grey in the Designer.

**Querying a list.** Parameters: `page`, `page_size` (at most 200, default 50),
`q` (full-text search) and filters by field short name, for checklists with `io`,
`nio` or `offen`. Unknown parameters are ignored, a page number that is too high returns
the last page. Results are sorted by `id`.

```
curl -H "Authorization: Bearer $KEY" \
  "https://baukasten.example.com/api/v1/inventar/gerate/?kategorie=IT&page_size=20"
```

```json
{
  "count": 3, "page": 1, "pages": 1, "page_size": 20,
  "results": [
    {"id": 6, "bezeichnung": "Beamer", "kategorie": "IT", "standort": "Besprechung A",
     "anschaffung": "2026-02-10", "preis": 640.0, "aktiv": true,
     "created_at": "2026-11-16T16:27:05+00:00", "updated_at": "2026-11-16T16:27:05+00:00"}
  ]
}
```

Dates are text in the format `YYYY-MM-DD`, references the number (`id`) of the
target entry.

**Creating an entry.** The body is a JSON object with the fields' short names.
The same checks as in the form apply; the API does not fill in default values.

- **Person:** user name or email of an account; the user name is stored.
- **Photo:** send `data:image/png;base64,…` (up to 5 MB); when reading you get the image's address.
- **Checklist:** a list `[{"punkt": "Check size", "ergebnis": "nio", "bemerkung": "too big"}]` or
  in short `{"Check size": "io"}`. Results are `io` (OK), `nio` (not OK) and `entfaellt` (not
  applicable); `nio` needs a remark.
- **Approval:** a key cannot change protected values and locked entries (see
  [Checklist and approval](#checklist-and-approval)); the response names the reason.

```
curl -X POST -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"bezeichnung": "Camera", "kategorie": "IT", "preis": 499.5}' \
  https://baukasten.example.com/api/v1/inventar/gerate/
```

**Responses.**

| Status | Meaning |
|---|---|
| 200, 201, 204 | read, created, deleted |
| 202, 409 | automation: start accepted; a start is already waiting or the script runs continuously |
| 400 | invalid data; `fields` lists the errors per field |
| 401 | key missing, wrong, belonging to another app or to a deactivated account |
| 403 | key may only read, the table does not allow the action, or an approval locks deleting |
| 404 | table not enabled or entry does not exist |
| 405 | method not allowed |
| 413 | body too large (`eingang` 10 MB, `ausloesen` 256 KB) |
| 429 | more than `API_RATE` requests per minute with this key; retry after `Retry-After` seconds |
| 500 | a custom endpoint ran into an error |
| 503 | writing during "Read-only (maintenance)"; retry after `Retry-After` seconds |

Errors have the form `{"error": "…"}`.

**Keys.** Only a hash is stored; the plain text cannot be read after creation.
A deleted key stops working immediately. The Designer shows when a key was last
used.

**Custom endpoint:**

```python
@hooks.api("statistics")                                  # GET /api/v1/<app>/x/statistics/
def statistics(request, app, data):
    return {"tables": {e.name: e.records.count() for e in app.entities.all()}}

@hooks.api("book", methods=("POST",), write=True)         # needs a key with write permission
def book(request, app, data):
    ...
    return {"ok": True}
```

`data` is the JSON body for POST, PUT and PATCH, and the query parameters for
GET.

### Tableau

The block **Tableau view** (group "Integration") shows a dashboard from your
Tableau Server or from Tableau Cloud directly on a page. It embeds with
Tableau's official Embedding API v3.

**In the Designer:**

1. Drag the block "Tableau view" onto the page.
2. Enter the **dashboard address** as shown in Tableau under "Share", for
   example `https://tableau.company.com/views/Plants/Overview`.
3. Optionally set title, height, toolbar (bottom, top, hidden) and "Hide tabs".
4. Optionally add **filters**, one per line in the format `Field = Value`, for
   example `Plant = Stuttgart`. With `{name}` the value comes from the page
   address: `Plant = {plant}` and the page `…/p/report/?plant=Feuerbach` shows
   the dashboard for Feuerbach. An empty value sets no filter.

The preview in the page designer does not show the dashboard; open the page
itself ("Preview") for that.

**Signing in to Tableau:** without further setup, users sign in to Tableau
themselves, on first use directly in the embedded area (with SSO usually
automatically). People only see what they may see in Tableau. More convenient is
a **Connected App** (Direct Trust): Baukasten then signs signed-in people in to
Tableau itself, with a token that is valid for 5 minutes and only suitable for
embedding. The person must exist in Tableau with the same email address (or the
same user name).

**Setup by operations:**

| Setting | Meaning |
|---|---|
| `TABLEAU_HOSTS` | allowed Tableau servers, comma-separated, e.g. `tableau.company.com`; the block does not show other addresses |
| `TABLEAU_CONNECTED_APP_CLIENT_ID`, `TABLEAU_CONNECTED_APP_SECRET_ID`, `TABLEAU_CONNECTED_APP_SECRET_VALUE` | optional: values of the Connected App from Tableau (server settings → Connected Apps → Direct Trust). Put the secret value in the Secret, not in the ConfigMap |
| `TABLEAU_USER_ATTRIBUTE` | `email` (default) or `username`: what a person is called in Tableau |

In Tableau itself, embedding must be allowed for Baukasten's address (with
Connected Apps: "Domain allowlist").

**Limits:** Tableau views are only available to signed-in people, not on public
pages. Data from Tableau does not end up in Baukasten; scripts and the API do
not see it.

### MCP server (AI agents, n8n)

Every app is also an MCP server (Model Context Protocol) at `/mcp/<app>/`. This
lets AI agents use the app's tables as tools: n8n ("MCP Client Tool" in the AI
Agent), Claude, Cursor and others.

- **Transport:** "HTTP Streamable" without streaming. Every request is a POST
  with one JSON-RPC message. There are no server-sent events.
- **Limit:** at most `API_RATE` (600) messages per key and minute, together with the API; above that `429`.
- **Authentication:** the same key as for the API, in the header
  `Authorization: Bearer bk_…`.
- **Tools are generated automatically** from the tables enabled for the API,
  per table with the short name `<table>`:

| Tool | Effect | Only with write permission |
|---|---|---|
| `list_<table>` | search: full text `q`, filters per field, `page`, `page_size` | no |
| `get_<table>` | read one entry (`id`) | no |
| `create_<table>` | create, with the same checks as in the form | yes, and creating allowed |
| `update_<table>` | change individual fields (`id` + fields) | yes, and editing allowed |
| `delete_<table>` | delete (`id`) | yes, and deleting allowed |
| `x_<name>` | custom endpoint from `extensions` | if the endpoint writes |
| `automation_status` | automations only: state, next and last run of all scripts | no |
| `start_<script>` | automations only: start a script, data in `daten`; not for "Runs continuously" | yes |

Descriptions and input fields of the tools come from the table's fields (label,
type, required, choices). If someone changes a field in the Designer, the agent
sees it on the next call. For an agent that should only read, use a key without
"May write". For checklists, photos and approvals the same applies as for the [API](#api).

**Setting it up in n8n:**

1. In the app's Designer, enable tables and create a key.
2. In n8n create an "AI Agent" and add the tool "MCP Client Tool".
3. Endpoint: `https://baukasten.example.com/mcp/<app>/`.
   If n8n runs locally in Docker and Baukasten in Docker Desktop:
   `http://host.docker.internal:8080/mcp/<app>/`.
4. Server Transport: "HTTP Streamable".
5. Authentication: "Bearer Auth" with the key.
6. Tools to Include: "All" or individual tools.

To try it without n8n:

```
curl -X POST -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' \
  https://baukasten.example.com/mcp/inventar/
```

The host under which n8n calls Baukasten must be listed in `ALLOWED_HOSTS`.

### Building apps with AI (MCP for the Designer)

An AI of your choice (Claude Desktop, Claude Code, Cursor, n8n …) builds apps
through the MCP server **`/mcp/designer/`**: create, read, change, restore
versions. There is deliberately no built-in AI assistant with a provider key;
the model and its cost stay with you.

**Setup.** On the profile page under "Build apps with AI" create an **AI
access** (key `bkd_…`, shown only once). The AI gets exactly your rights in the
Designer: your apps, the ones you were invited to, and automations only if you
are an automator. The app API keys (`bk_…`) do not work here. Examples:

```
claude mcp add --transport http baukasten https://baukasten.example.com/mcp/designer/ \
  --header "Authorization: Bearer bkd_…"
```

Cursor (`.cursor/mcp.json`):
`{"mcpServers": {"baukasten": {"url": "https://…/mcp/designer/", "headers": {"Authorization": "Bearer bkd_…"}}}}`.
Claude Desktop needs the bridge `npx mcp-remote <address> --header "Authorization: Bearer bkd_…"` for remote servers.

**Tools:**

| Tool | Effect |
|---|---|
| `guide` | format, field types, all blocks with their settings, rules, a complete example |
| `list_apps` | apps you may edit |
| `get_app` | complete definition of an app |
| `validate_app` | checks a definition without saving |
| `create_app` | creates an app as a draft |
| `update_app` | brings an app to the state of the definition; a version is saved first |
| `list_versions`, `restore_version` | look at the last 30 versions and restore one; not if it would change approval rules |
| `get_translations` | without an app: how many texts per app are not translated yet; with an app: these texts and where they occur |
| `set_translations` | enters [translations](#translating-an-app), effective immediately; existing ones stay unless `overwrite` is set (a version is saved first) |
| `list_custom_blocks` | [custom HTML blocks](#custom-blocks) with settings and placeholders |
| `save_custom_block`, `delete_custom_block` | create, change or delete a custom HTML block; it applies to all apps and is called `c-<short name>` in pages |

The format is the version format, only friendlier: short names may be missing,
choices are a list, the app details sit at the top. If a change omits
`entities`, `pages` or `scripts`, that part stays as it is. Errors name the
exact location and what would be allowed, for example
`pages[0].layout[2].props.entity: Eine Tabelle „geraet“ gibt es nicht.
Vorhanden: ausleihen, geraete`. That way the AI corrects itself. Instead of `definition`,
`validate_app`, `create_app` and `update_app` also take `text` in the
[text form](#apps-as-text-baukasten); `get_app` returns it with `as_text: true`. Limits per app:
30 tables with 60 fields each, 30 pages with 100 blocks each, 30 scripts.

**What the AI may not do:** publish, set user groups, make pages public, set
"Visible to" of a page, enable tables for the API or share them with other apps, add
approval rules to existing fields, switch scripts on, change data sources. Existing settings of this kind are kept on a change; new or
changed scripts are off until you review and switch them on in the Designer.
Tables are never deleted. Each key may make at most `AI_WRITES` changes in 10
minutes (default 30). Every change appears as a version carrying the name of
the AI access; newly entered translations only appear in the audit log.

### Scripts: reference

Python and JavaScript have the same commands; in JavaScript every command that
fetches data returns a promise (write `await` in front), and fields are passed
as an object.

| Python | JavaScript | Effect |
|---|---|---|
| `app.table("t").all()` | `await app.table("t").all()` | all entries, at most 1,000 by default; more with `limit=5000` or `.all({limit: 5000})`, up to 10,000 |
| `.filter(field=value)` | `.filter({field: value})` | entries with the same value; `q="…"` searches the whole entry, a checklist is compared with `"io"`, `"nio"` or `"offen"`. `limit=` or `{limit: …}` as second argument as above |
| `.first(field=value)` / `.get(id)` | same | one entry or `None`/`null` |
| `.count(field=value)` | same | count |
| `.sum("field")` / `.avg("field")` | same | sum / average of a number field, also filtered: `.sum("field", status="open")` or `.sum("field", {status: "open"})` |
| `.create(field=value)` | `.create({field: value})` | create, with the same checks as in the form; Python scripts also write fields that are not in the form |
| `.update(id, field=value)` | `.update(id, {field: value})` | change individual fields |
| `.delete(id)` | same | delete |
| `app.table("app:table")` | same | [shared table of another app](#master-data-for-several-apps), read only |
| `db.saved("query")` | `await db.saved("query")` | result of a saved query (list of rows) |
| `db.query("source", sql, {"x": 1})` | – | free reading query with parameters `:x`; at most 1,000 rows, up to 50,000 with `limit=` |
| `http.get_json(url)` / `http.post_json(url, data)` | – | call another system (allowed hosts only); address parameters as `http.get_json(url, line=3)` |
| `plugin("name", …)` | – | call a function of a [plugin](#plugins) |
| `secret("NAME")` | – | [automations](#automations) only: read the secret `SCRIPT_SECRET_NAME` |
| `ui.set("name", …)` / `ui.hide("name")` | `ui.set("name", {…})` / `ui.hide("name")` | fill or hide a block |
| `message("Text")` | `message("Text")` | message for the person who triggered the script |
| `raise ScriptError("Text")` | `throw new Error("Text")` | end the script with an error message; only editors of the app see the text. For everyone else call `message(…)` first |
| `checkliste_status(value)` | – | status of a checklist: `"nio"` (not OK), `"io"` (OK) or `"offen"` (open) |
| `token()` / `token(32)` | – | random, unguessable code, e.g. for secret links |
| `session["key"]` | – | small store per visitor (browser) and app that survives page loads; guests included. At most 4 KB, only plain values (text, numbers, lists, dictionaries) |
| `print(…)` | `console.log(…)` | output in the log or test run |
| `app.name`, `app.slug` | – | name and short name of the app, e.g. for links (`"/a/" + app.slug + "/p/page/"`) |
| `app.t("Text")` | – | text in the person's language from the app's [translations](#translating-an-app), otherwise unchanged |
| `user` | `user` | signed-in person: `name`, `username`, `email`, `groups`, `language` (e.g. `"de"`, `"en"`; scheduled or guests: `None`) |
| `event`, `params` | `event`, `params` | trigger and address parameters (`?line=3` → `params["line"]`); button scripts get the parameters of the page the button is on, plus the page's input fields. `event["trigger"]` holds the trigger, after saving also `event["table"]`, `["created"]` and `["id"]` |
| `record` | – | the saved entry (only "after saving") |
| `schicht`, `vorige_schicht` | – | current and previous shift when the run started, in automations too: `schicht["name"]`, `["datum"]` (shift day), `["beginn"]`, `["ende"]` (start, end) as text, e.g. `2026-12-22T22:00:00+01:00`. `schicht` is `None` in a gap |
| `letzte_schichten` | – | up to 6 most recently finished shifts in the same form, newest first. A scheduled script uses it to catch up on runs missed while the background service was down |
| `platz` | – | line and station of the device showing the page: `platz["linie"]` (line), `platz["station"]`; on boards the values of the device, otherwise from the "Workplace" block. Empty texts without a workplace and in scripts without a page; automations have no `platz` |

Entries are dictionaries with `id`, the fields' short names, `created_at` and
`updated_at`.

[Automations](#automations) have no `ui`, `user`, `record`, `session` and `platz`; there `params`
holds the data from `event["daten"]`. On
[boards](#boards-screens-on-the-shop-floor) Python scripts only read: Baukasten
rejects writing, `http.post_json` and `plugin`.

**What Python scripts may do.** Python scripts run in their own process with
[RestrictedPython](https://restrictedpython.readthedocs.io/). Allowed are the
usual language features, your own functions and classes and the modules `math`,
`statistics`, `datetime`, `json`, `re`, `random`, `string`, `decimal`,
`collections`, `itertools`, `functools` (only `reduce`, `partial`, `lru_cache`, `cache`,
`cmp_to_key` and `total_ordering`) and `time`. Not allowed are files, other
modules, `eval`/`exec` and names starting with `_`. Data can only be accessed
through the commands above, and only in the script's own app and tables shared with
it. A run may take at
most 10 seconds, use 512 MB of memory and issue 1,000 commands (configurable,
see [Configuration](#configuration)).

**What JavaScript scripts may do.** JavaScript runs in the browser of the person
who opens the page, with their permissions: what they may not do in the
interface, their script may not do either. The code runs isolated (sandbox
iframe with its own worker): it sees neither the page nor cookies and cannot
open network connections. Free SQL queries and web requests are therefore only
available in Python. The code is readable in the browser by everyone who opens
the page: do not put passwords or keys in it.

**Errors.** An error only aborts the script, never the page. Designers of the
app see it on the page with the line number and a link to the script; other
users do not. The last 10 runs are listed in the editor; for page loads only
failed runs are logged.

### Python library (baukasten-client)

For programs outside Baukasten, such as evaluations in Jupyter, Excel imports or
other services, there is a Python library without further dependencies. It
talks to the [API](#api) and its commands are named as in scripts, so code can be
moved between both. There is no `.sum` and `.avg`; without `limit`, `.all()` and
`.filter()` load everything.

```
pip install ./clients/python
```

```python
from baukasten_client import Client, BaukastenError

bk = Client("https://baukasten.example.com", app="inventar", key="bk_…")
devices = bk.table("gerate")

print(devices.count(kategorie="IT"))
for d in devices.iter(aktiv=True):          # loads page by page
    print(d["bezeichnung"], d["preis"])

new = devices.create(bezeichnung="Camera", kategorie="IT", preis=499.5)
devices.update(new["id"], standort="Warehouse")

try:
    devices.create(kategorie="Unknown")
except BaukastenError as e:
    print(e.status, e.fields)               # 400 and the errors per field
```

More commands: `bk.describe()` (tables and fields), `.replace(id, data)`
(replace an entry completely), `bk.call("name", …)` (custom endpoint),
`bk.request("POST", "ausloesen/<script>/", data={…})` (start an automation). For a
server with a certificate from an internal certificate authority:
`Client(…, cafile="company-ca.pem")`. Details are in `clients/python/README.md`.

### Adding a block to the core

A new standard block lives in a folder of its own, `builder/bausteine/<name>/`, and is
found automatically at start-up. A command creates the folder:

```
python manage.py baustein_neu kpi_ampel --label "KPI traffic light" --gruppe Auswertung --einstellungen entity,field,grenze:number
```

| File | Content |
|---|---|
| `__init__.py` | `register(...)`: name, settings, group, `prepare` function for the data, `template=` and `svg=` (icon in the Designer) |
| `baustein.html` | display; receives `p` (settings) and everything `prepare` returns |
| `test_<name>.py` | tests with `builder.testing.render_baustein(app, "kpi_ampel", user=…, entity=…)` |

`--symbol` and `--hinweis` set the icon and the short text in the block list. The command adds
the block to the block contract and names the next steps (translation, tests, handbook). If a
setting is added later, `python manage.py bausteinvertrag` extends the contract; nothing is ever
removed from it, so that stored pages keep working.
You can then look at it under **Designer → Custom blocks → Gallery**
(`/designer/bausteine/galerie/`): every block appears there with sample data, without
anything being saved. An example of the structure is `builder/bausteine/details/`
(expandable section).

![Block gallery: every block as a card with sample data, groups at the top and search](bilder/bausteine-galerie.png)

Older blocks are still spread out: `register(...)` in `builder/bausteine/blocks.py`, a branch in
`builder/templates/builder/block.html`, an icon in `ICONS` in `static/builder/designer.js`.
They move into folders of their own step by step; keys and settings stay the same.

The test `test_every_block_type_renders` automatically checks that every
registered block renders without errors.

Blocks working with several tables give field settings an `"of"`:
`{"type": "field", "of": "target"}` shows the fields of the table in the setting
`target`; if `of` names a reference field, the fields of the table it refers to.
The designer and the AI validation understand this.

Interactive blocks (shift planning, Kanban, checklist, sliders) register their
action with `register(..., action=function)` and send actions as JSON to
`/a/<app>/p/<page>/b/<block>/aktion/` (`views.block_action`). What is allowed is
read from the block’s saved settings, never from the request; writing goes through
`TableOps` with the person’s permissions. A 409 response with `confirm: true` is a
confirmation: the browser shows it with `BaukastenDialog.confirm` (modal.js) and
sends the action again with `force: true`. Drag and drop comes from
`BaukastenDnD.register(selector, {accepts, drop})` in `dnd.js`.

### Maintaining translations

German is the source language in the code. Texts are marked with `gettext`
(Python), `{% translate %}` (templates) and `gettext()` (JavaScript). After text
changes, in the main folder:

```
python manage.py uebersetzungen pruefen       (which texts are missing?)
python manage.py uebersetzungen ergaenzen     (add new texts empty to the .po files)
(enter translations in builder/locale/en/LC_MESSAGES/*.po)
python manage.py uebersetzungen kompilieren   (build the .mo files)
```

This works without GNU gettext, so also on Windows. The test
`InterfaceTranslationTests` fails as long as an interface text has no English
translation or the `.mo` files don’t match the `.po` files. Date formats go
through translation as well (`gettext("l, j. F Y")` becomes `l, F j, Y` in
English). With GNU gettext, `django-admin makemessages -l en` and
`compilemessages` in the folder `builder/` still work. The compiled `.mo` files are build output and not in
the repository: startup (local, Codespaces, tests) creates them when they are missing or older than
the `.po` file, the image does so while building; gettext is not needed for this. Another language is added via `LANGUAGES` in
`config/settings.py` and a new folder under `locale/`; the language switch in
`templates/builder/_language.html` then needs another button. The handbook and the board guide
have one file per language in `docs/` (`HANDBUCH.md`, `HANDBOOK.en.md`, `TAFELN.md`, `TAFELN.en.md`);
the help shows the one matching the interface language. `python manage.py doku pruefen` reports when
the two differ in structure, code blocks or table rows.

---

## 4. Operating

### Configuration

Everything environment-specific comes from environment variables. Some values can also be changed under `/admin/` →
Settings; what is set there takes precedence (see [Administration](#administration-admin)).

| Variable | Meaning |
|---|---|
| `SECRET_KEY` | long random value; required as soon as `DEBUG` is not set |
| `DATABASE_URL` | e.g. `postgres://user:pass@host:5432/baukasten`; SQLite if not set |
| `SQLITE_WAL` | `1`: SQLite for continuous operation with WAL, IMMEDIATE transactions and a timeout (e.g. Raspberry Pi, `pi-zero/`) |
| `SQLITE_TIMEOUT` | seconds to wait when the SQLite database is locked, default 20 (only with `SQLITE_WAL`) |
| `ALLOWED_HOSTS` | host names of the application, comma-separated |
| `CSRF_TRUSTED_ORIGINS` | e.g. `https://baukasten.example.com` |
| `HTTP_ALLOWED_HOSTS` | hosts that web requests, [webhooks](#events-to-other-systems-webhooks) and AI models may reach, comma-separated |
| `HTTP_TIMEOUT` | timeout for web requests in seconds, default 10 |
| `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | sign-in via Keycloak, see below |
| `OIDC_ONLY` | `1` hides the local sign-in |
| `OIDC_GROUPS_CLAIM` | name of the claim with the groups, default `groups` |
| `OIDC_PROVIDER` | `keycloak` (default), `entra` or `generic`, see [Sign-in via Keycloak](#sign-in-via-keycloak) |
| `OIDC_AUTHORIZATION_ENDPOINT`, `OIDC_TOKEN_ENDPOINT`, `OIDC_USERINFO_ENDPOINT`, `OIDC_JWKS_ENDPOINT`, `OIDC_LOGOUT_ENDPOINT` | the provider's endpoints; required with `generic`, otherwise to override |
| `OIDC_GROUP_MAP` | translate group IDs into names (Entra ID): `<id>=Name,<id2>=Name2` |
| `EMBED_HOSTS` | https hosts the "Embed" block may show, comma-separated |
| `CONNECTION_CHECK_MINUTES` | check connections this often, default 10, 0 = never |
| `CONNECTION_SECRET_<NAME>` | secret for connections, `{secret:NAME}` in the settings |
| `OIDC_SCOPES` | requested scopes, default `openid email profile` |
| `OIDC_GROUP_PREFIX` | only take over groups with this prefix (the prefix is removed), default empty |
| `OIDC_VERIFY_SSL` | verify the identity provider's certificate: `1` (default), `0` or path to a CA file |
| `CACHE_BACKEND` | force the cache: `redis`, `database` or `memory`; by default it follows `REDIS_URL` and `DEBUG` |
| `COOKIE_SECURE` | cookies only over HTTPS, default `true`; `false` only for local installations without TLS |
| `SECURE_SSL_REDIRECT` | redirect http to https (otherwise the ingress does it), default `false` |
| `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD` | HSTS: browsers use only HTTPS for this many seconds; default 0 (off), one year in the manifest |
| `OIDC_DESIGNER_ROLE` | role for the Designer, default `baukasten-designer` |
| `DATASOURCE_<NAME>` | a data source, see [Setting up data sources](#setting-up-data-sources) |
| `SCRIPT_TIMEOUT` | timeout for Python scripts in seconds, default 10 |
| `SCRIPT_MEMORY_MB` | memory limit per Python script (Linux only), default 512 |
| `SCRIPT_MAX_CALLS` | commands per script run, default 1000 |
| `AUTOMATION_PARALLEL` | simultaneous runs of automations (continuous scripts do not count), default 4 |
| `AUTOMATION_MEMORY_MB` | memory limit per automation run (Linux only), default 2048, 1024 in the manifest |
| `AUTOMATION_MAX_TIMEOUT_MINUTES` | longest time limit a script may set, default 240 |
| `AUTOMATION_MAX_CALLS` | commands (`app.table`, `db`, `secret`) per run, default 0 = unlimited |
| `SCRIPT_SECRET_<NAME>` | secret for automations, `secret("NAME")` in the script; set only in the background service |
| `REDIS_PASSWORD` | password for the Redis from `k8s/redis.yaml` |
| `AUDIT_RETENTION_DAYS` | delete audit log entries after this many days, default 365, 0 = never |
| `METRICS_TOKEN` | key for `/metrics` (metrics for Prometheus, see docs/BETRIEB.md); empty = switched off |
| `AI_WRITES` | changes per AI access in 10 minutes (`/mcp/designer/`), default 30, 0 = no limit |
| `KI_ANFRAGEN_PRO_TAG` | questions per person and day to the "AI chat" block, default 200, 0 = no limit |
| `KI_TIMEOUT` | total time for one answer of the AI chat in seconds (several model calls), default 45; keep below `GUNICORN_TIMEOUT` |
| `KI_LITELLM_URL`, `KI_MODELFARM_URL` | address of the providers for per-app AI models, up to `/v1`, e.g. `https://litellm.example.com/v1`. The host counts as allowed |
| `KI_LITELLM_SCHUTZKLASSE`, `KI_MODELFARM_SCHUTZKLASSE` | highest protection class of data that may go to the provider (`SC1`–`SC3`), default `SC1` |
| `KI_LITELLM_WERKZEUGE`, `KI_MODELFARM_WERKZEUGE` | the provider's models can call tools ("look things up in tables"), default `1` |
| `KI_LITELLM_NAME`, `KI_MODELFARM_NAME` | display name of the provider, default "LiteLLM" or "Bosch Model Farm" |
| `KI_SCHLUESSEL_KEY` | key used to encrypt the apps' API keys in the database; empty: derived from `SECRET_KEY`. After a change, managers must enter the API keys again. Before changing `SECRET_KEY`, put the old `SECRET_KEY` here and they stay readable |
| `PUBLIC_RATE` | guest requests on public pages per address and minute, default 120, 0 = no limit |
| `TABLEAU_HOSTS`, `TABLEAU_CONNECTED_APP_*`, `TABLEAU_USER_ATTRIBUTE` | embedding Tableau, see [Tableau](#tableau) |
| `DEFAULT_USER_GROUPS` | groups every person automatically belongs to, default `Viewer` |
| `REDIS_URL` | shared cache in Redis; empty = table in PostgreSQL, see [Scaling](#scaling-and-load) |
| `GUNICORN_WORKERS`, `GUNICORN_THREADS`, `GUNICORN_TIMEOUT` | processes and threads per pod, default 3, 4 and 60 s |
| `GUNICORN_GRACEFUL_TIMEOUT`, `GUNICORN_MAX_REQUESTS` | time for running requests on shutdown (default as `GUNICORN_TIMEOUT`, at least 30 s) and requests after which a process is renewed (default 2000) |
| `GUNICORN_FORWARDED_ALLOW_IPS` | gunicorn accepts proxy information from these addresses, default `127.0.0.1` |
| `DB_CONN_MAX_AGE` | how long database connections stay open, default 60 s |
| `QUERY_TIMEOUT` | timeout for queries a page waits for, default 25 s |
| `SYNC_TIMEOUT` | timeout for mirroring in the background, default 300 s |
| `QUERY_PARALLEL` | simultaneous queries per data source in the whole cluster, default 4 |
| `QUERY_PARALLEL_<NAME>` | the same for a single source, e.g. `QUERY_PARALLEL_DWH=2` |
| `QUERY_WAIT` | seconds a request waits for a free slot, default 2 |
| `LAZY_QUERIES` | `false` loads query blocks directly with the page instead of afterwards |
| `ALERT_CHANNEL` | alerting on background failures and error 500: `off` (default), `teams` (Microsoft Teams webhook), `email` or `api` (HTTP POST); also editable under `/admin/` → Settings |
| `ALERT_TARGET` | alert destination: Teams webhook URL, email address(es) or API URL |
| `ALERT_AUTH_HEADER` | optional `Authorization` header for `ALERT_CHANNEL=api` (e.g. `Bearer …`) |
| `ALERT_REPEAT_MINUTES` | the same failure at most once in this time (minutes, default 60, 0 = every time). Alert from outside, e.g. from an update script: `python manage.py alarm --titel "…" --text "…" [--schluessel …]`, see [Operations](BETRIEB.md#5-überwachung-und-alarme) |
| `PROBLEM_MELDEN_URL` | "Report a problem" link in the footer and on the error page, e.g. `https://github.com/<owner>/<repo>/issues/new?template=fehler.yml` or `mailto:it@company.com`; empty = no link |
| `READ_ONLY` | `1` = read-only mode (maintenance): viewing works, saving does not; can also be switched under `/admin/` → Settings. Only for major updates, database moves, restores |
| `READ_ONLY_TEXT` | Text in the maintenance band while read-only, e.g. "Major update until about 7 pm" |
| `SHIFTS` | shift model, separated by semicolons, default `Früh=06:00-14:00;Spät=14:00-22:00;Nacht=22:00-06:00`; also under `/admin/` → Settings, see [Shift and workplace](#shift-and-workplace) |
| `LOGIN_MAX_FAILURES`, `LOGIN_LOCK_MINUTES` | lock sign-in for this many minutes after this many failed attempts, default 10 and 15, 0 = no lock |
| `PROXY_HOPS` | number of proxies in front of the app (ingress = 1, load balancer in front of it = 2); the sign-in lock and `PUBLIC_RATE` then take the address from `X-Forwarded-For`. Default 0, 1 in the manifest |
| `API_RATE` | requests per API key and minute, API and the app's MCP server combined, default 600, 0 = no limit |
| `CSP` | Content Security Policy: `on` (default), `report-only` or `off` |
| `SESSION_HOURS`, `SESSION_SLIDING` | session length in hours (default 336); `true` = length counted from the last activity |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `EMAIL_TIMEOUT`, `DEFAULT_FROM_EMAIL` | SMTP relay for alerts by e-mail (`EMAIL_TIMEOUT` in seconds, default 10) |
| `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY` | corporate proxy for outgoing connections, see [Corporate proxy and own certificate authority](#corporate-proxy-and-own-certificate-authority) |
| `REQUESTS_CA_BUNDLE`, `SSL_CERT_FILE` | certificate store for outgoing TLS connections; set to the system store in the image |
| `LOG_LEVEL` | default `INFO` |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD` | administrator account that `python manage.py lokal_einrichten` creates; name defaults to `admin`, password required while the account does not exist |
| `ALLOW_SQLITE_IN_PROD` | `1` turns off the warning about SQLite without `DEBUG` in `check --deploy` |
| `DEBUG` | `1` only locally |

### Corporate proxy and own certificate authority

In many corporate networks, outgoing connections go through a proxy that breaks up TLS and
re-signs it with a company CA. Internal services (Keycloak, databases, Tableau) often have
certificates from that CA as well. Without preparation, building the image already fails
(`pip install`: `CERTIFICATE_VERIFY_FAILED`), and later every outgoing connection does.

**Building the image:** put the root certificates as `.crt` (PEM) into `docker/ca/` (not into
the public repository, they are in `.gitignore`; see `docker/ca/LIESMICH.txt`). Proxy and
package mirror apply only while building and do not end up in the image:

```
docker build --build-arg HTTPS_PROXY=http://proxy.company:8080 --build-arg NO_PROXY=.company \
             --build-arg PIP_INDEX_URL=https://artifactory.company/api/pypi/pypi/simple \
             -t registry.company/baukasten:1.1.0 .
```

The image sets `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` and `PIP_CERT` to the system certificate
store (`/etc/ssl/certs/ca-certificates.crt`). pip, requests, the Keycloak login
(`OIDC_VERIFY_SSL` may additionally point to a file of its own), the database drivers and the
alerting therefore trust the company certificates.

**In the cluster:** set `HTTPS_PROXY`, `HTTP_PROXY` and `NO_PROXY` in the ConfigMap (template
in `k8s/app.yaml`). `NO_PROXY` must contain every target in the cluster and in the company
network that does not go through the proxy, at least `localhost,127.0.0.1,.svc,.cluster.local`
and the names of the database and Redis. If you do not want to rebuild the image, mount a
complete CA file (public and company CAs) from a ConfigMap and point `REQUESTS_CA_BUNDLE` and
`SSL_CERT_FILE` at it (example in `k8s/app.yaml` as well).

**Communication matrix** for firewall and proxy requests:

| From | To | Port | Purpose | Setting |
|---|---|---|---|---|
| Ingress | pod `baukasten` | 8000 | user interface, API, MCP | `k8s/app.yaml` |
| `baukasten`, `baukasten-worker` | PostgreSQL | 5432 | storage | `DATABASE_URL` |
| `baukasten`, `baukasten-worker` | Redis (optional, in the cluster) | 6379 | cache | `REDIS_URL` |
| `baukasten` | Keycloak or identity provider | 443 | login | `OIDC_ISSUER` |
| `baukasten`, `baukasten-worker` | databases, Databricks | per source | read-only queries, mirroring | `DATASOURCE_<NAME>` |
| `baukasten`, `baukasten-worker` | approved web services | 443 | web request block, scripts, extensions | `HTTP_ALLOWED_HOSTS` |
| `baukasten`, `baukasten-worker` | AI provider | 443 | AI chat, connection check | `KI_LITELLM_URL`, `KI_MODELFARM_URL`, `HTTP_ALLOWED_HOSTS` |
| `baukasten-worker` | webhook receivers | 443 | events to other systems | `HTTP_ALLOWED_HOSTS` |
| boards | ingress | 443 | pages under `/tafel/` | – |
| machine data gateway | ingress | 443 | hourly values through the API; Baukasten needs no route into the machine network | – |
| `baukasten` | embedded pages (optional) | 443 | check whether a website can be embedded on boards | `EMBED_HOSTS` |
| browser, boards | Tableau Server/Cloud, embedded pages | 443 | embedded dashboards and pages | `TABLEAU_HOSTS`, `EMBED_HOSTS` |
| `baukasten` | Tableau | 443 | Connected App (sign-in) | `TABLEAU_CONNECTED_APP_*` |
| `baukasten`, `baukasten-worker` | Teams webhook, SMTP relay or alert API | 443/25/587 | alerting | `ALERT_CHANNEL`, `ALERT_TARGET` |
| `baukasten-worker` | **whatever automations need** | – | real Python; restrict tightly with a NetworkPolicy | – |
| build environment | PyPI or package mirror, container registry | 443 | only while building | `PIP_INDEX_URL`, base image |
| monitoring | pod `baukasten`, `/metrics` | 8000 | metrics | `METRICS_TOKEN` |

The user interface loads nothing from third-party servers (no CDNs; fonts and scripts are in
the image); browsers only need Baukasten itself and, if used, Tableau and the `EMBED_HOSTS`.

### Local Kubernetes (Docker Desktop)

To try the Kubernetes installation on your own computer:

1. In Docker Desktop under "Kubernetes", create a cluster of type **Kubeadm**
   (one node, uses locally built images directly).
2. In the Baukasten folder run:
   ```
   powershell -ExecutionPolicy Bypass -File k8s\lokal\deploy.ps1 -OhneBeispiele
   ```
3. Open http://localhost:8080 and sign in as `admin`. The password is in
   `k8s\lokal\geheim.env` (`ADMIN_PASSWORD`).

The script builds the image, creates random credentials on the first run, starts
PostgreSQL in the cluster, migrates, rolls out and creates the admin account.
On later runs the database keeps running; if migrations are pending, the script
backs it up first to `k8s\lokal\sicherungen\`. If `geheim.env` is missing although
the database already exists, it stops instead of creating new credentials
(see the operations manual, docs/BETRIEB.md, section 3).
Without `-OhneBeispiele` it also tries to create the example apps; the inventory
demo cannot write its example data source in the cluster, so the script stops
at the end. Create the consent example app afterwards with:

```
kubectl -n baukasten exec deploy/baukasten -- python manage.py beispiel_einwilligung
```

**Testing from a phone or another device on the same network:** with the switch
`-ImNetzwerk` the script additionally allows the PC's current address on the local
network and shows it at the end, e.g. `http://192.168.2.10:8080`. Open that address
in the phone's browser (same WiFi). The router assigns the address; if it changes,
run the script with `-ImNetzwerk` again. Without the switch, only the PC itself is
allowed again on the next run. Use it only on your own network, and classify your
home WiFi in Windows as a "private network".

For an update, run the same script again. It uses the same manifests as
production; what is different locally (no TLS, service on localhost:8080, no
registry, `host.docker.internal` allowed for containers such as n8n) is in
`k8s/lokal/kustomization.yaml`. Log of the last run: `k8s\lokal\letzter-lauf.log`.
Remove everything: `kubectl delete namespace baukasten`.

If Docker Desktop restarts repeatedly, the WSL virtual machine usually has too
little or too much memory: give it enough for Kubernetes (`memory=` in
`%USERPROFILE%\.wslconfig`), but leave enough for Windows.

### Kubernetes

The application is stateless: sessions and data are in the database. Several
replicas run without sticky sessions.

```
Image: ghcr.io/turksat46/baukasten:1.0.0  (built by the "Release" workflow for tag v1.0.0;
                                          own registry: mirror it and set it in k8s/*.yaml)

kubectl apply -f k8s/secret.yaml          (create from secret.example.yaml)
kubectl apply -f k8s/migrate-job.yaml     (creates or updates tables)
kubectl apply -f k8s/app.yaml
kubectl apply -f k8s/worker.yaml          (background service, see below)
kubectl apply -f k8s/networkpolicy.yaml   (network rules, adjust address ranges first)
kubectl exec deploy/baukasten -- python manage.py createsuperuser
```

First adjust image, host name and ingress class in the manifests. For every new
version, roll out the migration job first, then the deployment. `/healthz`
shows that the process is alive, `/readyz` also checks the database connection (readiness
probe). TLS and the redirect from http to https are handled by the
ingress.

### Scaling and load

**Principle:** all apps run together in the same pods; an app is data, not a
separate service. How many pods run depends on the total load, not on the
number of apps. The state lives entirely in PostgreSQL and the cache, so every
pod can answer every request.

**Concurrent requests.** gunicorn runs with threads (`gunicorn.conf.py`):
`GUNICORN_WORKERS × GUNICORN_THREADS` concurrent requests per pod, default
3 × 4 = 12. More pods are added automatically by the HorizontalPodAutoscaler in
`k8s/app.yaml` (2 to 6 pods at 70 % CPU). Updates roll out without downtime
(new pod first, then the old one goes), and during node maintenance one pod
always stays reachable.

**Count database connections.** Every thread holds a connection to PostgreSQL.
Roughly: at most pods × workers × threads + 5 for the background. With the
defaults and 6 pods that is 6 × 3 × 4 + 5 = 77; PostgreSQL allows 100 by
default. If you configure more pods or threads, increase `max_connections` or
put a connection pool such as PgBouncer in front.

**Cache.** Without further settings it lives in a table of the application's
own database (`baukasten_cache`, created by the migration job). That is enough
to start and needs no additional service. With many pods and many live queries,
Redis is faster: apply `k8s/redis.yaml` or use an existing Redis and set
`REDIS_URL` in the Secret. The cache is only a cache; if it fails, no data is
lost.

**External data sources under load.** Three protective mechanisms make sure a
slow source (typically Databricks) does not slow down the whole of Baukasten:

| Mechanism | Effect | Setting |
|---|---|---|
| Lazy loading | pages appear immediately; query blocks load afterwards. A block that would have to wait does not occupy a thread; the browser asks again after 2 seconds. | `LAZY_QUERIES` |
| Shared result | the same query runs only once at a time in the whole cluster; everyone else gets its result or the last state. On errors the last state is shown for up to 24 hours. | "Cache the result (seconds)" per query |
| Limit per source | at most this many simultaneous queries per source, across all pods. Whoever gets no slot receives "busy" instead of waiting. | `QUERY_PARALLEL`, `QUERY_PARALLEL_<NAME>`, `QUERY_WAIT` |
| Timeouts | pages wait at most `QUERY_TIMEOUT` (25 s). Mirroring in the background may take `SYNC_TIMEOUT` (300 s). | `QUERY_TIMEOUT`, `SYNC_TIMEOUT` |

`GUNICORN_TIMEOUT` must be above `QUERY_TIMEOUT`. `QUERY_PARALLEL` depends on
what the source can handle: for a small Databricks warehouse 2 to 4 make sense,
for a PostgreSQL replica rather 10.

**Measured** with one pod (2 workers × 4 threads), cache in PostgreSQL and a
data source whose queries take 3 seconds each, limit 2 at a time: 40 people
open 10 different live pages at the same time.

| | without last state in the cache | with last state |
|---|---|---|
| page visible | after 0.2 s | after 0.2 s |
| data there | median 17 s, at the latest 32 s | median 0.4 s, at the latest 3.4 s |
| another page in between | median 16 ms, 95 % under 25 ms | median 18 ms, 95 % under 40 ms |
| simultaneous queries at the source | at most 2 | at most 2 |

Without cache it takes longer because the source deliberately only gets 2
queries at a time (10 × 3 s ÷ 2 = at least 15 s). What matters: the rest of
Baukasten stays fast, and the source is never overloaded.

**When a separate installation?** If an app must be strictly separated from the
others (business-critical, very high load, special data rules), it gets its own
Baukasten deployment with its own database: the same image, installed twice.
For everything else, the shared installation is simpler and cheaper.

### Setting up data sources

Every data source is an environment variable `DATASOURCE_<NAME>` with a
connection address. The part after `DATASOURCE_` becomes, in lower case, the
name designers choose. The addresses contain credentials and therefore belong
in the Kubernetes Secret (`k8s/secret.example.yaml`).

```
DATASOURCE_STOCK=postgresql://reader:PASSWORD@db.example.com:5432/stock
DATASOURCE_DWH=databricks://token:dapi…@adb-123.azuredatabricks.net/sql/1.0/warehouses/abc?catalog=main&schema=plant
DATASOURCE_LEGACY=mssql://reader:PASSWORD@sql.example.com:1433/legacy?driver=ODBC+Driver+18+for+SQL+Server
DATASOURCE_SHOP=mysql://reader:PASSWORD@mysql.example.com:3306/shop
```

Special characters in passwords or tokens must be URL-encoded (`/` as `%2F`,
`@` as `%40`).

| Kind | Driver | Note |
|---|---|---|
| PostgreSQL | `psycopg`, included | the session is opened read-only |
| Databricks | `databricks-sql-connector`, included | server host name and HTTP path from the SQL warehouse's connection details; token of a service principal with read permissions; additional timeout limit with `&timeout=seconds` |
| SQL Server | `pyodbc` plus ODBC driver 18, **not included** | install in the Dockerfile; connection with `ApplicationIntent=ReadOnly` |
| MySQL, MariaDB | `pymysql`, included | `mysql://…` or `mariadb://…`; the session is opened read-only |

**Important:** Baukasten only accepts queries that start with `SELECT` or `WITH`
and rejects modifying statements. This check is a safeguard, not a replacement
for permissions: create a database user for every data source that may **only
read**, and only the tables that are needed. Every query has a timeout: 25
seconds for pages (`QUERY_TIMEOUT`), 300 seconds for mirroring
(`SYNC_TIMEOUT`); for Databricks, `&timeout=` in the address limits it
additionally. Live results are limited to 2,000 rows, mirrored ones to 50,000.

All designers can use data sources from the environment; [connections](#connections) can be
limited to individual apps. The results of saved queries can be seen by everyone who may use the
app. If the database reports an error (connection, SQL), only people who may edit the app see
its wording in the CSV export and in JavaScript scripts; everyone else reads "The query failed",
the details are in the server log.

### Connections

Instead of `DATASOURCE_<NAME>`, data sources can also be set up under `/admin/` →
**Connections**, without a restart. The type is a driver (built in or from a plugin); the form
for the settings comes from the driver. **Never credentials in plain text:** the settings
contain `{secret:LAGER}`, the value comes from `CONNECTION_SECRET_LAGER` (secret
`baukasten-verbindungen`, template in `k8s/secret.example.yaml`). "Only for these apps" limits a
connection to individual apps; other apps do not see it and cannot query it through scripts
either.

The background service checks active connections every `CONNECTION_CHECK_MINUTES` (default 10)
and alerts on failure; the result appears in the list and under `/metrics` as
`baukasten_connection_up`. The action "Check now" in the list checks immediately. For firewall and proxy
requests, a command lists all outgoing targets (with `--hosts` only the host names):

```
python manage.py kommunikationsmatrix
```

**AI models** are connections too: kind "AI model", type `openai`. Settings: base URL up to
`/v1` (e.g. `https://litellm.example.com/v1`), model name, key as `{secret:LITELLM}`, **highest
protection class** (`SC1`, `SC2` or `SC3`) and whether the model can call tools. The host must
be listed in `HTTP_ALLOWED_HOSTS`. The check calls `/models`. Several models with different
protection classes are possible, e.g. LiteLLM up to SC2 and the internal model farm up to SC3.
The [AI chat](#ai-chat) block uses them.

**Protection class of a data source:** every connection of kind "Data source" has a protection class
under "Sharing" (default SC1, machine data at least SC2). Apps whose queries or scripts use the source have at
least this protection class ([Protection class and data owner](#protection-class-and-data-owner)).
AI models use the highest protection class in their settings instead.

### Background work

The **background service** `python manage.py hintergrund --dauerhaft` starts,
watches and stops the scripts of [automations](#automations). Every 30 seconds
it also handles the scheduled scripts of normal apps and the mirroring of
queries. In Kubernetes this is the deployment `baukasten-worker` from
`k8s/worker.yaml`: exactly one pod that runs permanently and replaces the
former CronJob (when switching: `kubectl delete cronjob baukasten-hintergrund`).
Without `--dauerhaft` the command handles the work of normal apps once, no
automations.

How the service works:

- Every run is its own process. Up to `AUTOMATION_PARALLEL` runs work at the
  same time, continuous scripts on top. The pod therefore needs memory for these
  runs; the manifest's limit is 4 GiB.
- A lock in the database with a heartbeat every two seconds makes sure a script
  never runs twice. If the pod dies hard, the next service frees the locks after
  90 seconds and records the run as "cancelled".
- On shutdown (deploy, restart) running scripts get SIGTERM and have ten
  seconds to clean up. They then count as "cancelled"; continuous scripts restart
  right away with the new pod, scheduled scripts at their next slot.
- A heartbeat file serves the `livenessProbe`: if the service hangs, Kubernetes
  restarts it.

**Secrets for scripts** live in the secret `baukasten-skript-geheimnisse`
(template in `k8s/secret.example.yaml`, locally `k8s\lokal\skript-geheim.env`),
one entry `SCRIPT_SECRET_<NAME>` each. Only the worker pod gets this secret.
All automations see all entries; only put credentials there that automators
may use.

**Libraries** for automations are listed in `requirements-automation.in` and
are baked into the image (one environment for all).

Errors are in the pod's log and in the app (for scripts under "Recent runs", for
queries under "Last sync").

The service **also** delivers events to [webhooks](#events-to-other-systems-webhooks), checks connections and
cleans up:

| What | Deleted when |
|---|---|
| Audit log | after `AUDIT_RETENTION_DAYS` (default 365 days) |
| Events for webhooks | after 14 days, pending ones stay |
| Script runs | the last 20 per script and the last 30 per automation are kept |
| Expired sessions | **not automatically**: `python manage.py clearsessions`, see [Operations](BETRIEB.md#2-regelmäßige-aufgaben) (German) |

### Sign-in via Keycloak

Without `OIDC_` variables, users sign in with local accounts (managed under
`/admin/`). With the variables, the sign-in page shows "Sign in with company
account".

In Keycloak:

1. Create a client of type "OpenID Connect" with client authentication.
2. Valid redirect URI: `https://<host>/oidc/callback/`. Post-logout redirect:
   `https://<host>/`.
3. Give the client a mapper "Group Membership" named `groups` and switch on
   "Add to userinfo" so that groups arrive.
4. Create the role `baukasten-designer` and assign it to the people who build
   apps.

In Baukasten: `OIDC_ISSUER` is the address of the realm, for example
`https://keycloak.example.com/realms/company`. Client ID and secret come from
the client.

On the first login the user is created. Name, email, groups and the designer
role are taken from Keycloak on **every** login; whoever loses the role there
also loses it here on the next login. [Teams](#teams) stay untouched, even if Keycloak sends a
group of the same name. A local account with a password is never
taken over by a Keycloak account of the same name.

**Other providers.** `OIDC_PROVIDER=entra` for Microsoft Entra ID (issuer
`https://login.microsoftonline.com/<tenant>/v2.0`, groups as object IDs, names through
`OIDC_GROUP_MAP="<id>=Controlling,<id2>=Lager"`, designers through the app role
`baukasten-designer` in the `roles` claim). For any other provider `OIDC_PROVIDER=generic`; the
endpoints come from:

```
python manage.py oidc_endpunkte https://sso.example.com/realms/firma
```

### Permissions

| Who | May |
|---|---|
| Users | use published apps that are shared with everyone or with one of their groups; within them the pages visible to everyone or to one of their groups ([Who sees a page](#who-sees-a-page)) and the tables they may read or change ([table permissions](#who-reads-and-changes-a-table)); public pages need no sign-in at all |
| Device (board) | only view the pages released for it, see [Boards](#boards-screens-on-the-shop-floor) |
| Designers | edit their own apps and apps they were invited to; create new apps and custom blocks, create teams |
| Team owners and deputies | maintain the members of their [team](#teams); owners additionally rename, hand over, delete |
| Automators | additionally create and edit [automations](#automations) (real Python in the background) |
| Owner of an app | additionally manage co-editors, delete the app, set [protection class and data owner](#protection-class-and-data-owner) (SC3 only administrators) |
| Administrators (superusers) | additionally all apps in the Designer and `/admin/`: users, groups, all data; raise apps to SC3 |

A designer is whoever has the designer role in Keycloak, or locally the
permission "May edit apps in the designer" or staff status. Staff accounts also
see the link "Admin" in the header.

An automator is whoever belongs to the group **Automatisierer** (the update
creates it with both permissions; an administrator adds members under
`/admin/` → Groups, with Keycloak a group of the same name). Staff status alone
is not enough, because automations run arbitrary code on the server. Only
automators can be invited as co-editors of an automation.

**Owners and co-editors.** Whoever creates an app is its owner and can invite
co-editors; details in [Owners and co-editors](#owners-and-co-editors).

**Default groups.** Every person automatically belongs to the group **Viewer**:
when created, on every sign-in and when synchronised with Keycloak. Existing
users were added during the update. Which groups these are is set by
`DEFAULT_USER_GROUPS` (comma-separated, empty = none). What the group may do is
determined by its permissions under `/admin/` → Groups. An app restricted to
"Viewer" is therefore open to all signed-in people.

A group's view permissions ("Can view …") only apply in the administration under
`/admin/`, which only people with staff status can reach. Do not give a default
group permissions for users and sessions there, otherwise every person with
staff status sees other people's data.

### Administration (/admin/)

The administration is organised by app:

- **Home page:** at the top a table of all apps with the number of tables,
  entries, pages and scripts, and "View data".
- **View data:** shows every table of an app with real columns, 50 entries per
  page, newest first. A click on the number opens the entry.
- **Opening an app** shows its tables (with a link to the entries), pages,
  scripts, queries, API keys, versions, owner and co-editors on one page.
- **Lists** (entries, fields, scripts, script runs, queries, keys, versions) can
  be filtered by **app** on the right, entries additionally by table. The search
  for entries searches the whole content.
- **An entry** shows its fields readably at the top and below the content as
  JSON for editing.

**More areas:** "Group origins" (teams with owners and deputies), "AI access keys to the designer" (also delete
those of others), "Connections" (superusers only), "Devices" and "Audit log" (both view only; boards are managed
under `/geraete/`). Superusers see installed plugins and their errors under `/verwaltung/plugins/`.

**Settings** (superusers only): under `/admin/` → Settings a few business
values can be changed without a restart: guest requests per minute, changes per
AI access, audit log retention, time limit and calls of scripts in normal apps,
longest time limit for automations, the [shift model](#shift-and-workplace),
"Read-only (maintenance)" (see below) and **failure alerting for background jobs**
(Off, Microsoft Teams webhook, Email, or API call via HTTP POST with target address
and optional `Authorization` header). An empty field means the value from the
environment applies (shown next to the field). Changes take effect in all pods
within 30 seconds and appear in the audit log. Credentials and technical values
(database, hosts, Keycloak) are deliberately not here; they stay in environment
variables.

**Release notes:** what a version brings is written in `CHANGELOG.md` ("Kurz
gesagt" as title, "Für Nutzer" as text) and taken over on rollout. Your own
notices, e.g. about maintenance, go under `/admin/` → Release notes. Once
published, they appear for everyone on the page **About
Baukasten** (`/ueber/`), reachable via "Baukasten 1.x · What’s new?" at the
bottom of every page. If there is news someone has not seen yet, the link lights
up. Drafts are visible to superusers only.

**System notices:** for short-term notices to everyone, e.g. "Update today at 6 pm,
about 10 minutes of downtime", use `/admin/` → **System notices** (also linked on the
admin start page). A notice has a type (information, warning, maintenance), an optional
link and an optional time window: empty "Show from" means now, empty "Show until" means
until someone switches it off. It appears as a prominent band below the header (type as heading, icon in a coloured
circle; warnings and maintenance are more strongly tinted) on every
page, in all apps and, if ticked, on the login page. Everyone can hide it for themselves
with × (remembered in the browser); if you change the text, it shows again. For
maintenance nobody should miss, untick "Dismissible". The "Status" column shows whether
a notice is visible now, scheduled, expired or off.

**Read-only (maintenance):** normal updates run without interruption and need nothing. For the
rare cases where that is not possible (major update with a large data migration, database move,
restore) there is the switch **"Read-only (maintenance)"** under `/admin/` → **Settings** (or
`READ_ONLY=1`). Everyone can view, nobody can save; saving shows a page "Viewing only right now, no saving",
API and MCP answer 503 with `Retry-After`. Scheduled scripts, syncs and automations do not start,
running ones finish normally. Everyone sees a fixed maintenance band; set its text with
"Text in read-only mode". Paired boards keep showing their pages; new ones cannot be paired, and the device
list shows "No connection" because the sign of life is not saved either. Superusers can still make
changes so they can switch it off again.

![Saving in read-only mode](bilder/nur-lesen.png)

![System notices on the start page: maintenance (fixed) and information (dismissible)](bilder/systemmeldung.png)

Apps, tables, fields and pages are better built in the Designer: input is
checked there and pages stay consistent. The administration is meant for the
overview, for corrections, and for users and groups.

### Company logo and design

- **Logo:** put the official logo file as `logo.svg` or `logo.png` into
  `builder/static/builder/brand/`. It appears in the header to the right of
  "Baukasten", separated by a vertical line, and on the sign-in page on a white
  background. Notes are in the file `LIESMICH.txt` in this folder. No logo is
  included on purpose: use the original file from your brand portal and follow
  its rules. Logo files are excluded from Git via `.gitignore` so they do not
  end up in a public repository.
- **Colours, font, rounding:** defined as variables in
  `builder/static/builder/theme.css`. A company stylesheet can be included in
  `templates/base.html` after `theme.css`. The colours for dark mode are in the
  same file in the block `html[data-theme="dark"]` (and again for "automatic" in
  `@media (prefers-color-scheme: dark)`); if you change colours, change both
  versions.
- **Font:** IBM Plex Sans is included locally (SIL Open Font License). Nothing
  is loaded from the internet.

After changes to static files the image must be rebuilt (`collectstatic` runs in
the Dockerfile).

### Security

- **Sign-in** is required for all pages, except pages a designer explicitly
  made public. The API and the MCP server require a key.
- **Boards** sign in as a device, not as a person. Their cookie only works under
  `/tafel/`, code and token are stored only as a hash, and failed pairing attempts
  are throttled like the sign-in. The code is valid for 15 minutes and once, the cookie for
  400 days from the last use. Lock a lost device with "Revoke access".
- **Workplace:** line and station of a browser are in a signed cookie. They prefill forms and
  filter, but they are not access protection.
- **Uploaded files:** images only as PNG, JPEG, GIF or WebP up to 5 MB, detected by content, not by
  name (no SVG). They are stored in the database and served so that no script inside them can run.
- **AI models:** the apps' API keys are encrypted in the database (`KI_SCHLUESSEL_KEY`) and never
  shown again. Only the server calls the model, the chat is not stored.
- **In plain text in the database** are the webhook secrets and the `Authorization` header for
  alerting if it is entered under `/admin/`. So treat backups like credentials.
- **Permissions** are checked on the server: access to apps, designer
  permission per app (owner, co-editors), creating/editing/deleting per table,
  write permission of the API key, and for guests only the forms and script
  buttons of public pages.
- **Input** is escaped automatically in templates. The HTML of custom blocks is
  cleaned (see above). The CSV export defuses cells that Excel would execute as
  formulas.
- **Web requests** only go to allowed hosts (`HTTP_ALLOWED_HOSTS`), so internal
  addresses cannot be queried through the Designer. Tableau dashboards are only
  embedded from `TABLEAU_HOSTS`.
- **API keys** and **AI accesses** are only stored as a hash. An AI access acts
  with the Designer rights of its person; whoever holds it can change apps in
  that person's name (but not publish, make anything public or switch scripts
  on). If the person loses the designer right, the access stops working.
- **Python extensions** run with all permissions of the application. Only
  reviewed code belongs in the folder `extensions/`.
- **Python scripts from the Designer**, on the other hand, run isolated: own
  process without environment variables (so without passwords, keys and
  database access), RestrictedPython, time limits and on Linux memory and file
  limits. They reach data only through Baukasten's commands and only in their
  app. Residual risk: a bug in RestrictedPython could allow a script more. If you
  must protect against that, run scripts in a separate container without network
  access; this is not built in yet.
- **Automations** run real Python; whoever may build them can run arbitrary
  code in the worker pod. Hence only the group "Automatisierer". It is still
  hardened: scripts only run in the worker pod, never in the web pod; they start
  without environment variables; on Linux the service makes itself
  "non-dumpable" (`PR_SET_DUMPABLE`) so a script cannot read its credentials
  through `/proc`; the pod has no Kubernetes token; if it runs as root, scripts
  run as `nobody`. Scripts reach tables only through Baukasten's commands and
  only in their own app. **Not isolated** is the network: scripts reach
  everything the pod reaches. Redis therefore requires a password; NetworkPolicies
  can restrict the worker further.
- **JavaScript scripts** run in the browser in a sandbox without access to the
  page, cookies and the network, with the permissions of the respective person.
- **Data sources and connections:** credentials only in environment variables or Secrets; they
  never appear in the interface and are removed from error messages. Read-only
  users in the database are mandatory.
- **Public pages** are limited to `PUBLIC_RATE` requests per address and minute.
- **Audit log:** who changed what when, per app, see [Audit log](#audit-log). Changes made
  directly in the database are not recorded.
- **Sign-in throttled:** after `LOGIN_MAX_FAILURES` (default 10) failed attempts per account
  (five times as many per address), sign-in is locked for `LOGIN_LOCK_MINUTES` (15), even with
  the right password; this applies to `/admin/` as well. With Keycloak and `OIDC_ONLY`,
  Keycloak takes care of it. Behind the ingress the address comes from `X-Forwarded-For`
  (`PROXY_HOPS`); otherwise everyone would share the ingress address and lock each other out.
- **API limited:** at most `API_RATE` (600) requests per key and minute, above that `429`. The app's MCP server counts as well.
- **Content Security Policy:** every page forbids third-party scripts, `eval`, plugins and
  being embedded in other sites; inline scripts need a per-request nonce. The `TABLEAU_HOSTS`,
  the `EMBED_HOSTS` and the identity provider are allowed in addition. Use `CSP=report-only` to try it out.
- **Sessions:** two weeks by default. `SESSION_HOURS=10` with `SESSION_SLIDING=true` signs
  people out after ten hours without activity (as in the manifest).
- **Kubernetes:** the manifests meet the Pod Security Standard "restricted" (no root,
  read-only file system except `/tmp`, no Linux capabilities, seccomp);
  `tools/manifeste_pruefen.py` checks this in CI. `k8s/networkpolicy.yaml` locks the namespace
  down and only opens what is needed; above all, the worker should no longer reach the
  network freely.

### Backup

All content is in the database: apps, data, photos, versions, users. Back it up
regularly. Versions do not replace this, because they contain no data.

In addition, keep the **secrets** (Kubernetes Secrets) in a safe place. Without the old
`KI_SCHLUESSEL_KEY` (or `SECRET_KEY` if it is empty), the API keys of the AI models are unreadable after a
restore and must be entered again. Details:
[Operations](BETRIEB.md#4-sicherung-und-wiederherstellung) (German).

---

## Frequently asked questions

**I don't see an app that should exist.**
Either it is not published yet, or it is restricted to groups you are not in.
Your profile shows your groups; whoever built the app sees under "Settings and
sharing" who it is shared with.

**I don't see the link "Designer".**
You lack the designer permission. With a company account, Keycloak grants it via
the role `baukasten-designer`, otherwise the administration does.

**I can't find an app in the Designer.**
It belongs to someone else. Ask its owner to add you as a co-editor.

**I accidentally broke something on a page.**
If a version was saved: restore it in the app under "Versions". No data is lost.
Without a version the structure cannot be recovered; so save a version before
larger redesigns.

**A block shows a red-bordered notice.**
It is missing a setting, usually the table or the field, or the table was
deleted. Click it in the page designer and fill it in on the right.

**A script reports an error.**
Designers of the app see the error on the page with the line number and a link.
In the editor, "Save and test" shows output and errors; "Recent runs" and your
profile list earlier errors. Other users do not see script errors, only that the
block stays empty.

**The live data from Databricks loads very slowly.**
The SQL warehouse is probably asleep and must start first. For live displays use
a running warehouse or mirror the query into a table.

**A query block shows "loading" or "busy".**
The data source is currently receiving as many queries as operations allows. The
block retries by itself. If this happens often: increase "Cache the result (seconds)", mirror
the query or ask operations to adjust `QUERY_PARALLEL` for this source.

**A Tableau view stays empty.**
Check that you are signed in to Tableau (or that the Connected App is set up),
that the server is listed in `TABLEAU_HOSTS` and that Tableau allows embedding
for Baukasten's address. The link below the block opens the dashboard directly
in Tableau.

**My API call returns 401.**
The key is missing, wrong or belongs to another app. It must be in the header
`Authorization: Bearer bk_…`. With **403** the key may only read or the table
does not allow the action, with **404** the table is not enabled.

**I didn't copy my API key.**
It cannot be shown again. Delete it (in your profile or in the app) and create a
new one.

**How do I get data into Excel?**
Once: put the block "CSV export" on a page and download. Regularly: Power Query
in Excel with the API, or the Python library.

**Where do I see all data of an app at a glance?**
As an administrator under `/admin/` → "View data" for the app.

**The AI chat does not answer or rejects my question.**
The message in the chat states the reason. Often the daily limit is reached, or no model may process data of the
app's [protection class](#protection-class-and-data-owner). If it "cannot be reached", ask operations.

**The screen on the shop floor shows "Pair board".**
Its access was revoked, or the browser deleted its cookies. Create a new code under `/geraete/` and type it
in on the screen. More: [Boards](TAFELN.en.md#when-something-is-wrong).

**I cannot set a status or can no longer change an entry.**
An [approval](#checklist-and-approval) applies to this value: only certain groups may set it, or you created
the entry yourself ("Four eyes"). This also applies to owners and administrators.

**I cannot save anything, it says "Viewing only right now, no saving" everywhere.**
Operations has switched on read-only mode for maintenance. Afterwards everything works as usual.

**How do I switch the handbook to German?**
Select **DE** in the language switch in the top right. The choice is remembered.

## Current limitations

- **Tested** with SQLite and PostgreSQL: all automated tests (number and coverage in CI
  under "Actions") and runs in the browser (Chrome),
  including Python and JavaScript scripts, live display and mirroring with a
  SQLite data source, and the Python library against a real server. With
  PostgreSQL (for Baukasten and as a data source) and gunicorn as in the
  container, the load test from [Scaling](#scaling-and-load) ran, once with the
  cache in PostgreSQL and once with Redis. The Docker build and the local
  manifests run on Kubernetes in Docker Desktop with PostgreSQL 16. Tableau
  embedding was tested with Tableau Public. In the local production-like environment
  (`k8s/lokal/plattform/`, Docker Desktop) the production manifests run via Argo CD with
  ingress, TLS from an own certificate authority and sign-in via Keycloak 26 (realm
  `baukasten`, groups and designer role), walked through in the browser. MariaDB 11.4 and
  MySQL 8.4 are tested as data sources, and so is running without Redis (the cache fails
  over, sign-in keeps working). **Not tested:** a real production cluster with the company's
  ingress and the company's Keycloak (e.g. with groups from oneIdm), a Tableau Connected App,
  and connections to other real databases (e.g. SQL Server, Oracle). For Databricks only the way the address is passed to the driver
  and the way errors arrive have been checked; a connection to a real warehouse
  is missing.
- **Scripts:** every Python run starts its own process (about 0.1 to 0.3
  seconds). Scripts on page load make the page correspondingly slower.
  JavaScript scripts need a current browser.
- **Automations:** schedules are accurate to a few seconds. There is one worker
  pod; all scripts share its CPU and memory and one library environment (no
  packages of their own per script). Secrets apply to all automations. The Designer
  shows errors; [alerting](BETRIEB.md#5-überwachung-und-alarme) (Teams, e-mail, API) can notify. The pod's network is only
  restricted with `k8s/networkpolicy.yaml`. On Windows (development) there is no memory limit, and "Stop" ends
  the process immediately without cleanup.
- **Data sources:** set up by operations (environment variables or connections under
  `/admin/`), not in the Designer; sources from the environment are open to all apps,
  connections can be limited to apps. Mirrored tables do not
  trigger "after saving" scripts.
- **Permissions** apply per app, per table (read and change by group) and per
  page (visibility by group), not per entry or field. The exception are
  [approvals](#checklist-and-approval): they lock single entries by status. In the Designer there is
  only "may edit the whole app", no permissions per page or script. Custom blocks and presets apply to all designers.
- **Concurrent editing:** pages in the page designer and scripts in the script editor
  (apps and automations) check their state on save (`409 Conflict`). If someone else
  has saved in the meantime, nothing is overwritten: the Designer reports a conflict
  and asks you to reload; your version is still in the editor so you can carry it
  over. Nothing is merged.
- **Versions** are created at the push of a button, and automatically before a restore, before loading an app
  file and before changes through an AI access. Not on normal changes in the Designer. They contain no data.
  Tables are never deleted when restoring.
- **API:** no sorting other than by `id`, filters only on equality.
- **Shift model:** there is one for all apps and all weekdays, with at most twelve shifts.
- **Shared tables** of other apps are read-only, not available through API or MCP and not for guests.
- **AI chat:** it keeps no history on the server and deletes no entries.
  So far the protection class only affects the AI chat; otherwise it is a note.
- **Boards, handheld scanners and machine data:** not yet tried on real TVs, handheld scanners or machines.
  The gateway has only been checked with a simulator and test servers, on Windows not at all.
- **Tour:** for signed-in people the server remembers that they have seen the tour (also
  on other devices); for guests only the browser.
- **Translation:** interface and handbook in German and English; app contents
  can be translated (see [Translating an app](#translating-an-app)). The
  placeholders `nutzer`, `app`, `datum` in custom blocks are single-language.
  The check `python manage.py uebersetzungen pruefen` (runs in CI) reports no missing
  interface translations; app contents are translated in the Designer
  or by an AI through the Designer MCP.
- **Accessibility:** keyboard operation and labels are taken into account; a
  check against a standard (e.g. WCAG) has not taken place. In the page designer
  you can navigate blocks with arrow keys, reorder them with `Alt + Arrow`,
  remove them with `Delete` and save with `Ctrl+S`.

## Glossary

| Term | Meaning |
|---|---|
| App | an application in Baukasten, consisting of tables and pages |
| Table | one kind of entry, for example "Devices" |
| Field | one piece of information per entry, for example "Price" |
| Entry | one record in a table |
| Page | what users see; consists of blocks |
| Public page | a page reachable without sign-in |
| Block | an element of a page, for example a list or a metric |
| Preset | a pre-configured block for reuse |
| Short name | technical name in addresses, API and code, for example `gerate` |
| Version | saved structure of an app, without data |
| Designer | area for building apps; also the role of the people allowed to do so |
| Owner, co-editor | the person who created an app and the designers invited to edit it |
| Default group | group every person automatically belongs to (Viewer) |
| OpenAPI, Swagger | standard for API descriptions and the interface that displays them and lets you try them out |
| MCP | Model Context Protocol: the standard through which AI agents use the app's tables as tools |
| Administration | the area under `/admin/` for users, groups and the overview of all data |
| Data source | an external database set up by operations, e.g. a Databricks SQL warehouse |
| Query | saved SQL against a data source, shown live or mirrored |
| Mirroring | regularly copying a query's result into a table |
| Script | Python or JavaScript code that runs on a trigger |
| Translation | the English version of an app's texts, maintained in the Designer |
| Connection | data source or AI model, set up under `/admin/` without a restart |
| Automation | real Python that runs in the background on a schedule or continuously |
| Webhook, event | message to another system as soon as something happens in an app |
| Team | group whose owners maintain it themselves in Baukasten |
| Protection class, data owner | how confidential an app's data is (SC1 to SC3) and who is responsible for it |
| Board, device | screen that shows released pages without a person signing in |
| Workplace | line and station where a browser or device stands |
| Shift day | day a shift counts towards; after midnight the night shift still belongs to the previous day |
| Checklist | field with items to tick off |
| Approval, four eyes | rule which group may set a status, if wanted not the person who created the entry |
| Master data | table that other apps may read, for example equipment |
| AI chat | block that answers questions about the app's tables |
| AI access | key with which an AI changes apps in the Designer in a person's name |
| Gateway | program next to the machines that sends hourly values to Baukasten |
| System notice | band with a notice for everyone, for example before an update |
| Read-only | maintenance mode: viewing works, saving does not |
