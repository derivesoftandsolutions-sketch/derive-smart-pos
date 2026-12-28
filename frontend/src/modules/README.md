# Feature modules

One folder per feature, built one at a time (see `docs/ROADMAP.md`). A module folder holds everything that feature needs on the
screen side, so it can be developed, tested and removed on its own:

```
modules/<name>/
  api.ts          calls to /api/<name>/ (uses lib/api.ts)
  types.ts        the shapes the backend returns
  components/     forms, tables and dialogs of this feature only
```

The route files under `app/` stay thin: they import from `modules/<name>` and place the pieces on the page.
Shared pieces used by several modules go in `components/shared` (never copy them into a module). Buttons, inputs, tables and
dialogs come only from `components/ui` (shadcn). Animation comes only from `lib/motion.ts`.
The matching backend module is `backend/modules/<name>/`.
