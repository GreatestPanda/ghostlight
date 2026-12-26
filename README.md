![Ghostlight](docs/pictures/banner.png)

A robust personal life organization system. It looks after one person's papers, dates, goals and people, on their own computer.

![The building Ghostlight opens as. The light is on in the lobby, where one thing needs its owner](docs/pictures/lobby.png)

*Everyone in these pictures is invented. The made-up life comes with the download.*

## What it does

- **Files your papers.** Drop scans, photos, emails and notes in the inbox. That evening each one is dated, read and put away. The original never changes.
- **Reads them for you.** An AI on your own computer sums up each paper and links it to the people, places, things and projects it's about. Plain code checks every name, date, amount and quote against the paper before it goes on file.
- **Picks your day.** One big job and two small ones, from different parts of life, so nothing waits too long.
- **Answers questions** from your own records, and shows the papers it used.
- **Keeps goals moving,** with a weekly review and agreements you make with yourself.
- **Gives you a private room** for a daily check-in, behind its own password. No other part has the key.
- **Backs itself up** to drives you unplug, then opens a few files from the copy to be sure it works.

Nothing it knows is sent to anyone. The main program blocks its own way to the internet, and the one helper that goes online can open only its own folder. With every AI switched off, all of it can still be opened, read and searched, because it's kept as folders, text files, tables and one SQLite file.

## Try it

You need Windows and [Python 3.13](https://www.python.org/downloads/), 64-bit.

1. On this page, press **Code**, then **Download ZIP**. Unzip it where it should live.
2. Double-click **Try the made-up life**. The first time, it fetches about 120 MB of packages, once.
3. The building opens in your browser, with invented people and papers to look through.

Windows may stop a file it hasn't seen before. Press **More info**, then **Run anyway**.

**Start Ghostlight** opens an empty one of your own, and the [guide](app/GUIDE.md) takes it from there. The home AI, the locks, the backups and the phone each take one more step.

On Linux, install Tesseract and run `sh "app/Start Ghostlight.sh" try`.

## How far along it is

This is the first version. [Changes](app/CHANGES.md) says what it has been tested with and what it hasn't. Keep your own copies of anything that matters until you've watched it work.

## On the phone

The same website opens on the phone, through a private tunnel. It's never on the open internet.

<img src="docs/pictures/phone.png" width="300" alt="The day's jobs on a phone"> <img src="docs/pictures/phone-mirror.png" width="300" alt="The mirror on a phone, with a few numbers over time">

## What's here

| | |
| --- | --- |
| `app/ghostlight/` | The program. Python, mostly its standard library |
| `app/ghostlight/instructions/` | What the home AI is told, in plain text files |
| `app/ghostlight/web/` | The website, with no outside parts |
| `app/ghostlight/room/` | The private room, a program of its own |
| `app/tests/` | `python -m unittest discover -s app/tests`, with stand-ins for Ollama and Kopia |
| `app/GUIDE.md` | How to use it, one part at a time |
| [`docs/PLAN.md`](docs/PLAN.md) | The plan behind it: what each part is for, and why |
| [`docs/ROOMS.md`](docs/ROOMS.md) | What's behind each room, with a map |
| `docs/brand/` | Logos, icons and colors |

## Keep your life out of it

Your papers and settings go in a folder called `life`, beside `app`. Git ignores it, along with anything else at the top that isn't part of the program. Before you share a changed copy, **More setup**, 11 looks through it for names, numbers and addresses from your own life.

## Good to know

- **The confidante isn't a therapist** and never says it is. Its page always shows 988, the crisis line in the United States. Somewhere else, change that line first.
- **Found a security hole?** [Here's how to report it](SECURITY.md) without telling everyone.

## Credits

The day's frog, the letters A to E and writing a goal as if it's done come from Brian Tracy. Self-image, correcting course and rehearsal come from Maxwell Maltz, and the basics from Abraham Maslow. All of it is in new words here.

Ghostlight is under the [MIT license](LICENSE). The packages it fetches keep their own, and so do the programs it can start: Ollama, Tesseract, KeePassXC, VeraCrypt, Kopia, WireGuard, Syncthing, Navidrome and ReMemory. None of those are included. The typefaces, Josefin Sans and Atkinson Hyperlegible, are under the SIL Open Font License.
