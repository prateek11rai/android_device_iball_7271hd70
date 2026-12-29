# Making a release

One version is two releases with the same number: the system here, the kernel in [its own repository](https://github.com/prateek11rai/android_kernel_iball_7271hd70). A tag alone isn't enough, visitors find nothing under Releases then. Both are normal releases, so both say "Latest"; mark one as a pre-release only when it is known to be unsafe.

**Stop at every ✋ and ask the owner.** What is public stays public.

`V` is the new version, such as `v0.1.7`. All commands start in this repository; `local/kernel` is the clone of the kernel.

## 1. The kernel, if it changed

```sh
python3 tests/run.py kernel -v                               # every line PASS or KNOWN
sh rom/build.sh --kernel --slim --try                        # on the tablet; either build will do
python3 tests/run.py tablet --report local/tested.json       # no FAIL
```

A connected cable keeps the tablet awake. So also pull it out, press the power key, wait a few minutes, and look for a restart that nobody asked for: `adb shell dumpsys dropbox | grep SYSTEM_BOOT`.

✋ Push the kernel. Then:

```sh
git -C local/kernel rev-parse HEAD > kernel/COMMIT
python3 tests/tested.py local/tested.json                    # renews the kernel's .github/TESTED.md: read it, commit it there
```

## 2. The packages

Commit everything here, `docs/status.md` too. Then:

```sh
uv run --python 3.10 tests/unit/run.py                       # the oldest Python the README promises; GitHub has a newer one
sh rom/release.sh $V
```

It builds both systems without your adb key, packs them, puts the kernel into `local/release/$V/kernel/`, and runs `tests/run.py release $V`: nothing private, nothing missing, and what changed since the last version. The last line says whether the tablet has to test something more.

New pictures (`rom/screenshots.py`) only when something in them changed. Look at each one, and commit them before this step.

## 3. The texts

`local/release/$V/notes.md` starts from [`.github/release_notes.md`](../.github/release_notes.md), `local/release/$V/kernel/notes.md` says what changed in the kernel and links to the system's release. Short, plain, only what is new. Run `python3 tests/run.py release $V` again: it reads them too.

## 4. Publish

✋ Show the owner both texts and what goes up. After a yes, the kernel first, because the system's text links to it:

```sh
git -C local/kernel push
git -C local/kernel tag $V "$(cat kernel/COMMIT)" && git -C local/kernel push origin $V
(cd local/release/$V/kernel && gh release create $V zImage config SHA256SUMS --verify-tag --latest \
  -R prateek11rai/android_kernel_iball_7271hd70 --title "$V: WHAT IS NEW" --notes-file notes.md)

git push
git tag $V "$(unzip -p local/release/$V/iball-7271hd70-full-$V.zip COMMIT)" && git push origin $V
(cd local/release/$V && gh release create $V *.zip storage.apk SHA256SUMS --verify-tag --latest \
  -R prateek11rai/android_device_iball_7271hd70 --title "$V: WHAT IS NEW" --notes-file notes.md)
```

## 5. Look at it from outside

```sh
mkdir -p local/look && gh release download $V -R prateek11rai/android_device_iball_7271hd70 -D local/look --clobber
(cd local/look && shasum -a 256 -c SHA256SUMS)
```

Open both release pages: the pictures load, every link works, both say "Latest".
