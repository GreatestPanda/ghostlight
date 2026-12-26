# What’s behind each room

Every number stands for one thing. It’s used once on the building and once on the system map, and each one is a program or a set of files. The [plan](PLAN.md) says why it’s built this way, and the [guide](../app/GUIDE.md) says how to set it up.

## The building

![The home office on the cliff, cut open, with the numbers 1 to 26 each on one part](pictures/building-numbered.png)

The numbers run from left to right, one floor at a time.

## The system behind it

Find a number on the building, then find it here. The arrows show what moves between the parts.

![The system behind the building, by the same numbers. The tables below hold the same parts as text](pictures/system-map.png)

## Top floor

| No. | In the building | In the system | Where it lives |
| --- | --- | --- | --- |
| 1 | The archive boxes, personal on the left and business on the right | **Raw archive.** Every original scan and photo, never edited | Plain folders |
| 2 | The tall mirror | **Mirror.** Your running stats, with a snapshot from each month | A page of the website, reading the ledger |
| 3 | The bookcase | **Reference shelf.** Books, guides and manuals the librarian may read | Plain folders you’ve allowed |
| 4 | The notes open on the librarian’s desk. The portraits are its people pages | **Linked notes.** A card for every document, and a page for each person, place, thing and project | Text files. Obsidian or any text editor opens them |
| 5 | The librarian | **Librarian.** Finds things and answers questions | Python and Ollama, cut off from the internet |

## Ground floor

| No. | In the building | In the system | Where it lives |
| --- | --- | --- | --- |
| 6 | The front door | **Phone sync.** Brings in photos, notes and health numbers from your phone and watch | Syncthing, on the phone and the home computer |
| 7 | The dog | **Watchdog.** Gets up only when something went wrong and you have to act, or should know | Part of Ghostlight itself |
| 8 | The table with the papers | **Inbox.** Holds scans, email, voice notes and downloads until evening | One watched folder |
| 9 | The small lift in the wall | **Filing program.** Files each original, then a local AI gives it context, a summary and links | Python and Ollama, cut off from the internet |
| 10 | You | **You**, signed in to the private website, where you ask, set goals, check papers, or opt out | A website on the home computer. A WireGuard tunnel lets your phone reach it |
| 11 | The lamp | **Stat page.** Shows where your next thing is, what’s due and your uptime | The first page of the website, reading the ledger |
| 12 | The piano | **Music.** Files you own | A folder, streamed by Navidrome |
| 13 | The mentor, with your main goal in the frame behind him | **Mentor.** Weekly review, goals and the Ulysses contracts | Ollama |
| 14 | The open book on the mentor’s desk | **Ledger.** Tracking, dates, costs, and who lends what | One SQLite file |
| 15 | The dots on the wall, one for each day | **Live feeds.** Bring in what keeps changing: food, runs, balances and the calendar | Files from OpenTracks, a bank or a workout app, your calendar, or one typed line. Each adds rows to the ledger |

## In the rock

Everything cut into the rock is locked. The librarian, the mentor and the AI in the lift have no key to any of it.

| No. | In the building | In the system | Where it lives |
| --- | --- | --- | --- |
| 16 | The case | **Home backup.** A locked copy of your files, notes, ledger and safe, unplugged between updates | A drive at home, written by Kopia |
| 17 | The vault | **Safe.** Passwords, passkeys and recovery codes | One locked KeePassXC file that only you can open |
| 18 | The slot in the wooden door | **Handoff slot.** Passes a line to the librarian only after you say yes | Part of the private room. The confidante picks the lines your list allows |
| 19 | The two chairs | **Daily check-in.** 15 minutes by voice | A program of its own. Whisper turns speech into words |
| 20 | The journals on the shelf | **Locked journal.** Recordings and words from every check-in | A VeraCrypt volume, shut between calls |
| 21 | The confidante | **Confidante.** Asks, listens and writes the next questions | Ollama, with its cloud features off |
| 22 | The double doors | **Emergency vault.** Only what your outer circle would need | ReMemory. A locked copy sits with each key |
| 23 | The three keyholes | **Shamir keys.** Three pieces of one key. Any two open the vault, and one alone opens nothing | Files on three USB sticks, held by three people you trust |

## By the water

| No. | In the building | In the system | Where it lives |
| --- | --- | --- | --- |
| 24 | The far house | **Far backup.** The same locked copy, kept somewhere else | A drive at a friend’s house, written by Kopia |
| 25 | The boxes in the workshop | **Project folders.** Work in progress with nothing personal in it | Where they already are on your computer. The librarian can look, but not change anything |
| 26 | The drone | **Drone footage.** The clips worth keeping | One line in the ledger for each clip. The files stay where you keep them |

## What the small lift does with every document

The local AI in the lift (9) works in the background, one document at a time. Accuracy comes before speed, so getting through years of old ones can take weeks.

1. **Files it.** The original goes into the archive boxes (1) and is never changed.
2. **Reads all of it.** The AI reads the whole document, start to finish.
3. **Gives it context.** Who and what it’s about, when, where, which project, and whether it’s business or personal.
4. **Sums it up.** A few plain sentences go on a card in the linked notes (4).
5. **Links it in.** The card is tied to the pages for those people, places, things and projects. Dates and amounts go in the ledger (14).
6. **Checks itself.** Every name, date and amount on the card has to be found in the document. Anything that isn’t goes on your questions list.

If the AI is ever off, documents still get filed and can be searched. They wait in line for the rest.

## Only there for looks

The drawers, the sofa, the round mirror in the lobby, the plants, the still water, the stones, the terrace, the moon and the mountain outside don’t stand for anything. The glass lift only moves you between floors.
