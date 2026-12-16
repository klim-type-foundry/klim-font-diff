# Renamed from hinting-diff

hinting-diff was renamed to klim-font-diff in version 0.6.0, so it can compare
more than hinting. To move to it:

- Install `klim-font-diff` instead of `hinting-diff`.
- Run `klim-font-diff hinting` instead of `hinting-diff`, with the same
  arguments. The `hinting-diff` command still works for now, with a warning.
- Import `klim_font_diff` instead of `hinting_diff`, with the same functions.
- The page's UI files are now `klim-font-diff-ui.css` and `klim-font-diff-ui.js`,
  and the script's functions are on `window.KlimFontDiffUI`. They're still on
  `window.HintingDiffUI` too, for now.
- The default output folder is now `klim-font-diff`.
- Call the reusable workflow at `klim-type-foundry/klim-font-diff` instead of
  `klim-type-foundry/hinting-diff`.

The last release of `hinting-diff` only installs `klim-font-diff`, and its
`hinting_diff` module imports `klim_font_diff`, so projects that haven't moved
yet keep working.
