# Changes

## 1.0.0, December 26, 2026

The first one. Everything in the guide is here.

**Tested together,** always with made-up papers, on Windows Server 2025 (it shares its base with Windows 11) and on Linux:

| Program | Version |
| --- | --- |
| Python | 3.13 |
| Tesseract | 5.4 on Windows, 5.5 on Linux |
| Kopia | 0.23.1 |
| KeePassXC | 2.8.0 |
| VeraCrypt | 1.26.31 |
| Ollama | 0.40.26, with gemma4:e2b and bge-m3 |
| Whisper | small.en |
| WireGuard | 1.1.1 |

`app/tests/with_real_programs.py` runs these for real on Windows:

- a backup, damage found and put right, and a whole life brought back to an empty folder
- the private room opened, talked in and locked again
- papers read, questions answered and a review written by a small real model
- a voice note turned into words
- starting before anyone signs in, the firewall rule and the phone's tunnel
- the outside helper, with SimpleFIN's made-up bank

**Not tested yet:** gemma4:26b, which is the model to use, because it needs more memory than the test computers have. Also a real phone and router, a real bank, ReMemory's keys on real USB sticks, Syncthing and Navidrome.
