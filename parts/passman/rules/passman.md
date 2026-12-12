# The passman architecture invariants: the server never sees plaintext, soft deletes, revision-checked writes

These constrain almost every change; the full design is in `docs/passman/technical-specs/`.

- **The server never sees plaintext.** Master password, master key, stretched key, vault key, recovery key and share key stay in the client. The server stores ciphertext plus structure (ownership, item type, timestamps, deleted flag).
- **One password logs in and unlocks.** Argon2id over the master password gives the master key; HKDF gives the stretched key that wraps the vault key; PBKDF2 gives the auth hash sent as the password field. `POST /prelogin` hands out the salt and KDF parameters before login, and fakes both for an unknown email so the answers look alike.
- **Every ciphertext is `v1.<base64url(iv)>.<base64url(ciphertext||tag)>`**, AES-256-GCM, with additional authenticated data binding it to its row (`item:<id>`, `space:<id>`, `share:<id>`, `vaultkey:<user id>`).
- **Writes are revision-checked.** Every `PATCH`/`DELETE` carries the revision the client last saw; a mismatch answers `409` with the current row.
- **Deletes are soft.** `deleted_at` set, revision bumped, `enc_data` emptied. A daily Cron Trigger reaps tombstones older than 30 days and expired shares.
- **No list or search endpoint for items.** Clients pull `GET /sync?since=<cursor>` in pages of 500 and search their own decrypted copy.
- **A row of another user answers `404`, never `403`.**
- **Client-made ids.** Spaces, items and shares are UUID v7 made by the client; the server rejects a duplicate.
