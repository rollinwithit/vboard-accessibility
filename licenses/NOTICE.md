# Licences and third-party notices

## This project

The Vboard accessibility customisations are free software: you can redistribute them and/or modify them under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version. The full text is in [`LICENSE`](../LICENSE). They are distributed in the hope that they will be useful, but without any warranty; see the licence for details.

## Vboard

The add-ons modify, in memory, the Vboard on-screen keyboard and embed reviewed copies of some of its source files as test fixtures and compatibility references (`work/window-original.py`, `work/constants-original.py`, `work/input-backends-upstream.py`, `work/prediction/upstream-gesture.py`, `work/prediction/upstream-suggestions.py`, and the reference strings derived from them inside the installers).

- Maintained upstream: [archisman-panigrahi/vboard](https://github.com/archisman-panigrahi/vboard), copyright © 2025 mdev588 and © 2026 Archisman Panigrahi, licensed under the **GNU General Public License v3.0** (the version 2.7.0 sources used here state "This project is licensed under GPLv3"). This project is licensed GPL-3.0-or-later to be compatible with it.
- Original project: [mdev588/vboard](https://github.com/mdev588/vboard), which declared the GNU Lesser General Public License v2.1; a copy is kept in `LGPL-2.1.txt` for the record.

The fixtures are included for comparison and testing and are not represented as newly authored code. Credit remains with the original developers and subsequent contributors. The system Vboard package stays installed separately and is never modified on disk.

## English frequency model (ranked completion)

`work/prediction/prediction-english.json` is an adaptation of the small English word list of [wordfreq](https://github.com/rspeer/wordfreq), data copyright 2022 Robyn Speer, under **CC BY-SA 4.0**. The adapted file is supplied under the same licence. `work/prediction/PREDICTION-DATA-NOTICE.txt` carries the complete original attribution, including the SUBTLEX, Google Books Ngrams, OpenSubtitles, Leeds, Wikipedia and ParaCrawl credits that wordfreq requires, the exact transformation applied, and the source hash. It is installed next to the data and must be kept with it. Robyn Speer must be credited under that name.

## Next-word model

`work/next-word/next-word-english.json` combines word sequences derived from English sentences contributed to [Tatoeba](https://tatoeba.org) (**CC BY 2.0 FR**) with the wordfreq-derived vocabulary above. The combined model is supplied under **CC BY-SA 4.0**. `work/next-word/NEXT-WORD-DATA-NOTICE.txt` records the source archive, its hash, the sampling and transformations; `work/next-word/NEXT-WORD-AUTHORS.txt` lists the Tatoeba contributors whose sentences were sampled, with unowned sentences credited to the Tatoeba community. No endorsement by Tatoeba or its contributors is implied. Both files are installed next to the model and must be kept with it.

## Linux command catalogue

`work/linux-prediction/linux-command-prediction.json` records command names and argument sequences compiled from the public manuals listed in `work/linux-prediction/README-linux-prediction.txt`; it is original work of this project under the project licence.

## Licence texts

- `LICENSE` (repository root): GNU General Public License v3.0.
- `licenses/LGPL-2.1.txt`: GNU Lesser General Public License v2.1 (the original mdev588/vboard declaration).
- Creative Commons licences: [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode.en) and [CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/legalcode).

The same data files and notices are embedded in their self-contained installers, so what is installed carries its attribution with it.
