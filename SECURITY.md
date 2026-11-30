# Security policy

## What this project protects, and what it does not

The Local Vault is a small, local password helper for people who cannot use a physical keyboard: it exists so that a password can be pasted with two clicks instead of being typed one on-screen key at a time where anyone can watch. It is **not** an audited password manager, and it makes no claim beyond the following.

**It does:**

- store entries only on your disk, in `~/.local/share/vboard-local-vault/data/vault.json`, encrypted with AES-256-GCM under a key derived from your passphrase with scrypt (n=131072, r=8, p=1, random 16-byte salt, 12-byte nonce), with the format version authenticated;
- keep names encrypted too, write atomically with fsync, keep one previous encrypted version, lock the file against concurrent writers, disable core dumps for the helper process, and never intentionally write a plaintext password to a file, argument, environment variable, log or notification;
- expire a copied password from the clipboard after two minutes, clear it when the helper window is closed, and mark it with the MIME hints (`x-kde-passwordManagerHint=secret`, `application/x-copyq-secret=1`) that compatible clipboard managers honour;
- lock after five minutes without input, or at the end of a session you chose (one hour, or four hours ticked by default), and pause Vboard's word suggestions and gesture typing while the helper is open;
- run entirely offline: no network access, no accounts, no telemetry, nothing downloaded.

**It cannot:**

- protect an unlocked desktop. During a session, anyone who can click on your screen can copy your passwords; use **Lock now** before leaving the computer. The helper does not watch the screen locker;
- defend against malware or any software running as your user or as root, including anything that can read process memory, capture input, or watch the clipboard. Python and Qt cannot guarantee that freed memory is erased, and unlocked values may reach swap or a hibernation image;
- clear a password that another application, clipboard history or device already retained, or guarantee secure erasure of old vault versions on an SSD;
- recover a forgotten passphrase. There is no reset.

The clipboard route is a deliberate trade-off: it is the one that works with every application on Wayland without a browser extension or an accessibility bus, at the cost of a two-minute window on the clipboard.

The other add-ons patch the Vboard process in memory and only ever write inside your home folder. They read the installed Vboard source to make sure it is the version they were reviewed with, never execute what they find, and need no sudo. The Linux command prediction reads the names of executables on your PATH once; it does not run them.

## Reporting a vulnerability

If you find a problem that could expose a stored password, weaken the encryption, defeat the clipboard expiry, or let an installer write outside the user's home, please report it privately rather than in a public issue: use the repository's **Security → Report a vulnerability** form on GitHub. Say what you found, how to reproduce it, and which version (`git describe` or the release number). You will get an acknowledgement, and a fix or a documented limitation in the changelog with credit if you want it. There is no bounty; this is a volunteer project.

Problems that are limitations by design (anything under *It cannot* above) are better as public issues or documentation improvements.

## Supported versions

Only the latest release is supported. Installers refuse to run against a Vboard version other than the one they were reviewed with, so a security fix will generally come as a new revision that users apply by undoing the previous one.
