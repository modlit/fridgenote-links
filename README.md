# fridgenote-links

Static site backing the FridgeNote Android app, served by GitHub Pages at
`fridge.modlit.io`. Public so GitHub Pages can serve it; the app's own source
lives in the private `fridgenote` repo.

- `.well-known/assetlinks.json` — Android App Links verification. Lists two
  package names, each with both signing certificates (release, and the
  container's debug key so sideloaded debug builds also open links):
  - `io.modlit.fridgenote` — the app's current package name.
  - `com.fridgenote` — the old package name, from before the rename. It stays
    listed until no install of it remains, so phones still running the old
    build keep opening links. Remove it only once that is true.
- `join/` — the landing page a join link points at. It is a fallback: if the
  app is installed and verified, Android opens the app instead and this page
  is never seen. If the app isn't installed, the page says so and asks the
  person to install it and tap the link again.
- `privacy/` — the app's privacy policy: what is stored, what is sent where,
  how to delete a fridge, and a contact for questions or deletion requests.
- `index.html` — a one-line home page saying what the site is for.

Join links carry the fridge's encryption key **in the URL fragment**, after
the `#`. Fragments are never sent to a server, so neither GitHub nor any link
preview ever receives the key. It reaches only the phone that opens it.

If the app's signing certificate ever changes, update the fingerprints for
**both** package names in `assetlinks.json`, or every link will silently stop
opening the app.
