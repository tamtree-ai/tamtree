# Tamtree Enterprise Edition

Proprietary. See `LICENSE`. Nothing here is covered by the licence of the rest of this repository.

This folder is laid out as the repository it will become. Moving it out must be a file move with no code change on
either side, so these rules hold on every commit:

1. The core never imports, names or depends on anything here.
2. Code here imports the core only through `tamtree_kernel`, `tamtree_plugin_sdk` and `tamtree_server.ext`
   (Python), and `@tamtree/frontend/ext` and `@tamtree/client` (TypeScript). `server/.importlinter` and
   `editor/eslint.config.js` enforce it.
3. Tables created here are owned here, with their own migrations and version table. No migration here alters a
   core table.
4. A commit touches this folder or the rest of the repository, never both.
5. Every source file starts with the proprietary header.

`make ee-check` from the repository root runs the gates. `make community-check` proves the product builds and
passes with this folder deleted.

```
server/    Python package `tamtree_ee`
editor/    `@tamtree/ee-editor`, the screens added to the editor
```
