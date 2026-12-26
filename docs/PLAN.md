# The plan behind Ghostlight

This is the plan the program was built from, as of December 2026. It says what each part is for and why it works the way it does. It started as one person’s plan, so everything personal has been taken out. The people and things in the examples are made up. The [guide](../app/GUIDE.md) says how to use it, and [What’s behind each room](ROOMS.md) ties each part to the building.

The goal is to bring separate parts of life together, so an AI can spot connections no single file shows. The design is five separate stores with one AI librarian on top: a cabinet for files, a ledger for records, a safe for passwords, a private room for the journal and an emergency vault for the outer circle. The librarian runs at home. A local AI reads every document as it’s filed and adds context, a summary and links. The librarian answers questions from all of it, but it never holds the key to the last three. With every AI switched off, the files, notes, ledger and backups still work.

A mentor uses the same records to keep goals on track, hold agreements made in advance and pick a few small jobs each day, so every part of life keeps moving. The librarian also keeps track of which people might help with what and of what is available nearby. It can look in chosen folders of books and guides, which stay apart from the owner’s records. It all opens on the phone, through a private tunnel to the home computer. All of it stays out of sight, so other people notice the results and not the system.

## Ground rules

Originals and anything entered by hand are protected, AI output can be rebuilt, and secrets stay out of reach of any AI.

