# Contributing

Thanks for looking. This port was made and tested with a single tablet, so anything you find out with yours is new.

## Report how it runs on your tablet

Open an issue with the **Tablet report** form. "Everything in the table worked" is a useful report too.

To see which parts still need someone, look for "Runs", "Built" and "Open" in [docs/status.md](docs/status.md). Good ones to start with need no code: pair a Bluetooth device, wait for a GPS position outdoors, put in an SD card, plug in headphones, copy a file over USB.

## Never share these

Issues, logs and pull requests are public. Leave out:

- backups, or any file taken from one: they hold your tablet's IMEI and calibration data;
- IMEI, serial number, Wi-Fi names and addresses. `dmesg` and `logcat` can contain them, so read a log before you attach it;
- stock firmware, MediaTek's closed files, and Silead's touch firmware (`gslx680_fw.h`).

## Send a change

1. For anything bigger than a small fix, open an issue first, so we agree on the direction.
2. Set up the build with [docs/building.md](docs/building.md). [docs/development.md](docs/development.md) has the loop for trying a change, and the traps that already cost time.
3. Run the checks for what you changed. The table is in [AGENTS.md](AGENTS.md#checks).
4. Update [docs/status.md](docs/status.md) in the same pull request, in its own words: "builds", "runs" and "works" are different claims.
5. Say what you tested, and on which tablet. "Not tested on a tablet" is fine when it is said.

Kernel changes are made in the kernel clone and exported again as patches; please don't edit the patch files by hand.

**Style:** plain English in documents, short comments, Python with the standard library and exact type annotations, one topic per commit.

**With AI tools:** welcome, and much of this repository was made with one. Say so in the pull request. You have to understand the change and be able to answer questions about it.

## What belongs here

Two installs: a standard one with full hardware support, and later a slim one for reading. Setting up apps, and features for other devices, don't belong here. Patches that help other tablets with the same chip are welcome.

## Licence of your contribution

What you send is under the licence of the part you change: GPL 2.0 for `kernel/patches/`, Apache 2.0 for everything else. Only send work that you may share under it, and keep the origin and authors of code you took from elsewhere.

## Security problems

Known weaknesses are listed in the [README](README.md#know-before-you-install). For a new one that puts owners at risk, please use "Report a vulnerability" in the repository's Security tab instead of a public issue.

Be kind, and assume the other person means well.
