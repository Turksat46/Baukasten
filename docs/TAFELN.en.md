# Boards: screens on the shop floor

[Deutsche Fassung](TAFELN.md)

<img src="../builder/static/builder/logo.svg" alt="Baukasten logo" width="56">

This page explains how boards work from start to finish: what a board is, how a screen gets its pages, what it
may do and what happens when something fails. The short version for everyday use is in the
[handbook](HANDBOOK.en.md#boards-screens-on-the-shop-floor), the reasons for the decisions are in
[ADR 0019](adr/0019-geraete-zugang-fuer-tafeln.md) (German).

> **Status:** checked in a browser on a PC (1920 × 1080 and 1280 × 720). Boards have not yet run on a real TV on
> the shop floor. So go through the [checklist](#checklist-before-first-use) before you use one for the first time.

![Board "Linien-TV": key figures and faults of the line, below them the Baukasten logo, page title, page number and clock](bilder/tafel-linien-tv.png)

## How it works

A **board** is a screen that shows selected Baukasten pages in turn, in full screen, without anyone signing in.
It only displays; nothing on it can be operated.

The idea behind it: **the screen signs in as a device, not as a person.** Someone releases pages once for exactly
this device. After that the device may read these pages and nothing else.

| Part of the system | What it is | Who decides |
|---|---|---|
| **Page** | a normal page of an app, built to be read from a distance | whoever edits the app |
| **Device** | the entry for one screen: name, line, station, page change, light or dark | designers, under "Devices" |
| **Release** | "This page may be shown on this device", with an order | whoever may edit the app of the page |
| **Pairing** | connects the real screen to the device with a one-time code | whoever manages the device |
| **Workplace** | line and station of the device; pages can adapt to them | entered at the device |

```mermaid
flowchart LR
    A[App with pages] -->|Release with order| G[Device<br>name, line, station]
    G -->|One-time code, 15 minutes| B[Screen<br>opens /tafel/]
    B -->|fetches the next page| G
```

### One page for all lines

You do not have to copy pages for each line. If a block has the condition `Line = my-line`, Baukasten fills in the
line of the device. Ten screens can show the same page, each with the figures of its own line. Python scripts of the
page get the workplace as `platz["linie"]` and `platz["station"]`. More about this:
[Shift and workplace](HANDBOOK.en.md#shift-and-workplace).

Important: the line at the device must be spelled exactly as in the data. Otherwise the lists stay empty.

### Three ways to show a page large

| | Board (paired device) | Board mode | Public page |
|---|---|---|---|
| Address | `/tafel/` | page with `?ansicht=tafel` | page of the app |
| Sign-in | none, the device is paired | a person is signed in | none |
| Who sees the data | whoever stands in front of the screen | whoever stands in front of the screen | anyone who knows the address and can reach Baukasten |
| Can be operated | no | yes, with the person's permissions | what the page allows for guests |
| Page change | automatic | no | no |
| Meant for | permanent screens at the line | meetings, projectors, a quick large view | content that is public on purpose |

**For screens at the line, always use a board.** A public page exposes production data, and an account that stays
signed in lets anyone at the keyboard act in that person's name.

## Setting up a screen

1. **Create a device:** Designer → **Devices** → "New device". Enter a name (e.g. "Board Assembly 3"), line and station.
2. **Release pages:** tick the pages; the number next to each one sets the order. Below each page you see what differs
   on the board, for example a locked table.
3. **Settings:** "Change page every … seconds" (5 to 3600, default 30) and the appearance. "Save".
4. **Create a code:** "Create new code". It is shown only once and is valid for 15 minutes.
5. **Pair:** open `https://<your-baukasten>/tafel/` on the screen and type the code. Upper or lower case and the hyphen
   do not matter.
6. **Full screen:** click anywhere on the page once, or start the browser in full screen or kiosk mode.

![Pairing on the screen: Baukasten logo and input field for the code](bilder/tafel-koppeln.png)

**To try it out** with made-up data:

```powershell
python manage.py beispiel_werk --neu --tafel "EPS-3 Servoeinheit"
```

The command replaces existing plant apps with fresh ones, creates a screen for this line and prints the code. The
sample data depends on the current shift, so run it shortly before a demonstration.

## What the screen shows

- **Page:** as large as possible. If it does not fit on the screen at a readable size, the board shows it section by section.
- **Footer:** the Baukasten logo on the left, next to it app and page, on the right the page number ("2 / 4") and the
  clock. The clock follows the server, even if the TV's own clock is wrong.
- **Time left:** the narrow bar above the footer fills up until the next page change. It is missing if the board shows only
  one page or has no connection.
- **Red bar at the top:** only without a connection, see [Troubleshooting](#when-something-is-wrong).

At every page change the board fetches the page fresh from the server. Blocks with automatic refresh reload in between.
Changed releases, orders and settings apply from the next change, without anyone walking to the screen. After an update
of Baukasten or a new host in `EMBED_HOSTS` the board reloads itself as well.

![The same board in dark appearance](bilder/tafel-dunkel.png)

## Building good board pages

- **One question per page.** "Is the line running?", "How is the shift doing?", "What is blocked?"
- **Keep it short:** a handful of key figures and one list with four or five rows at most. Then nothing has to be shown in sections.
- **Traffic light colours** through the thresholds of the key figure, so that anything unusual can be seen from a distance.
- **Conditions fixed in the block**, e.g. `Line = my-line`, `Shift = current-shift`, `Status != Fixed`. Filters that
  someone would have to click do not exist on the board.
- **The "Shop floor" display** in the page designer suits boards and line PCs.
- **Keep pages for input separate:** reporting and editing on their own pages for the line PC, display on the board page.
- **Look at it first:** "Board mode" below the page shows it in full screen, but with your own permissions. What the
  device cannot show is listed below the page where you release it.

**Examples to learn from** (`beispiel_werk`, in German): "Linien-TV" (line TV) with four pages in turn, "Stunden-Tafel"
(target and actual per hour), "Andon & Störungsmeldung" (andon and fault reports, page "Andon-Tafel") and
"Shopfloor-Management (SQDCP)" (page "Tafel").

## Showing external websites

A board can also show someone else's website, for example a dashboard or a weather map, in turn with your own pages and
for viewing only:

1. **Approve the host:** operations add the host to `EMBED_HOSTS`, e.g. `weather.example.com` (https only, several separated
   by commas), and restart Baukasten. If the website redirects, say from `example.com` to `www.example.com`, both are needed.
2. **Create a page:** in an app, create a new page with the "Embed" block and enter the address. If the page contains nothing
   else, the website fills the whole screen above the footer. The setting
   "Height in pixels" is then ignored; it applies next to other blocks, in the app and in board mode.
3. **Release it:** tick it on the device like any other page. After saving, a warning appears there if the website cannot
   be embedded.

Keep in mind:

- **No input:** clicks and keys do not reach the website; forms and new windows are blocked. So a cookie notice cannot be
  clicked away either, and there is no scrolling: you see the upper part.
- **Many websites forbid embedding**, above all search engines, social networks and pages with a sign-in. The operator of the
  website decides this, and Baukasten does not work around it. The board then shows the reason instead of an empty area.
  For your own systems, their operations can allow it (`Content-Security-Policy: frame-ancestors https://<your-baukasten>`).
- **No sign-in:** pages that require an account do not work. Some systems offer public or shared links for this. Such a link
  is then readable in the app.
- **The screen loads the website itself.** It must reach it through its own network, and its operator sees the request.
- **Size:** the board enlarges external websites only next to other blocks. If the text is too small on its own, use the
  browser zoom on the screen.
- **If only the external website fails**, no red bar appears: the bar reports the connection to Baukasten.

## What a board may do

| May | May not |
|---|---|
| show released pages of published apps | show other pages, not even through their address |
| read tables that a block on these pages shows | read tables that only certain groups may read |
| read tables of other apps if they are [shared](HANDBOOK.en.md#master-data-for-several-apps) with the app | show pages marked "App owner only" |
| run the page's Python scripts read-only | create, change or delete anything; run JavaScript scripts |

Anything that is only for operating is missing on the board: buttons, input fields, forms, filters, search, scanning, CSV
export and import, page tiles and AI chat. A form on the page does not give the device access to the table behind it either.

**The performance of individual people never belongs on a board**, not even through names in a list. On the shop floor
everyone can read along, including visitors and external companies. Baukasten cannot detect this automatically: whoever
releases the page is responsible.

### Who manages what

| Task | Who |
|---|---|
| create a device | designers |
| change a device, create a code, revoke access, delete | the person who created it, and administrators |
| release a page | whoever may edit its app |
| withdraw the release | whoever manages the device or may edit the app, also for other people's devices |

Pairing and revoking are recorded in the audit log of the device, releases in that of the app.

### Switching off

- **Pause** ("Active" off): the screen shows nothing more but stays paired. When you switch it on again, it continues by
  itself within a minute.
- **Revoke access:** the screen has to be paired again. This is the right choice after loss, theft or a move.

Both take effect on the server at once. The screen usually notices within 20 seconds. If it has no network at that
moment, the last picture stays until it is connected again or switched off.

## When something is wrong

![Board without a connection: red bar above the last state](bilder/tafel-offline.png)

| What you see | Cause | What to do |
|---|---|---|
| "No connection since …" | network or server is down; below it the last state | check the network; then it continues by itself |
| browser error page after switching on | the screen started without a network; the last picture exists only while the board is running | check the network, reload the page |
| "Pair board" instead of the pages | access revoked, browser cookies deleted, or off for more than a year | create a new code and type it in |
| "Pair board" again after every restart | the browser runs in private mode or deletes cookies when it closes | start the browser with a normal, permanent profile |
| error page 403 after typing the code | Baukasten was opened with `http://` instead of `https://`; the cookies need HTTPS | open the address with `https://` |
| "The code is wrong or has expired" | mistyped, older than 15 minutes or already used | create a new code |
| "Too many wrong codes" | protection against guessing | wait for the time shown; sign-ins are not affected |
| "No page is released for this board" | nothing is ticked, or the app is not published | release pages or publish the app |
| "This board is paused" | "Active" is off | switch it on at the device |
| lists empty, key figures 0 | the line at the device is missing or spelled differently from the data | use the same spelling |
| a block is locked | the table can only be read by groups or is not shared with the app | read the note where you release the page |
| "… does not allow being shown inside other pages" | the operator of the website blocks embedding | use another address; for your own systems, allow it there |
| "… redirects to …" | target of the redirect not approved, often a sign-in | add the host to `EMBED_HOSTS`; it does not work with a sign-in |
| external website empty, without a message | Baukasten cannot reach it and does not know the reason | open the address directly on the screen; if it loads there, embedding is probably forbidden |
| small text, the page is shown in sections | too much on the page | split the page or shorten the lists |

The device list shows the status of every screen: *Connected* (reported within the last three minutes), *No connection*,
*Paused*, *Waiting for pairing* or *Not paired*.

## Checklist before first use

This has not been done on a real screen yet. Go through it once with one device before you put up more:

- [ ] The browser of the screen is up to date. If you are unsure about a smart TV, connect a small PC.
- [ ] `/tafel/` can be reached from the shop floor network over HTTPS, without a certificate warning.
- [ ] After switching off and on, the browser starts by itself with `/tafel/`, and the pairing is still there.
- [ ] Power saving and screen saver are off. The board asks the browser to stay awake, but not every browser does.
- [ ] Everything is readable from three to five metres.
- [ ] Pull the network cable: the red bar appears, and after plugging it in again the board continues.
- [ ] "Revoke access" clears the screen.
- [ ] No names and no performance of individual people on the pages.

## Technical details for developers

```mermaid
sequenceDiagram
    participant B as Screen
    participant S as Baukasten
    B->>S: POST /tafel/ with code
    S-->>B: cookie with token (only for /tafel/)
    loop every page change
        B->>S: GET /tafel/naechste/?nach=page
        S-->>B: finished HTML, duration, position
    end
    loop every 20 seconds
        B->>S: GET /tafel/puls/
        S-->>B: 204, or 401 without access
    end
```

- **Identity:** under `/tafel/`, `request.user` is a `GeraeteNutzer`, which counts as not signed in. The cookie is not
  read at any other address. Whoever is signed in with the same browser keeps their permissions, and the board gets none of them.
- **Secrets:** the database holds code and token only as a hash. A new code leaves the old screen running until the code
  is used.
- **Permissions** are defined only in `builder/kern/policy.py`. Whatever is not listed there for devices is forbidden.
- **External websites:** on the board, the iframe runs in a sandbox without forms, windows and navigation of the board. The area is
  `inert` and without pointer events; if the website grabs the focus, `tafel.js` takes it back. Whether it can be embedded is
  asked by `builder/anbindung/einbettung.py` (only hosts in `EMBED_HOSTS`, also for redirects, at most every ten minutes).
- **Network failure:** after an error at a page change the board tries again every 8 seconds. If the server does not
  answer, a request is cancelled after 20 seconds.

| Part | Location |
|---|---|
| Pairing, cookie, `GeraeteNutzer` | `builder/kern/geraete.py` |
| Permissions of devices | `builder/kern/policy.py`, section "Geräte (Tafeln)" |
| Addresses under `/tafel/` | `builder/laufzeit/tafel.py` |
| Management under `/geraete/` | `builder/entwurf/geraete.py` |
| Display in the browser | `builder/static/builder/tafel.js`, `tafel.css`; board mode: `tafel_ansicht.js` |
| Logo and footer | `builder/templates/builder/tafel.html`, `tafel_koppeln.html` |
| Models | `Device`, `DevicePage` in `builder/models.py` |
| Tests | `builder/tests/test_geraete.py` |

**A new block?** It must not rely on `request.user` having a name. If it names a table in a setting other than `entity`,
it needs an entry in `policy.TABELLEN_EINSTELLUNGEN`. If it is only there to be operated, it belongs in
`policy.NUR_BEDIENUNG`.

**Going back to an older version:** see [RELEASES.md](RELEASES.md#9-rückweg-rollback) (German).