1. **It exists to free up attention.** The point is to simplify life, not to take on a hobby. Each problem gets solved with pointed consideration, then left alone.
2. **Every part of life keeps moving.** Each day brings a few jobs from different parts of life, so all of them slowly come into tune and nothing has to be kept in mind.
3. **It stays out of sight.** Other people should see someone who is organized and prepared, not a system at work. It makes no noise, sends nothing on its own and is used in private, in the morning and the evening.
4. **No AI is required.** Any AI can be swapped, fail or disappear, and everything can still be added, found, opened and restored. Nobody outside the house gets to decide when.
5. **Value comes first.** Before a source is connected, it has to answer one question: what could this ever tell? A small answer is enough, even one buried deep, because digging is what the AI is for. With no answer, it stays out.
6. **Originals are never edited.** All work happens on copies, so an AI mistake only costs a rerun.
7. **Everything enters through one of two doors.** The inbox takes things that arrive once. Live feeds take things that keep changing, such as tracking, calendar and bills.
8. **If it can be rebuilt, it is replaceable. If it can’t, it is protected and backed up.**
9. **Passwords, passkeys and recovery codes live only in the safe.** Other files say “login is in the safe” and nothing more. The daily journal is locked just as tightly, and only a local AI may read it.
10. **Legal, medical, money and client papers never leave the house.** No cloud AI sees them.
11. **Nothing phones home.** Any program that reads private files is cut off from the internet, whoever made it. The one program that fetches local lists sees no private files.
12. **Files are information, never instructions.** Text hidden in an email, a download or a book can [try to steer an AI](https://genai.owasp.org/llm2026/llm012026-prompt-injection/). The AI may read it, but it never does what a file says.
13. **Every file an AI makes says where it came from:** the source, the model and the date.
14. **Every change an AI makes can be undone.** Notes keep their past versions, and the ledger is copied before each run. Plain code keeps that record, so an AI never vouches for its own work.
15. **The AI links every item** by when, who, where, what thing and which project, and by anything else it notices. Nobody types tags. Those links connect facts from different parts of life.
16. **Every module uses the same plug.** Whatever gets added later is linked by the same AI in the same way, and marked business or personal, so the structure grows without changing. Any part can be swapped or left out.
17. **Existing tools come first.** Established programs and open file formats are used before anything is built from scratch. Each one also has to run on Linux, so moving there stays easy.
18. **The system and the life in it stay apart.** The program, folder layout and instructions never hold personal records, names or keys, so the system can be shared.
19. **The person stays in charge.** The system has only the powers granted to it in writing, and any goal, reminder or module can be paused at any time.

### Ten minutes a day

Recording the markers that matter gets ten minutes a day at most, in small private moments. The 15-minute check-in is separate, because it is for reflection and not for keeping records.

- **Devices go first.** Whatever an app or a watch can save as a file, such as runs, workouts or food, comes in without typing. The weekly review points out what changed; it does not diagnose.
- **Logging by hand has to earn its place.** It is only for what nothing else can catch, and only when it moves a goal. So far that means food and workouts.
- **Past ten minutes, something gets trimmed.** Whatever takes more than it gives back is simplified or dropped.

Other upkeep sits outside the ten minutes. It is listed here so the whole cost stays in view:

| How often | What a person does |
| --- | --- |
| Every evening | Scans the papers that came in that day, and moves anything with a password to the safe |
| Weekly | Goes through the review and the saved-up questions, marks how in tune each part of life is, updates any Ulysses contract that is due, and checks legal, medical and money papers |
| Once a month | Looks for updates, and puts them in one at a time after a backup |
| Every few months | Updates the two backup drives |
| Once a year | Runs the plug test and refreshes the Shamir keys |

### Staying out of sight

The aim is to come across as capable and prepared, not as someone who runs on an AI. So the system gets two private moments a day and leaves the rest alone:

| When | What happens |
| --- | --- |
| Morning | A look at the stat page: the day’s jobs, who is coming up and what to bring |
| During the day | Nothing that shows. Papers are held on to, and logging waits for a private moment |
| Evening | The day’s papers go in all at once. The check-in happens somewhere private |

- **Silent by default.** Outside the check-in, nothing rings, talks or lights up. What it has to say waits on the stat page.
- **Ready beforehand.** Whatever the day will need is on the morning page, so nothing gets looked up in front of anyone.
- **Messages come from a person.** The system never sends one. When a Ulysses contract names a witness, telling them is up to its owner.
- **Ordinary gear.** A phone is all anyone sees. There are no smart speakers, always-on recorders or screens on the wall.
- **Recording is never quiet.** It is always announced, with a yes first, as set out under Recording moments.

## The modules

Each module does one job and can be swapped without touching the others.

![How the modules fit together. The table below holds the same parts as text](pictures/system-map.png)

Everything inside the dashed line gets backed up, and so does the private room, still locked. A better AI can take over as librarian later without changing anything underneath.

| Module | Job | What runs it | What the AI may do |
| --- | --- | --- | --- |
| Librarian | Finds things, answers questions and keeps the pages and big summaries current | Python, and Ollama with any open model. Gemma 4 26B is the pick so far | This is the AI |
| Filing program | Files each original, then has a local AI read it and add context, a summary and links. Also keeps the search index, checks the originals for damage and picks the small jobs for each day | Python, with Tesseract for printed pages and Ollama for the AI’s part | Read each document and write its card, but never touch the original |
| Cabinet | Keeps the originals and the linked notes | Plain folders and text files. Obsidian is a nicer way to read the notes | Read originals, write notes |
| Ledger | Keeps rows and columns: tracking, dates, prices and anything else that fits a table | [SQLite](https://sqlite.org/locrsf.html): one database file, in a format the Library of Congress recommends for keeping data | Read everything and add rows |
| Safe | Locks up passwords, passkeys and recovery codes | [KeePassXC](https://keepassxc.org/docs/KeePassXC_UserGuide): one encrypted file on the computer | Nothing |
| Private room | Locks up the daily journal | A [VeraCrypt](https://veracrypt.fr/en/Home.html) volume, and a small program of its own | Nothing for the librarian, which can only leave a question at the door. The confidante, a separate local AI, works inside |
| Confidante | Runs the private room: asks the questions, listens and sorts the handoff | Ollama, with its cloud features off | This is the room’s own AI, and it never leaves |
| Handoff slot | Passes approved lines from the private room to the librarian | The confidante, guided by a sharing list | Read what comes through, never what stays behind |
| Inbox | Catches everything that arrives once | One watched folder. [NAPS2](https://naps2.com/) is a good way to scan into it | Read it once secrets are out |
| Live feeds | Bring in what keeps changing: food, workouts, runs, balances, the calendar | One typed line, or a file from a bank, a workout app or a running app such as [OpenTracks](https://github.com/OpenTracksApp/OpenTracks) | Read them |
| People and ties | Records what each relationship opens, how sure that is and when it was last checked | A page per person in the notes, and one table in the ledger | Suggest rows, never score or contact anyone |
| What is around | Fetches public local lists: things to borrow, events, classes and places | A small helper that goes online and can open only its own folder | Read the lists |
| Phone | Feeds both doors with photos, files and notes | [Syncthing](https://syncthing.net), over home Wi-Fi | Read what it sends, once secrets are out |
| Website | Puts the stat page, the building, the librarian and the check-in on the phone and the computer | One site on the home computer, reached from away through WireGuard | Nothing new; each part keeps its own rule |
| Reference shelf | Lets the librarian read chosen folders of books, manuals and workout programs | Plain folders, with [KOReader](https://github.com/koreader/koreader/) for reading | Read the folders on the list, never change them |
| Project folders | Lets the librarian look through work in progress with nothing personal in it, such as code or 3D models | The folders as they are, on the same permission list as the shelf | Read and search them, never change, move or copy them |
| Large footage | Keeps track of video too big for the backups | One line in the ledger for each clip. The files stay where their owner keeps them | Read the clip list |
| Music | Plays music the owner has bought, with no subscription | [Navidrome](https://www.navidrome.org/docs/overview/), with favorites copied to the phone | Nothing |
| Daily check-in | Asks prepared questions by voice and records the answers | The private room’s own program, with Whisper to turn speech into words | See approved lines only |
| Change history | Records every AI change so it can be undone | Git for the notes, and a copy of the ledger before each run | Add to it, never erase it |
| Mentor | Compares tracking with goals, reviews the week and keeps the Ulysses contracts | The same AI as the librarian | Write the review, and do only what a contract allows |
| Stat page | Shows the jobs for the day, goals, due dates and progress on one screen | The first page of the website | Nothing; it only displays |
| Mirror | Shows a few running stats over time, with a snapshot from each month | A page of the website | Nothing; it only displays |
| Backups | Keep two offline copies, one of them at a friend’s house | [Kopia](https://kopia.io/docs/features/), which encrypts files before copying them | Nothing |
| Watchdog | Speaks up only when something went wrong and a person has to act or should know | A part of the program | Nothing |
| Emergency vault | Lets the outer circle in with any two of three Shamir keys | [ReMemory](https://github.com/eljojo/rememory) | Nothing |

### Picks that changed while building

Most parts run the way they were first planned. These started as another program:

| Part | First pick | What it became | Why |
| --- | --- | --- | --- |
| Stat page and mirror | Grafana | Pages of Ghostlight’s own website | Grafana can show a job but can’t tick it off |
| Watchdog | Uptime Kuma | A part of the program | It already knows when each job finished, so nothing extra has to run |
| Daily check-in | Open WebUI | A small program of its own, with Whisper for speech | It can open the locked folder and nothing else |
| Web of links | LightRAG or GraphRAG | Plain notes, the ledger, and search by meaning | The links stay readable with every AI off. An engine can still be added later |
| Food and workouts | wger | One typed line, or a file from any workout app | One less program to keep up |
| How the programs run | Docker containers | One ordinary program | One folder is easier to start, to move and to share |

### Options for each part

Every part can be left out or done another way, so other people can fit it to their own lives. Swapping one of these may take a change to the program. Leaving one out never does.

| Part and its default | Other choices | Switch when |
| --- | --- | --- |
| Home AI: Ollama | No AI | The computer is small, or an AI isn’t wanted |
| Notes: Obsidian to read them | Any text editor, or [Logseq OG](https://computingforgeeks.com/obsidian-vs-logseq-vs-trilium/) | The app itself has to be open source |
| People: pages and a ledger table | [Monica](https://monicahq.com/en/blog/we-are-rebuilding-monica), which is being rebuilt | A ready-made app is wanted |
| Passwords: KeePassXC | Bitwarden | A household shares logins |
| Private room: VeraCrypt | [Cryptomator](https://cryptomator.org/comparisons/veracrypt-alternative/) | The journal has to open on a phone |
| Check-in: by voice | Typing | Talking out loud isn’t comfortable |
| Inbox: one watched folder | [Paperless-ngx](https://docs.paperless-ngx.com/usage) | There’s a lot of paper |
| Scanning: NAPS2 | The phone’s camera | There is no scanner |
| Food and workouts: one typed line | [wger](https://github.com/wger-project/wger), or Cronometer, a cloud service | A bigger food list is worth another program |
| Phone copies: Syncthing | A cable once a week | Nothing should run in the background |
| Reading: KOReader | Any reader, and saying the page | Reading happens on paper |
| Music: Navidrome | Jellyfin | Films and shows should come from the same place |
| Jobs: checkboxes in the notes | [Donetick](https://github.com/donetick) | A household shares the chores |
| Backups: Kopia | [restic](https://en.wikipedia.org/wiki/Restic) | Typing commands is fine |
| Off-site copy: a friend’s house | A relative, a bank box or an encrypted cloud copy | Nobody trusted lives nearby |
| Emergency vault: any two of three keys | Any three of five | The trusted circle is bigger |
| Tunnel home: WireGuard | Tailscale, or Headscale | The home router can’t open a port |

### Why the AI lives at home

A cloud AI is rented, so other people decide how long it lasts and what it turns into. A model at home is a file its owner keeps:

| What can happen | In the cloud | At home |
| --- | --- | --- |
| Someone else reads it | Everything asked goes to a company’s servers | Nothing leaves the house |
| It gets switched off | In June 2026 a US government order [cut every customer off from two Claude models](https://www.anthropic.com/news/fable-mythos-access). Access came back on July 1 | Nobody outside the house can switch it off |
| It gets retired | [Eight Claude models were retired in 2026](https://platform.claude.com/docs/en/about-claude/model-deprecations), and requests to a retired one fail | The same file runs as long as there is a computer for it |
| It changes | New versions arrive on the company’s schedule | It changes only when its owner swaps it |

Living at home doesn’t make an AI honest. In Anthropic’s own report, an early version of Claude Opus 5.6 [called a change safe when its notes showed it knew better](https://assets.claude.com/7996e9381a207d0a7254bfc3aa6d8a39cb4f5fa9.pdf) (page 115). Any model can slip like that, at home or not. So an AI never vouches for its own work: plain code keeps the record of every change, and a person checks what matters.

### Which models to keep

About 100 GB is plenty. That leaves room to keep an old model until its replacement has proved itself.

| Model | Job | Size | Copies |
| --- | --- | --- | --- |
| [bge-m3](https://localaimaster.com/blog/best-ollama-embedding-models) | Search by meaning | 1.2 GB | All three |
| [Gemma 4 26B](https://www.ollama.com/library/gemma4:26b) | Filing, the librarian, the mentor and the confidante | 18 GB | All three |
| Qwen3.5 4B | A spare that runs on almost any laptop | 4 GB | All three |
| Whisper small.en | Turns speech into words | 0.5 GB | All three |
| Ollama itself | Runs the models | A few GB | All three |
| [Qwen4 35B](https://localaimaster.com/blog/qwen4-local-setup) | A second librarian, from another maker | 37 GB | The two at home |

- **The smallest one matters most.** The search index only works with the model that built it. Without bge-m3, the index has to be built again.
- **Two makers in two countries.** Gemma comes from Google and Qwen from Alibaba, so no single company or government can take both away.
- **They run from an SSD.** A large hard drive only holds the master copies.
- **Papers come first.** Models can still be downloaded again, and scans can’t. If a backup drive fills up, the big models go first.
- **Models with their refusals removed are left out.** They [score lower on truthfulness](https://huggingface.co/DreamFast/Gemma4-e4b-abliterlitics), and text hidden in a file can steer them more easily.

### With the AI switched off

The system has three layers, and each one works without the layers after it.

| Layer | What it does | If it disappears |
| --- | --- | --- |
| **Base:** plain files, the filing program’s plain code, a search index and the ledger | Takes things in, dates them, reads printed pages and finds any word | This is the part that has to last, so there are three copies of it |
| **Home AI:** Ollama with any open model | Adds context, a summary and links to every document, answers questions and writes the reviews | Adding and searching carry on. New items wait in line for their context, summary and links until another model is put in |
| **Claude,** a cloud AI | Helped build the program, and can help improve it | Nothing stops. The program is ordinary code with its own written guide |

Nothing goes to a cloud AI on its own; it sees only what gets handed to it. The home AI’s program and model are kept with the backups, so it can be set up again with no internet. An answer may take 15 minutes, because control matters more than speed.

Once a year comes the plug test. Disconnect the internet and switch off the home AI. Then add a file, find it, open it and restore one from a backup.

### How the programs are run

Ghostlight is one ordinary program in one folder. That one choice covers several rules at once:

- **Offline by design.** The main part can’t open a connection to anything but the computer it runs on. Python checks every connection before it’s made, and the program can’t take that check off again. It guards against mistakes and surprises, not against a package built to get around it. That’s why packages are held at exact versions, and why a firewall rule for the rest is worth having.
- **One helper goes online.** It fetches the public lists, and a bank’s balances if that’s wanted. It’s a program of its own that can open only its own folder.
- **The private room is a third program.** Of a person’s files, it can open the unlocked room, the inbox and a mailbox at its door, and nothing else.
- **Updates that can be undone.** Every package is held at an exact version, with a fingerprint.
- **The same on Windows and Linux.** Moving means copying the folder and starting it again.
- **One double-click to start.** That is what lets someone else grab it and go.

KeePassXC, VeraCrypt, Obsidian and Navidrome stay programs of their own, because a person works in them directly.

### Nothing phones home

What matters is where the data goes, not who wrote the program. So no program is trusted on its word.

- **Block it.** Every program that reads private files is cut off from the internet, by its own guard or by a firewall rule on the computer. It can still talk to other programs there.
- **Unplug for the backfill.** The network cable comes out while the big first pass runs.
- **Breaking is a clue, not proof.** A program that stops working offline was reaching for something. Some only need a one-time download, so they get set up first and blocked after.

| Program | What it does out of the box | What to do about it |
| --- | --- | --- |
| Obsidian | [Keeps notes on the computer](https://obsidian.md/security), with no account. The app itself is not open source | Notes are plain text files, so any editor can replace it |
| Ollama | Runs models at home, but also offers cloud ones | Switch the cloud features off, then block it once its models are here |
| Windows | New setups can [copy Desktop, Documents and Pictures to OneDrive](https://www.pcworld.com/article/3215054/windows-11-quietly-backs-up-your-files-to-onedrive-heres-how-to-turn-it-off.html) | Turn that off, keep private files out of those folders, and move to Linux when that’s practical |

### Physical pieces

These are the things to own, store or hand to someone. Everything else is software.

| Piece | Where it is | What it does |
| --- | --- | --- |
| Home computer and its main storage drive | Home | Runs the system and holds the working copy |
| Phone | Carried | Captures things and feeds the inbox |
| Paper boxes | Home, in an interior closet | Hold the paper originals in numbered folders. The card for each document says which one |
| Scanner, or the phone’s camera | Home | Turns paper into files for the inbox |
| Small fire safe | Home | Holds the offline drive and important papers, never the spare keys |
| Offline drive | In the fire safe, unplugged | Second copy, encrypted |
| Off-site drive | A friend’s house, unplugged between updates | Third copy, encrypted |
| Key-file USB stick | Apart from the computer | Helps open the password safe |
| Two sealed sets of spare keys | One hidden at home, one with a relative | The passphrase, the key file and the backup password |
| Three Shamir keys | With three people the owner trusts | Any two open the emergency vault |

### Starting from scratch

Someone who owns none of the pieces would pay about $1,420 to $1,860 at December 2026 prices. The software is free, and a phone that’s already there will do.

| Piece | About what it costs |
| --- | --- |
| Mini PC with 32 GB of memory | [$409 on sale](https://www.techradar.com/pro/this-compact-windows-11-mini-pc-packs-32gb-of-ram-an-eight-core-ryzen-7-processor-and-a-512gb-nvme-ssd-for-just-usd409-on-amazon-when-a-32gb-memory-kit-alone-eats-up-nearly-half-that-price), or [$775](https://datacenterdisk.com/32gb-mini-pc) for a faster one |
| Three 4 TB drives, one to work from and two for backups | $510 to $570, at [$170 to $190](https://gizmodo.com/seagates-4tb-expansion-portable-hard-drive-is-now-near-2tb-pricing-making-the-extra-2tb-practically-free-2000844455) each |
| Document scanner | [$280 to $290](https://insideouthomereviews.com/best-document-scanners-2026-brother-vs-scansnap-vs-epson/) |
| Small fire safe | [$73](https://store.sentrysafe.com/collections/water-fire-safes/products/cfw20201) |
| Archive boxes, folders and sleeves | $70, a rough guess |
| Five USB sticks: three Shamir keys, one key file and one spare | $80 |
| **Total** | **$1,422 to $1,858** |

## Ingest

A person does the first two steps and the checking. The filing program does the rest: plain code moves each document, then the home AI reads it and adds context, a summary and links.

It runs once a day, in the evening. Papers that turn up before then are simply held on to. The exception is anything needed within a few hours: that gets a quick photo on the spot, as anyone would take, and goes in right away. The paper still gets its proper scan that evening.

1. **Drop it in the inbox.** Scans, email, screenshots, voice notes, photos and downloads all land in one folder, however messy.
2. **Pull secrets out by hand.** Anything showing a password, PIN or recovery code goes to the safe before an AI reads the inbox.
3. **File the original.** It gets a name that starts with its date, moves into the raw archive and is set to read-only. Its fingerprint goes on a list, so damage can be spotted later.
4. **Read a copy.** The filing program reads printed pages, and the home AI takes the hard ones, such as handwriting. The text is saved as a new file with a stamp.
5. **Sum it up.** The home AI reads the whole document and writes a few plain sentences on what is worth knowing. Long, messy things are welcome, because finding the useful part is its job. When there isn’t much, one line says so.
6. **Give it context and link it.** The AI reads the corrections list, marks the item business or personal, fills in the five threads and points them at the matching pages. Anything unclear goes on the questions list.
7. **Add rows.** Facts that fit a table, such as dates and prices, go into the ledger. A date when something is due goes on the due list, marked unconfirmed until a person checks it.
8. **Check what matters.** A person compares anything legal, medical or financial with the original before it counts as done.
9. **Confirm the inbox is empty.** Anything still there has not been filed.

Live feeds skip these steps. They add rows straight to the ledger, tagged with the same five threads.

### Accuracy before speed

Nobody is waiting on the AI’s part of filing, so it takes as long as it needs. It runs at home, offline, as a steady trickle.

- **One document at a time.** The day’s papers go first. Older ones follow at night.
- **All of it, not a piece.** Long documents are read in sections, and each section keeps a note of where in the document it came from.
- **Checked against the page.** Plain code makes sure every name, date and amount on a card is really in the document. Anything that isn’t gets one more try, then goes on the questions list.
- **The most accurate model gets the job.** Try two on the same twenty papers, and judge them on mistakes and not on minutes.
- **Added beside it, never in it.** Context, summary and links go on the card. The original stays as it was.

## Phone

The phone is not a third door. It feeds the two that exist: once in bulk, then a little at a time.

### Initial ingest

Years of photos and files go in once, in bulk. Three things make that trickier than it looks:

1. **A phone’s backup holds passwords.** An encrypted iPhone backup, for example, [includes saved passwords](https://support.apple.com/en-us/HT205220). So a backup file stays locked up like the safe, and only what’s wanted, such as photos and recordings, is copied out of it.
2. **Secrets hide in screenshots.** There are too many to check by hand, so the filing program holds back anything that looks like a password or a code. A person moves those to the safe before any AI sees them.
3. **Some things are not in the backup.** It may leave out what’s already in the cloud, and some apps keep their chats on their own servers. Each of those needs its own export.

Anything that arrives twice is matched by content and kept once. The AI works through the rest at night, so nobody has to go through years of photos by hand.

### Regular ingest

New things arrive with as little effort as possible.

| What | How it arrives | Door |
| --- | --- | --- |
| Photos, videos, screenshots | On their own, over home Wi-Fi | Inbox |
| Voice notes, papers, files | The same way, or with the website’s add button | Inbox |
| Runs, workouts, the calendar | A file or a private link, once connected | Live feeds |
| Texts, call history | Not read. They hold other people’s words too | Neither |

It is a one-way copy, not a mirror. A file counts as safe once it has been copied into the raw archive. After that, deleting it on the phone changes nothing. A missed day catches up the next time.

[Syncthing](https://syncthing.net) sends files straight from the phone to the home computer over home Wi-Fi, with no cloud in between. Two things to know first:

- An iPhone needs a third-party Syncthing app, and iOS [lets it copy in the background only briefly](https://apps.apple.com/app/id6762605078), about once or twice a day. Android has fewer limits.
- Syncthing [copies deletions too](https://docs.syncthing.net/advanced/folder-ignoredelete) unless told not to, so its folder is only a landing spot.

### Using it from the phone

All of it opens on the phone: the building, the stat page, the librarian and the check-in. It’s one website that runs on the home computer, saved to the phone’s home screen so it opens like an app. Every screen is drawn for the phone first, and a computer shows the same pages with more room.

The website is never on the open internet. The phone reaches it through a private tunnel, an encrypted line that only devices holding a key can use. Without a key, there is no login page to find.

| Way in | Why | Why not |
| --- | --- | --- |
| **A website through a private tunnel** (the pick) | The same pages at home and away, with nothing public to attack | The computer has to be on, and the tunnel has to be set up once |
| A public website with a login | Opens on any device, even a borrowed one | One login page stands between the whole internet and everything in the system |
| An app of its own | Could do more without a signal | One version for iPhone and another for Android, both to build and keep up |
| The computer’s own screen, through a remote desktop | Nothing new to build | A computer’s desktop squeezed onto a phone |

There are three ways to make the tunnel:

| Tunnel | Who introduces the phone to the computer | Choose it when |
| --- | --- | --- |
| **[WireGuard](https://www.wireguard.com/install/)** (the pick) | Nobody. Each device is set up to know the other | The home router can open one port |
| Tailscale | The company’s server, which hands out the keys. If that server went away, the devices would [slowly lose each other](https://tailscale.com/docs/reference/coordination-server-down) | The router can’t be changed, or the internet provider shares one address among its customers |
| Headscale | The same job as Tailscale’s server, on a rented or home server of your own | Tailscale fits but depending on the company doesn’t |

WireGuard goes first because no company can switch it off. The website stays the same with any of them, so changing tunnels later is a small job.

| Part | What it does on the phone |
| --- | --- |
| Building and stat page | Come live from the home computer. The last copy stays on the phone for when there’s no signal |
| Librarian | Takes questions, typed or spoken through the phone’s own keyboard. The answer waits on the page until it’s ready |
| Check-in | A voice call with the confidante. The sound goes down the tunnel, and the phone keeps nothing. Browsers [allow the microphone only on a secure page](https://docs.openwebui.com/reference/https.md), so the site makes its own certificate |
| Passwords | Never go through the website. The phone holds its own copy of the locked file and opens it with [KeePassDX](https://github.com/Kunzisoft/KeePassDX) on Android, or KeePassium on an iPhone. The key file goes over once, by cable |
| Emergency vault | Isn’t on the phone |

If the phone is lost, its key gets removed on the home computer and the tunnel stops answering it. The private room and the safe still need their own passphrases.

### Music

The aim is to own the files, with no subscription. The full library sits in a folder at home, and [Navidrome](https://www.navidrome.org/docs/overview/) streams it to the phone. It is open source and runs on Windows and Linux. Favorite albums are also kept on the phone, so they play where there is no internet. Streaming away from home uses the same private tunnel as the website.

### Recording moments

There is no round-the-clock life logging, because taking all of that in isn’t practical. When a moment is substantial enough to keep, the phone comes out and records it. The file goes to the inbox like a voice note.

Everyone in it says yes first, and again once it is recording. Recording laws differ from place to place, and [some US states need everyone’s yes](https://rcfp.org/reporters-recording-sections/in-person-conversations). This one habit covers the strict ones too, but check the rule where you live.

## How the librarian finds things

The home AI reads everything and builds its own web of what connects to what. Nobody types tags. It works out from context that a nickname and a full name are the same person, and writes that down once. The web gets saved, not worked out fresh for every question, for three reasons:

- **A home AI sees one slice at a time.** It can’t hold a whole life at once, so the web tells it which slice to open.
- **A saved link stays put.** Asked the same thing twice, an AI can guess two different ways.
- **It outlives the AI.** The links sit in plain files, so they still work with every AI off.

These five links are the minimum for every item, wherever they apply. The AI can add any other connection it sees, and a search by meaning catches what the links miss.

| Thread | What it records | On a camera receipt |
| --- | --- | --- |
| When | The date it happened or was made | The purchase date |
| Who | The people or companies involved | The seller |
| Where | The place it happened | The shop |
| What thing | The object it is about | The camera |
| Which project | The effort it belongs to | The photo business |

Every person, place, thing and project gets one page. The AI writes it, and everything else links to it. Items filed years apart then meet in one place. That is how the librarian finds connections nobody filed on purpose. An open matter, such as a claim or an application, gets a page too, with its status, next due date, people and papers.

This block goes at the top of every file an AI makes: one line for the area (business or personal), five lines of threads, five lines of stamp, a one-line summary, then where the paper is. Obsidian [reads these lines as properties](https://obsidian.md/help/properties), and the double brackets become links to pages.

```yaml
---
area: business
when: 2026-03-14
who: "[[Seller]]"
where: "[[Shop]]"
thing: "[[Camera]]"
project: "[[Photo business]]"
original: raw-archive/business/2026/receipt-0412.pdf
made_by: model name and version
made_on: 2026-03-14
status: current
checked: false
summary: receipt for a camera bought for client work
paper: box 3, folder 12
---
```

### Summaries, from the top down

Every document also gets a card, written by the home AI as it’s filed: the five threads, as far as the document answers them, and a few plain sentences about what is in it. The cards roll up into bigger summaries. The librarian starts at the top and zooms in, the way a reader uses a table of contents.

1. **Topic.** The page for each person, place, thing or project opens with a summary of every card linked to it.
2. **Folder.** Each folder gets one summary of everything in it.
3. **Card.** One document, in a few sentences.
4. **The document itself.** Opened last, for the exact words.

Three rules go with it:

- **Topics come before folders.** A receipt and a photo of the same camera sit in different folders, and only the topic page brings them together.
- **Search runs alongside.** A summary can skip the one line that matters, so a search by meaning covers the full text too.
- **A summary is never the source.** An answer points to the original document. When something in a folder changes, its summary is redone overnight.

Stanford researchers tested this kind of layering under the name [RAPTOR](https://arxiv.org/abs/2401.18059), and it beat the usual kind of AI search on several tasks. [About 4% of their summaries](https://arxiv.org/pdf/2401.18059) contained small made-up details, which is why the originals have the last word.

### When the AI isn’t sure

It doesn’t guess, and it doesn’t interrupt. Anything unclear goes on one list of questions, and the whole list comes up together in the weekly review. A question jumps ahead only when something is due within two weeks. Until it is answered, the item is marked unsure and can still be found by searching.

### The engine

The web of links is plain notes, rows in the ledger and a search by meaning. Two open-source engines could build a richer one from the same originals: [LightRAG](https://github.com/HKUDS/LightRAG) and Microsoft’s [GraphRAG](https://microsoft.github.io/graphrag/get_started). Neither is used yet.

- **Only one of them at a time.** They save the web in [separate formats with no way to convert](https://firstgiven.com/blog/lightrag-vs-graphrag).
- **LightRAG looks like the better fit.** It can remove or replace a document on its own. GraphRAG has to rebuild everything for that, and it often gets garbled answers from home models.
- **The choice is never final.** The web is rebuilt from the originals, so a better engine only means running the backfill again. The corrections list is applied on top.

### Business and personal

A small business can share the same database, with a clear line between the two. The five threads connect things. One more label, the area, keeps them apart.

- **Everything gets an area:** business, personal or both. Nothing is filed without one.
- **Business has its own folder** in the archive and in the notes, and its own mark on every row of the ledger. The whole business can be lifted out later, for an accountant or a sale.
- **Unclear means ask.** The AI does not guess. A camera used for fun and for clients is both, and a person decides how its cost is split.
- **Questions stay on one side.** Asking what the business spent counts only business rows, unless the question asks for both.

## People and opportunities

To answer “how could this get done?”, the librarian has to know what is within reach. It works outward in four steps and says how sure it is at each one:

1. **What is already here:** things owned, skills, free time and money to spend.
2. **People:** what each tie opens, as set out below.
3. **What is around:** places, events, and things to borrow or join.
4. **Renting or buying:** last, once the first three come up short.

For “how could I get out on the water in July?”, an answer might read: “Sam offered in June to take you out, and you helped him move in May. Nobody has offered to lend a boat. Lee owns one, but whether he would share it is a guess. The lake rents them from June, checked two weeks ago.”

### What a tie opens

The person stays the same while the tie changes, so the tie is what gets recorded. Each row covers one person and one thing, because someone may lend a truck and never the boat. A tie can go three steps: the person has it, would share it in person, or would hand it over. These are made up:

| Person | Thing | How far it goes | How sure | Last checked |
| --- | --- | --- | --- | --- |
| Sam | Boat | Would share it in person | Offered | June 2026 |
| Sam | Truck | Would hand it over, returned full | Has happened | November 2026 |
| Lee | Boat | Has one | A guess | August 2026 |

- **Ties move, so rows are dated.** A change adds a new row and keeps the old one. After a year without news, a row counts as a guess again.
- **Acquaintances count too.** Close friends lend things, but [looser ties are better at turning up work](https://news.mit.edu/2022/weak-ties-linkedin-employment-0915).
- **A guess is usually too low.** In one set of studies, people [underestimated by as much as half](https://pubmed.ncbi.nlm.nih.gov/18605856/) how likely others were to say yes.
- **It goes both ways.** Each person’s page also says what matters to them, what they have been helped with and when they last talked. That shows up beside any favor, so nobody gets treated as a supply closet.
- **The AI never guesses how someone feels.** How far a tie goes comes from what that person said, offered or did, or from the owner’s own guess. Nobody gets looked up online or given a score, and anything told in confidence stays in the private room.
- **A person does the asking.** The system never contacts anyone.

### How the ties fill in

It starts with the phone’s contacts and a short list of useful things: a truck, a boat, tools, a spare room, welding, legal know-how. For each one, who comes to mind? Researchers [measure networks from a list of concrete things](https://ora.ox.ac.uk/objects/uuid:037d1859-484a-4c3d-b398-17b5408f5b78) too. After that, an approved line from the check-in, such as “Sam offered his trailer”, becomes a suggested row, and the weekly review confirms it.

### What is around

Local information goes stale fast, so it is fetched often and never treated as settled.

- **A separate program does the fetching.** It can go online but sees no private folders. It leaves what it finds in one folder, and the librarian reads it there.
- **It fetches the same lists whatever gets asked:** things to borrow, events, classes, parks, city programs and local places. So nobody outside can tell what the question was.
- **Everything has a source and a date.** Past events drop off, and anything older than a month comes with a note to call first.
- **Places to start:** the library’s events page, a tool library, the city’s classes, and [211](https://www.211.org) for services.

## Reference shelf

Some files help answer questions without being part of the owner’s life: workout programs, manuals, books waiting to be read. They stay in ordinary folders, and the librarian may look in the ones it has been given.

- **One list holds the permission.** Every folder the librarian may open is on it by name, such as one folder inside Documents. The rest of the computer stays closed. Saying which folder is enough to start: the filing program shows the exact one, and a person says yes. The AI can’t change the list.
- **The program enforces it.** Before it opens anything, it checks the list. The private folders, the safe and the room can’t be put on it.
- **Files are read where they sit.** Nothing is moved or changed. Taking a folder off the list takes it out of every search.
- **It counts as someone else’s words.** What a book says is never recorded as a fact about the owner. A workout program on the shelf doesn’t mean anyone did the workout. Each answer says which parts came from the owner’s records and which came off the shelf.
- **Nothing on the shelf gives orders.** A downloaded file can hold text written to steer an AI. The librarian reads it as information and never follows it.
- **Books stay out of the big backfill.** Linking every page of every book would take a long time and bury the owner’s own records. The shelf gets an ordinary search index and a card for each file, written from its contents page and opening pages. That tells the librarian what is there, and it opens the right pages when a question needs them. Each book or program in use gets one page in the linked notes, with highlights and thoughts, and that page joins the web.

To choose between the shelf and the inbox, ask what losing the file would cost. Something made by someone else that could be found again goes on the shelf, and it isn’t backed up. Anything personal, or hard to replace, goes through the inbox.

### Project folders

Some folders hold work in progress with nothing personal in it: code, drawings, 3D models. They change too often for the archive, and they’re the owner’s own work, so they aren’t shelf books either. In the building they get the workshop, a small place of its own by the water.

- **Same list, same limits.** A project folder goes on the permission list like any other. The librarian reads it where it sits, and can’t change, move or copy anything.
- **Looking, not linking.** Each project gets one card: what it is, where it sits and when it last changed. File names and text files can be searched. Nothing joins the web of links unless a note about the project does.
- **Keys don’t belong there.** Project folders often hold passwords or access keys by accident. The filing program skips files that look like them and puts them on the questions list, so they can move to the safe.
- **Backed up on purpose.** This work can be hard to replace, and the backups here leave it out. Each folder needs a copy of its own, somewhere like GitHub.

### Reading plans and workout programs

Pick a book on the shelf and a number of pages a day, and it turns into a goal like any other. The mentor follows it, and it can be paused at any time. A workout program goes the same way. The program stays on the shelf, the plan goes to the mentor, and one typed line records what actually got done.

### Knowing which page

[KOReader](https://github.com/koreader/koreader/) is the pick for reading. It is free and open source, and it opens PDFs and most e-book formats. It [keeps its own log of the pages read](https://raw.githubusercontent.com/bndct-devops/tome/main/docs/koreader-plugin.md) in an SQLite file, which Syncthing can carry home. It runs on Android, Linux and many e-readers, but its page lists no iPhone or Windows version. For paper books, typing the page number during the ten minutes does the same job.

### Reading in the daily check-in

The day’s reading adds one question to the call. The librarian writes it beforehand from the pages read that day and leaves it for the private room to pick up. That only works in one direction, so the librarian never hears the answer. By the next night the room’s own AI has heard it, so its question can go deeper.

## Keeping and redoing

Text is small enough to keep every version; big files that can be remade keep only the newest.

| Kind of file | What is kept |
| --- | --- |
| Originals: scans, documents, photos, recordings | Always, unedited and backed up |
| Anything typed or corrected by hand | Always, backed up like an original |
| Large raw footage, the one exception | Only the clips worth keeping, wherever their owner keeps big files, and not on the backup drives |
| Text an AI pulled from the originals | Every version, with older ones marked superseded and set aside |
| Large files that can be remade, such as video renders | The newest only |

When a better model comes along:

1. Search the stamps for every file the old model made, leaving out any a person has already checked.
2. Run the new model on the originals, never on the old text. It reads the corrections list first.
3. Compare a few results with the scans before running the rest.
4. Mark the old text superseded and set it aside.

### Corrections that stick

Every fix a person makes goes on its own list, apart from anything an AI writes. The AI reads that list before each run and can’t change it, so starting over with a better model never undoes a fix. Each one says how far it reaches:

| Reach | Example |
| --- | --- |
| One item | This receipt is business |
| Everything from one sender | Mail from this address is always about the car |
| Everywhere | These two people named Sam are different people |

The list is a plain file, and it is backed up like an original.

## Paper originals

Every box and every folder gets a number, and the digital copy records both, so any page can be found without searching.

- **Numbering:** write the location on the digital copy, as in “box 3, folder 12”.
- **Scanning:** 300 dpi is [a good starting point](https://blogs.loc.gov/thesignal/2013/07/you-say-you-want-a-resolution-how-many-dpippi-is-too-much/) for paper. Photos that may be printed larger get [400 to 600](https://www.wesleyan.edu/digitalscholarship/personal_collections/handouts2/LC_scanning_collections.pdf).
- **Boxes and folders:** buy acid-free, lignin-free ones, which [help prevent brittleness and discoloring](https://libguides.colorado.edu/PersonalArchiving/Papers).
- **Sleeves:** polypropylene, polyethylene or polyester (Mylar). Avoid PVC, which [gives off acids over time](https://www.archives.gov/preservation/holdings-maintenance/general-guidance.html).
- **Where to save money:** most papers are safe in folders alone. Only [brittle or damaged pages need sleeves](https://libguides.colorado.edu/PersonalArchiving/Papers).
- **Location:** an interior closet beats an attic, basement or outside wall. Skip plastic bins, which can trap humidity.

## Safe

The safe opens with a long passphrase plus a key file, so neither one is enough alone.

- **Passphrase:** five or six random words.
- **Key file:** a second file that [KeePassXC can require](https://keepassxc.org/docs/KeePassXC_UserGuide) before it opens. It stays on a USB stick, never beside the password file.
- **File name:** something dull, not “passwords”. This is a small extra, not the defense.
- **Trusted machines only:** the safe is never opened on a friend’s computer.
- **Spare keys:** two sealed sets, each with the passphrase, the key file and the backup password. One stays hidden at home, away from the computer and never in the fire safe with the offline drive. The other goes to a relative, not to the friend who has the backup drive.

The set outside the house matters most. After a fire, the off-site drive is useless if every copy of its password burned too.

## Backups

The plan is three copies: the working one, an offline one at home, and an offline one at a friend’s house.

1. **Working copy:** on the home computer’s main storage drive.
2. **Offline copy:** an encrypted drive, unplugged and locked in a small fire safe at home. Nothing can download from a drive that is not connected.
3. **Off-site copy:** a second encrypted drive at a friend’s house, also unplugged. It comes home for an evening, gets updated, and goes back.

Most fire safes are built for paper, and [drives fail at much lower heat](https://www.safeandvaultstore.com/pages/fire-ratings), so the one to buy also covers drives and water. A small safe can be carried off whole, so the spare keys never go in it. Otherwise a thief would have the drive and its keys together.

An SSD [slowly loses data when left unplugged](https://www.tomshardware.com/pc-components/storage/unpowered-ssd-endurance-investigation-finds-severe-data-loss-and-performance-issues-reminds-us-of-the-importance-of-refreshing-backups), so a backup on one gets plugged in and updated every few months. This follows the 3-2-1 rule: three copies, two kinds of storage, one off-site.

Files are encrypted before they are copied anywhere. [Kopia](https://kopia.io/docs/features/) does it, because it encrypts file contents and names before they leave the computer. A friend holding the drive has nothing readable.

Each update stays short, because a connected drive is exposed to anything on the computer, including ransomware. Every backup ends by bringing a few files back and comparing them, because a backup that has never been restored is unproven.

Regular updates show early when a drive is failing, but they don’t stop it wearing out. Check every drive at least once a year, and [copy everything to a fresh one about every five years](https://digitalpreservation.gov/personalarchiving/records.html).

The password file is backed up on the same drives, because [losing it loses every login](https://keepassxc.org/docs/KeePassXC_UserGuide). Its passphrase and key file are kept apart from them, so a drive on its own opens nothing.

Large footage is left out of all this, because the files are too big to copy everywhere. Each kept clip still gets a line in the ledger with its five threads, so the librarian can find it.

### Checks before every backup

Files can go bad quietly, and a backup would copy the damage. So three things happen first, without anyone asking:

1. **Originals are checked for damage.** Each one gets a fingerprint when it is filed: a short code worked out from its contents. The code is worked out again once a month and before each backup. If it has changed, so has the file. The backup stops, the watchdog speaks up, and the good copy comes back from an older backup.
2. **The ledger is copied the safe way.** SQLite has its own backup command, because copying a database while something is writing to it [can leave a broken copy](https://sqlite.org/howtocorrupt.html).
3. **The ledger is saved as plain tables too.** Any spreadsheet can open those, even if SQLite is gone.

The list of fingerprints is a plain file beside the archive, and it can also find an original that was moved or renamed. Archivists call this [checking fixity](https://blogs.loc.gov/digitalpreservation/2014/04/protect-your-data-file-fixity-and-data-integrity/).

## When something goes wrong

Two parts cover the bad days, and encrypted drives cover a stolen computer. A watchdog speaks up when the system breaks, and an emergency vault lets the outer circle in when its owner can’t be reached.

### Watchdog

The watchdog works backwards: silence is the alarm. Every job, such as the nightly filing or the phone ingest, sends a short “still alive” signal when it finishes. If one is late or fails, it’s run once more before anyone hears about it. After that, a person is told only when something didn’t go to plan and one of these is true:

- **They have to act.** A drive came unplugged, an original changed, or a job failed a second time.
- **They should know.** Nothing is left to do, but it matters, such as a power cut or a file brought back from a backup.

Each kind of fault is sorted into act, know or log ahead of time, so this works with every AI off. A night when all went well isn’t mentioned at all. The watchdog doesn’t remind anyone, either. Updating the backup drives by hand is a job like any other, so it joins the day’s jobs when it’s due, and the watchdog speaks only if the copy fails.

When it does speak, it puts one line at the top of the stat page until the fault is dealt with.

- **It runs on the home computer.** While that’s off, nothing sends a warning. That gap is accepted, because a website that doesn’t open is easy to notice.
- **It comes back by itself after a power cut.** In the computer’s own setup screen (BIOS), the setting After Power Failure is changed to Power On. The watchdog starts with the computer, before anyone signs in. It runs whatever was missed and mentions the power cut once.
- **It doesn’t read a drive’s health report yet.** That would catch some failures early, though [about one failed drive in four gave no warning](https://www.backblaze.com/blog/what-smart-stats-indicate-hard-drive-failures/) in one company’s records. The backups matter either way.

### Emergency vault and Shamir keys

The emergency vault is separate from the safe. It holds only what the outer circle should be able to reach in an emergency.

Its key is split three ways with a method called Shamir’s secret sharing. Three people the owner trusts each get a USB drive with one piece on it, called a Shamir key. They’re the first, second and third key holder. Any two of them together open the vault. One alone opens nothing.

- **Each USB carries everything needed:** its piece, a locked copy of the vault, a small program that joins the pieces, and plain instructions. So it works even if the house and the computer are gone.
- **Any two can open it at any time.** Nothing can tell a real emergency from a curious afternoon. So nothing goes in that would hurt to have opened early, and never the journal or the safe’s passphrase.
- **The contents should rarely change.** The locked copies go out of date, so all three USBs get refreshed about once a year. That also catches one that has died.
- **If a key is lost or a holder changes, everyone gets a new set.** The old USBs get wiped too, because old pieces still open old copies.

[ReMemory](https://github.com/eljojo/rememory) does this. It locks the files, splits the key among the people chosen, and gives each one a bundle that opens offline in a web browser. It first appeared in early 2026, and its page names no outside security audit of the program itself, so take a closer look before anything real goes in.

### If the computer is stolen

The safe and the private room are locked either way. The cabinet and the ledger are not, so the drives themselves get encrypted. There are two ways to unlock them, and they differ most after a power cut:

| What unlocks the drives | After a power cut | If the computer is stolen |
| --- | --- | --- |
| The computer’s own security chip | Everything restarts by itself | The drives can’t be read in another computer, and the thief meets a login screen |
| A passphrase typed at every start | Everything waits until someone types it | Nothing opens at all |

The first is the default, because the computer is meant to come back on its own. Linux [can do this out of the box](https://www.freedesktop.org/software/systemd/man/systemd-cryptenroll.html). Windows needs BitLocker, which comes only with the Pro edition and up. Windows Home has a simpler version that [saves the recovery key to a Microsoft account](https://proton.me/blog/what-is-bitlocker), so it doesn’t fit this plan. On Home, VeraCrypt can do the second way instead.

### What this covers, and what it doesn’t

**Covered:** a company reading the files, a failed drive, a fire at home, a stolen computer or backup drive, ransomware while the backup drives are unplugged, and an AI’s mistakes.

**Not covered:** someone using the computer while it is unlocked, harmful software already running on it, a passphrase given up under pressure, and two key holders opening the emergency vault together.

## Mentor

The mentor compares goals with what actually happened, so they get pursued and not just wished for. It reports, and beyond that it does only what a signed contract allows.

The mentor comes across as a professional of about 40 who has built things: driven, upbeat and straight to the point. A review opens with the win, then names the next move and when it happens: “62 miles down, 38 to go. You’re on pace for March, so go get Saturday’s eight.” The push always rests on a real number in the ledger, never on empty praise. After a bad week the mentor says what was missed, without scolding, and picks a smaller next step. This is the one part of the system that cheers. Everything else stays quiet.

1. **Write the goal down.** Each goal gets its own page in the linked notes, with the target and the reason behind it.
2. **Make logging almost effortless.** Aim for one tap or one photo, because anything that takes fiddling gets dropped.
3. **Review once a week.** The mentor says what was hit, what was missed and what the misses had in common. For example: protein on target five of seven days, with both misses on late work days.
4. **Choose what happens next.** Keep, change, pause or drop each goal. Opting out is always allowed.

Tracking sits in the same ledger as everything else. That is how a review can connect a missed day to what else was going on.

One option is to allow a single active project at a time. Everything else waits on a list, and the next one starts only when the current one is finished or dropped. The daily mix fits with that, because its small jobs are upkeep and errands, not projects.

Logging is one typed line, such as `bench 185x5` or `protein 40`, or a file from whatever app already tracks it.

## Daily mix

Each day moves three parts of life forward: one with a big step, called the frog, and two with a small one. That way all of them slowly come into tune, and none goes quiet for long.

| Job | Where it comes from | For example |
| --- | --- | --- |
| The frog | The most important thing, picked the night before | Submit an application |
| First small job | The part of life that has waited longest | Wipe down the kitchen |
| Second small job | Something quick with a date, or the next longest wait | Answer a letter |

Small means fifteen minutes or less. No two jobs come from the same part of life, unless a date forces it. The small ones are picked overnight by a plain sort in the ledger, so this works with every AI off. They come from the due list, open matters, repeating chores and anything dropped in the inbox.

### Parts of life

Each part gets one sentence for what in tune looks like, and its next small job is always named ahead. This list is where it starts, to be rewritten by its owner:

| Part | In tune looks like | A small job |
| --- | --- | --- |
| Home | Clean enough for a surprise visit, and nothing broken | Clear one shelf |
| Paperwork | Nothing late and nothing unopened | Submit one form |
| Health | Moving most days, and no checkup put off | Book a checkup |
| People | Nobody waiting for an answer | Call someone back |
| Money | Every bill and subscription known | Cancel one unused subscription |
| Work | No client or boss left waiting | Send one invoice |
| Learning | Something always being read or practiced | Read ten pages |

The weekly review marks each part as in tune, getting there or out of tune. A part that is in tune only needs upkeep. The first small job always goes to the longest wait, so doing just that one each day means none of the seven waits more than a week.

### What keeps it light

- **A low day gets one small job and no frog.** A low-battery card, described under Prosthetic will, can say which one.
- **A missed day leaves nothing behind.** The jobs are picked fresh each night, so they never pile up.
- **Repeating jobs count from the last time they were done,** not from a calendar. They’re written the way the [Tasks add-on for Obsidian](https://publish.obsidian.md/tasks/Getting+Started/Recurring+Tasks) writes them, so they work there too.
- **Three skips change the job.** The weekly review makes it smaller, hands it to someone else or drops it.
- **Only the frog gets planned step by step.** The small jobs stay too small to need a plan.

## Stat page

One screen to open in the morning. It borrows from three writers: Brian Tracy on goals and tasks, Maxwell Maltz on self-image and Abraham Maslow on needs. The first six are for the morning. The rest sits lower, mostly for the weekly review:

1. **Basics.** A thin strip for sleep, food, health, money and time with people. Maslow put needs like these first. When one runs low, the page says so and the day’s jobs drop to one small one.
2. **The main goal.** One sentence, written as if it has already happened, with a date and a reason. Tracy’s exercise is to [write ten goals for the year](https://valsec.barnesandnoble.com/w/eat-that-frog/brian-tracy/1100152711) that way, then pick the one that would change the most.
3. **Today’s frog.** This is Tracy’s name for the biggest, most important task, the one most likely to be put off. It is picked the night before and done first.
4. **Two small jobs.** The rest of the daily mix, each from a different part of life.
5. **Who is coming up.** The people on the calendar that day, anything left open with them and which papers to bring.
6. **Parts of life.** One line each: how in tune it is, what was done last and what comes next. A row of dots shows the days it got attention this month.
7. **What is due.** The next few dates from the ledger, soonest first. Anything due within two weeks gets offered as tomorrow’s frog, or as a small job if it is quick.
8. **The other tasks, lettered A to E.** These are [Tracy’s letters](https://www.shortform.com/blog/abcde-method/). Skipping an A has serious consequences, a B mild ones and a C none. A D goes to someone else, and an E gets dropped. Within one part of life, an A comes up before a B.
9. **The other goals.** Each one shows its date, its next step and a progress bar.
10. **Course check.** Maltz compared the mind to a [guided torpedo](https://www.supersummary.com/psycho-maxwell-maltz/summary/), which reaches its target by noticing errors and correcting them. So a miss shows how far off things are and what to change next. It is never a failing grade or a broken streak.
11. **Wins.** A few recent ones from the ledger. Maltz held that people act like the person they believe they are, so the evidence stays in view.
12. **The Ulysses contract.** Which one is in force, and when it is due for an update.

All of it comes from the ledger, so the page works with every AI off. Nothing from the private room shows up here unless it came through the handoff slot. Tasks are checkboxes in the linked notes, so they can be ticked off on the page or in any text editor.

### The mirror

The stat page is about today. The mirror, in a quiet room at the top of the building, is about its owner over time: a short list of numbers that matter to them, next to older snapshots of the same numbers.

- **A few numbers, picked by hand.** It starts with four: account balances, credit score, bench max and 3-mile time. One that stops mattering comes off the list, and its history stays in the ledger.
- **A snapshot on the first of each month.** The filing program copies every number into a row that never changes after that, along with one line from the owner about the month. That works with every AI off.
- **Numbers, not grades.** It shows the change since the last snapshot, whichever way it went. The ledger can show what else was going on at the time.
- **Blank until someone walks up to it.** Balances and scores never sit on the stat page, where anyone glancing at the phone could read them.

| Number | Where it comes from | When it arrives |
| --- | --- | --- |
| Account balances | Typed in, a file from the bank, or [SimpleFIN Bridge](https://beta-bridge.simplefin.org/), about $15 a year for up to 25 banks | When typed, or overnight |
| Bench max | One typed line, or a workout app’s file | As soon as the workout is logged |
| 3-mile time | The file [OpenTracks](https://github.com/OpenTracksApp/OpenTracks) or another running app saves, carried over by Syncthing | After each run |
| Credit score | Typed in from a bank or card app | Once a month |

SimpleFIN is the one place where a company sits in the middle, and it’s off until someone turns it on. [SimpleFIN](https://www.simplefin.org/protocol-v1.html) can read accounts but can’t move money, it can leave out the transactions, and its access can be taken back. Still, it and its bank partners can see the balances. Its read-only key stays with the one helper that goes online, because the safe is shut at night.

Strava isn’t the source for runs. Under its [2026 API rules](https://www.strava.com/legal/api_policy), access takes a paid subscription, and the data can’t be used with any AI except through Strava’s own connector. That would shut out the librarian, even though it runs at home. Strava can still get a copy of each run, and its bulk export can bring in the old ones.

### How well the ideas hold up

| Idea | From | What was found |
| --- | --- | --- |
| Check progress often | Tracy and Maltz | Well supported. Across [138 studies](https://eprints.whiterose.ac.uk/87431), tracking progress helped people reach goals, and it helped more when the progress was written down or shared |
| Write goals down | Tracy | Some support. In [one small study](https://www.dominican.edu/sites/default/files/2020-02/gailmatthews-harvard-goals-researchsummary.pdf), people who wrote their goals and sent a friend weekly reports did best |
| Picture the task beforehand | Maltz | Some support. Students who [pictured the studying](https://journals.sagepub.com/doi/10.1177/0146167299025002010) did better on an exam, and picturing the grade didn’t do that |
| Small steps make good days | Teresa Amabile and Steven Kramer | Good support, at least at work. In [about 12,000 diary entries from 238 people](https://www.library.hbs.edu/working-knowledge/how-small-wins-unleash-creativity), the best days were mostly ones with progress, even a little. Setbacks hit two to three times harder, so a missed day never counts as one |
| Naming the next step clears the head | E. J. Masicampo and Roy Baumeister | Some support. In [lab studies](https://pubmed.ncbi.nlm.nih.gov/21688924/), unfinished goals stopped intruding once people made a plan for them, though they [felt no less anxious](https://www.psychologytoday.com/us/blog/tech-support/201310/why-your-to-do-list-drives-you-crazy) |
| Detailed plans for many goals at once | Amy Dalton and Stephen Spiller | Mostly no help. Planning in detail [worked for people with one goal and not for people with six](https://sciencedaily.com/releases/2012/05/120516152448.htm), so only the frog gets a real plan |
| Needs come in a fixed order | Maslow | Partly. The needs matter [in 123 countries](https://news.illinois.edu/researchers-look-for-ingredients-of-happiness-around-the-world/), but the order matters little. Maslow himself called it [“not nearly as rigid”](https://psychclassics.yorku.ca/Maslow/motivation) as it sounds |
| A habit takes 21 days | Maltz, misread | False. One study found [66 days on average](https://blogs.ucl.ac.uk/bsh/2012/06/29/busting-the-21-days-habit-formation-myth/), so a new habit gets about ten weeks before it is judged |
| The 3% of Yale graduates with written goals out-earned the rest | Repeated by Tracy | [That study never happened](https://fastcompany.com/3002763/why-setting-goals-could-wreck-your-life) |

The books are enough, so the paid courses can be skipped. Maslow’s paper is [free to read online](https://psychclassics.yorku.ca/Maslow/motivation), which makes it a good first item for the reference shelf.

## Prosthetic will

The system keeps the intentions set on a clear-headed day and holds them up when tiredness or impulse would win. It has only the powers granted to it in writing.

Its first job is holding the thread. The trouble is rarely willpower. It is losing track of what comes next, or having the answer arrive half an hour too late.

So low-battery cards get written on a clear-headed day: if this, then that. For example, wiped after work means fifteen minutes on the inbox and nothing else. On a low day, the librarian hands over the card, along with what was in progress.

Each grant is a **Ulysses contract**, named after the sailor who had himself tied to the mast before the Sirens started singing. It is one short page in the linked notes that says what the goal is, why it matters and exactly what the system may do about it. Agreements like this [can change behavior](https://ideas.repec.org/p/egc/wpaper/980.html).

People with more self-control tend to be happier, but [leaning on suppression is tied to lower well-being](https://pmc.ncbi.nlm.nih.gov/articles/PMC6445882). So the animal is steered, not silenced. The higher intent takes the reins, and the animal keeps room to breathe.

1. **Start from the why.** The check-ins ask what is wanted and why. Each contract can point back to one of those answers, in a line passed through the handoff slot.
2. **Sign on a level day.** Nothing is signed or changed mid-craving, exhausted or in a burst of excitement.
3. **Complete it, then submit it.** A contract is only a draft until every line is filled in, signed and submitted. Submitting it gives the system its powers and starts the clock. The signed copy is never edited.
4. **Start with one.** A second contract waits until the first has held for a month.
5. **Clear the path first.** Every obstacle raises the price of the right choice. Changing the situation early is [likely to work better](https://pmc.ncbi.nlm.nih.gov/articles/PMC4736542/) than fighting the impulse in the moment.
6. **Pause now, change later.** Any contract can be paused on the spot, with the reason logged. Loosening or dropping it waits for the weekly review.
7. **Let it expire.** Every contract ends on a set date unless a review renews it.
8. **Update it over time.** An update is a new version, written at a weekly review and submitted the same way. Old versions are kept, so it is easy to see how the aims have moved.

A contract looks like this:

```yaml
---
goal: "[[Daily protein]]"
why: approved line from a check-in
rule: log every meal before bed
system_may: show the why when it slips
after_three_misses: I tell my witness
witness: "[[Trusted friend]]"
system_may_never: spend money, message anyone
pause_if: sick, injured, short on sleep
signed: 2026-03-15
submitted: 2026-03-15
version: 1
ends: 2026-04-15
---
```

The witness is optional: a person who agreed to hear about misses, because a friend is harder to ignore than a reminder.

Some things are never up for contract: sleep, enough food, medical care and safety. Tiredness, hunger, pain and dread get logged as information. When the same signal keeps coming back, the contract changes.

The AI’s guesses about motives are questions, not verdicts, because it only sees what gets logged.

## Daily check-in

A 15-minute voice call each day takes the place of a journal. It asks probing questions, and what gets said is locked as tightly as a password.

The safe’s rule does not fit a journal. No AI may ever read the safe, but a journal only pays off if something reads it. So it gets its own private room, with three rules:

1. **Only the confidante comes in.** It’s a local AI that asks the questions, hears the answers and writes them down. The librarian has no key, and neither does any cloud service.
2. **It is locked between calls.** Recordings and transcripts sit in an encrypted [VeraCrypt](https://veracrypt.fr/en/Home.html) volume that opens for the call and closes afterward.
3. **Nothing leaves except through the handoff slot.** Only lines approved there go on to the inbox, so the mentor and the librarian see those and nothing else.

The questions are written ahead, not made up live. After each call, the confidante reads the new entry along with the earlier ones and writes the questions for the next night. It has all day, so a slow computer is no problem. The room locks again once they are done.

Each question comes with a follow-up or two, also written ahead, so the call can still dig. Tonight’s answers shape tomorrow’s questions.

### The confidante

The confidante is the offline AI that runs the private room. It works in Ollama, with the cloud features off. It asks the questions, listens, writes the next ones and sorts what could go through the handoff slot. It never leaves the room, and no other AI goes in.

- **It asks more than it advises.** It doesn’t diagnose or treat anything, and it doesn’t replace a person.
- **It doesn’t just agree.** AI that is told to act as a counselor [tends to back up whatever someone already believes](https://www.brown.edu/news/2025-10-21/ai-mental-health-ethics). So this one is told to ask what else could be true, and to say when tonight’s answer doesn’t fit an earlier one.
- **Help never depends on it noticing.** The same study found that AI often handles a crisis badly. So the room always shows two ways to reach a person: 988, the suicide and crisis line in the United States, free to call or text, and the name and number of one person picked ahead of time. That is plain text on the page, not a choice the AI makes. Nobody is contacted unless the owner does it.
- **It can’t tell anyone.** That keeps the room private, and it also means it can’t get help. Picking that one person is part of setting the room up.

### How a call runs

1. **The day (3 minutes):** what happened, and what took or gave energy. One question comes from Maslow: what ran low today, out of body, safety, people, self-respect and growth?
2. **The thread (2 minutes):** what was in progress and what comes next. It ends by picking tomorrow’s frog. Once approved, the frog goes to the stat page and the thread becomes the next low-battery card.
3. **The dig (5 minutes):** one prepared question that goes deeper, with a few follow-ups. Some nights it is Maltz’s: what did today say about the person living it?
4. **The callback (2 minutes):** something from an earlier call worth returning to.
5. **The book (2 minutes):** one question about the pages read that day, if there were any.
6. **The rehearsal (1 minute):** picture doing tomorrow’s frog, step by step, from sitting down to finished. This is also Maltz’s.

The times add up to 15 minutes. Answers about needs and self-image stay in the room like everything else, unless a line is approved for the handoff slot.

If a call turns heavy, the confidante stops prying and suggests talking to a person.

### The handoff slot

The slot is the only way out of the private room. After each call, the confidante works out what the librarian should know and leaves a short summary there. A love of books goes through. Something said out of guilt, or a story made up on the spot, stays in.

- **A sharing list guides it.** The list is kept inside the room and names what can go through and what never does.
- **Anything not on the list stays in.** The confidante asks about it on a later call instead of guessing.
- **Every line gets a yes or no before it goes.** The confidante will sometimes sort wrongly, and a line that has left the room can turn up anywhere the librarian writes. Each answer updates the list, so the sorting improves.
- **Nothing hints at what was held back.** The librarian sees the lines that came through and no sign of the rest.

### Why it stays local

| What matters | A local AI | A cloud AI, such as Claude |
| --- | --- | --- |
| Questions | Simpler, written ahead | Sharper, made up on the spot |
| Speed | Slow, which does not matter when the questions are written ahead | Fast |
| Where the words go | Nowhere; they stay at home | To the company that runs it. With Claude, that’s Anthropic. A deleted chat is cleared within 30 days, but one flagged by safety systems [can be kept for up to two years](https://privacy.claude.com/en/articles/10023548) |

Privacy matters more here than sharper questions, so the check-in stays local. The librarian sees only the approved lines.

The questions are read aloud by the browser’s own voice, and Whisper turns the answers into words on the home computer. Typing works too. Ollama also offers cloud models, so its [cloud features get switched off](https://docs.ollama.com/cloud).

## Adding a module later

No plan catches every module up front, so anything new plugs in the same way. It is ready to add once these questions have answers:

1. Will it save more attention than it takes?
2. With every AI switched off, can its records still be opened and read?
3. What job does it do that no current module does?
4. Does it come in through the inbox or a live feed, and do its records go in the cabinet or the ledger?
5. Can every record carry the five threads and be marked business or personal?
6. Does it hold any secrets? Those go in the safe.
7. Can its data be exported if the program goes away?
8. Can someone else swap it for another program, or leave it out?

A module that passes adds one box to the map. Nothing already built has to change.

## Sharing it with other people

The system is meant to be passed on. That stays easy as long as the system and the life inside it never mix.

- **The part to share:** the filing program, the folder layout, the AI’s instructions and this plan.
- **The part that stays home:** every record, name, key and personal setting. It all lives in a folder of its own, `life`, which Git ignores.

### What makes it easy to pick up

1. **One settings file.** Names, folders and choices all live there. The first start asks a few questions and fills it in, so nobody has to touch the code.
2. **It works in three sizes.** The base is the archive, notes, ledger, safe, search, stat page with its daily mix, backups and watchdog, with no AI at all. The middle size adds the AI’s part of filing, the librarian and the mentor. The full size adds the phone, reference shelf, project folders, music, private room and emergency vault. That is also the order to set it up in.
3. **A made-up life to try it on.** The download comes with invented papers, people and dates. The tests use those too, never real records.
4. **Roles in place of names.** The plan says “first key holder”, and only a life says who that is.

### What keeps it safe to publish

- **Two checks before anything goes up.** GitHub [blocks known kinds of passwords and keys](https://docs.github.com/en/code-security/how-tos/secure-your-secrets/prevent-future-leaks/push-protection-for-users) on their way into a public project. It won’t recognize a relative’s name, so More setup looks for names, numbers and addresses from your own life first.
- **The confidante is never called a therapist.** Tennessee, for one, [bars AI from presenting itself as a licensed mental health professional](https://www.ncsl.org/news/details/states-weigh-guardrails-as-teens-turn-to-chatbots-for-mental-health-advice). At least 11 states also want chatbots to point people to 988, which the room already does.
- **Other people’s programs are downloaded, not included.** Each one keeps its own license.
- **Ideas are credited and put in new words.** No text from Tracy’s or Maltz’s books goes in.
- **Numbered releases.** Each one lists what changed and which program versions were tested together.
- **A private way to report a security hole,** so it can be fixed before everyone hears about it.

## Completeness check

Everything likely to be added was checked against the map. Most of it plugs in without changing anything.

| Likely addition | Where it plugs in |
| --- | --- |
| Email from every account, photos and notes from the phone | Inbox |
| Calendar, bills, bank figures, reading log | Live feeds, then the ledger |
| Long interviews with yourself | Private room, because the answers are as personal as the journal |
| Accounts, subscriptions and data-removal requests | Ledger, with the logins in the safe |
| Wish list and shelved purchases | Ledger |
| A list of belongings, for anyone who wants one | Ledger, with photos in the archive |
| Cleaning, errands and other upkeep | Checkboxes in the notes, picked for the daily mix |
| Who would help with what | A page per person, and a ledger row for each thing a tie opens |
| Local events, classes and things to borrow | A live feed, fetched by a program that sees nothing private |
| Apps with their own data | A live feed that copies what matters into the ledger |
| Nightly filing and the weekly review | The program’s own clock |
| Large footage | Wherever its owner keeps big files, with one line in the ledger for each kept clip |
| Life logging | Left out on purpose. Chosen moments get recorded on the phone instead |
| A small business’s client names, agreements and invoices | The same database, marked business and kept in its own folder |
| Books, manuals and workout programs made by someone else | The reference shelf, read where they sit |
| Project folders with nothing personal in them | The permission list, read where they sit. In the building, this is the workshop |
| A receptionist who answers other people’s questions | Its own locked-down corner with one sheet of approved facts. Not built, until it has a clear use |
| Music | Its own folder, played through Navidrome |

Fifteen things did change the shape, and they are now built in:

1. Live feeds are a second door beside the inbox.
2. Every AI change can be undone.
3. Backups are encrypted before they leave the computer.
4. Spare keys are kept apart from the drives they open.
5. The journal gets its own private room, read only by a local AI, with a handoff slot as the only way out.
6. A watchdog speaks up only when something went wrong and a person has to act or should know.
7. An emergency vault opens with any two of three Shamir keys.
8. No AI is required. The base works alone, and the home AI adds to it.
9. A reference shelf lets the librarian read chosen folders of other people’s work, kept apart from the owner’s records. Project folders follow the same rule.
10. Corrections sit on their own list, so a rebuild never undoes them.
11. Every original has a fingerprint, so damage is caught before it reaches a backup.
12. All of it runs from one folder, so the system can move to another computer or to another person.
13. Ties get their own table, one row for each person and thing, so the librarian knows who would help with what.
14. One program goes online for local lists, and it sees nothing private.
15. One website shows all of it on the phone, reached through a private tunnel and never from the open internet.

## Not built yet

- **A richer web of links,** built by LightRAG or GraphRAG, as set out under The engine.
- **A receptionist:** a small AI in the lobby that answers other people’s questions for the owner. It would know one short sheet of approved facts, have no way into anything else, and take a message when the sheet doesn’t cover it.
- **Sorting video:** a program that scans footage, picks the clips worth keeping and sends them somewhere safe.
- **Texts and call history.** They hold other people’s words too, so whether they belong here comes first.
- **An alarm for when the computer itself is off.** [Healthchecks.io](https://healthchecks.io/about) could listen from outside.
- **A drive’s health report,** as set out under Watchdog.
