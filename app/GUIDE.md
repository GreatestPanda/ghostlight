# Ghostlight, the guide

One light stays on. This is what the building does, and how to set up the parts that need you.

## The first evening

1. Start Ghostlight and answer its questions.
2. Drop a few papers on the page. Scans, photos, PDFs, emails, Word files and notes all work.
3. At 8:30 PM they get filed. **File them now** in the Lobby does it at once.
4. Anything that looks like a password is held for you, unread. Move it to the vault, then clear it.

Papers can be found by any word as soon as they're filed. The cards, with a summary and links, come after that from the home AI. On a computer without a graphics card that takes minutes for each paper, so they trickle in.

## The rooms

| Room | What it is | Where it's kept, in the life folder |
| --- | --- | --- |
| Lounge | The stat page: the day's jobs, goals, dates, people | `ledger`, `cabinet/notes/jobs` |
| Lobby | The inbox, the questions, and the lift that reads each paper | `inbox` |
| Archive | Every original, read-only, by year | `cabinet/raw-archive` |
| Mirror | Your numbers over time | `ledger` |
| Library | The librarian, your people, the shelf, what's around here | `cabinet/notes`, `shelf` |
| Office | Goals, the weekly review, contracts, mad money | `cabinet/notes/goals`, `cabinet/notes/contracts` |
| Workshop | Project folders she may look in, and lines for drone clips | `allowed-folders.csv` |
| Backups | The drive at home and the drive at the far house | On the drives |
| Vault | Passwords and passkeys, in KeePassXC | `safe` |
| Private room | The check-in and the journal, with the confidante | `private-room/room.hc`, locked |
| Emergency vault | Three keys, and any two open it | `emergency-vault` |

**More room** hides the building and gives a room the whole screen.

## What happens by itself

| When | What |
| --- | --- |
| All day | The home AI works through new papers, one at a time. Questions you ask go first |
| Every half hour | Calendars, runs, bank and workout files in `feeds` are read |
| 8:30 PM | The day's papers are filed, the phone's too |
| At night | Older papers, summaries of people and projects, and the shelf |
| Midnight | The ledger is copied and saved as plain tables. The day's mad money is worked out |
| The 1st | The mirror keeps a snapshot, and every original is checked for damage |
| Sunday, 6:00 PM | The weekly review is ready in the Office |

If the computer was off, it catches up at the next start. The dog only gets up when something needs you.

## Setting up the parts with locks

Do these in any order. Everything else works without them.

### The home AI

**More setup**, 1. It needs Ollama and two models: `gemma4:26b` (about 18 GB) reads and answers, and `bge-m3` (about 1.2 GB) searches by meaning. Say yes to switching Ollama's cloud features off, and to blocking it from the internet once its models are here. To fetch another model later, **More setup**, 10 lets it online again.

### The vault

1. **More setup**, 1, KeePassXC.
2. Make a new password file. Save it in `life/safe` under a dull name.
3. Use five or six random words, and add a key file. Keep the key file on a USB stick, never beside the password file.

### The private room

1. **More setup**, 1, VeraCrypt. Then open the Private room and press **Open VeraCrypt's maker**.
2. Choose an encrypted file container, standard. Save it as `life/private-room/room.hc`. 10 GB holds years of calls.
3. Give it its own passphrase. If it's lost, the journal is lost with it.
4. Press **Unlock it**. VeraCrypt asks for the passphrase, and the room opens.
5. For spoken answers that turn into words: **More setup**, 3. Without it, typing works and the sound is still kept.

Only lines you say yes to leave the room. Ghostlight's other programs never open the lock, and nothing about a night is written anywhere else.

### Backups

1. **More setup**, 1, Kopia.
2. Plug in the drive, open Backups and press **Use this drive**. That adds one small text file to it.
3. Press **Back up now**. A window opens, and Kopia asks for a password there. Put that password in the vault and in the sealed spare sets.
4. Unplug the drive when it says done.

Each backup checks every original first, and ends by bringing a few files back and comparing them. It also leaves Ghostlight itself and the home AI's model on the drive, unlocked, since neither is personal.

The far house's drive is updated the same way. Bring it here for an evening, then take it back.

### The emergency vault

1. **More setup**, 1. Say yes to ReMemory's page.
2. Put what your people should find in `life/emergency-vault/what goes in`.
3. Open the Emergency vault and follow the five steps there. Turn the internet off first if you like. The page works without it.

### The phone

1. **More setup**, 1, WireGuard, on this computer and on the phone.
2. **More setup**, 4. It makes the keys, shows a code for the phone to scan, and says what to set on the router.
3. If your router can't send a port to this computer, this won't work, and Tailscale is the way in instead.
4. For photos and files: Syncthing, on both. On this computer, point it at `life/feeds/phone` and set that folder to receive only.

A lost phone: **More setup**, 5.

### Music

Put your own files in `life/music`. **More setup**, 1, has Navidrome. When its installer asks for the music folder, give it that one. It plays in the browser here, and in a Subsonic app on the phone, through the same tunnel.

### Starting with the computer

**More setup**, 2. Then, in the computer's own setup screen (BIOS), set After Power Failure to Power On.

### Around here, and bank balances

**More setup**, 6 opens the list of pages the outside helper reads once a day. It fetches the same ones whatever you ask.
**More setup**, 7 connects balances through SimpleFIN, which reads and can't move money. It's off until you do this. Typing balances in the Mirror works too, and so does a file from the bank in `life/feeds/numbers`.

## One line logs it

`bench 185x5`, `read 12`, `run 3 24:31`, `protein 40`, `credit 742`

Runs from OpenTracks or any watch come in as GPX files in `life/feeds/runs`. Workout apps such as Strong or Hevy export CSV files for `life/feeds/numbers`. KOReader's log goes in `life/feeds/reading`.

## When the home AI gets something wrong

Open the paper and press **Something's wrong**. The fix goes on its own list, so no AI can undo it.
**Take the card back** removes what the AI wrote. The original and its text stay.
When a better model comes along, pick it in Settings. Try it on twenty papers first, look at a few, then let it do the rest. Papers you've checked are left alone.

## When a paper shouldn't be here

Open it, then **Take it out**. Its file, text and card are deleted, and a line in `cabinet/taken out.csv` says so. Older backups still have it.

## Updating

Make a backup and stop Ghostlight. Then copy the new version over the old one: `app` and the files beside it. Your `life` folder isn't part of any version, so nothing in it changes. Start Ghostlight again, and it sets itself up from the new files if it has to.

## When something breaks

- **An original changed or went missing.** The dog says so, and backups wait. In the Archive, bring it back from a backup drive, or say it's right as it is.
- **The ledger is missing or damaged.** The newest copy takes its place at the next start, and papers filed since then go back in the inbox.
- **The computer died.** Plug a backup drive into the new one. Copy the folder `Ghostlight program` from the drive to where Ghostlight should live, and rename it Ghostlight. Install Python 3.13, open **More setup** and pick 9. The home AI's model and program are in `home AI`: `models` goes in the `.ollama` folder of your account, and `Ollama` goes in `%LOCALAPPDATA%\Programs`.

## Once a year: the plug test

A job for it shows up by itself. It proves nothing here depends on anyone else.

1. Switch off the internet, and quit Ollama.
2. File a paper, find it by a word, and open it.
3. Plug in a backup drive. Copy one original somewhere else, delete it from the archive, then bring it back.
4. Switch everything on again.

Refresh the Shamir keys around the same time. Once all three are marked as given, a job for that comes back every year too.

## If Ghostlight is gone one day

Everything opens without it.

| What | Opens with |
| --- | --- |
| `cabinet/raw-archive` | Whatever opened the file before |
| `cabinet/notes` | Any text editor, or Obsidian: open the folder as a vault |
| `cabinet/text` | Any text editor |
| `ledger/tables` | Any spreadsheet |
| `ledger/ledger.sqlite` | Any SQLite program |
| `safe` | KeePassXC, KeePassDX, KeePassium |
| `private-room/room.hc` | VeraCrypt |
| The backup drives | Kopia |

The history of every note is in the notes folder too, in Git's format.

## Moving to Linux

Copy the whole folder. Install Python 3.13, Tesseract and Ollama from the package manager, then run `app/Start Ghostlight.sh`. No path in the ledger names a drive, so nothing has to be changed.

## If something isn't right

- **The page doesn't open.** Start Ghostlight again. If it still doesn't, look at the newest file in `life/logs`.
- **Papers wait for their cards.** Settings says whether Ollama is on and which model it uses.
- **A scan reads badly.** Scan it again at 300 dpi. The new one is filed as its own paper.
- **To check that all of it works on this computer:** More setup, 8.
