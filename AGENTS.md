# trent.me

GitHub Pages serves `docs/` from `tpn/website` on `main`. Edit the Quarto
sources and commit the corresponding rendered files.

## Keep llms.txt current

- Put new posts in `posts/<slug>/index.qmd` with a title, date and a short,
  specific description. Use the same layout for `articles/` and `decks/`.
- After adding, editing, moving or removing a page, render the site or
  render the changed sources, section index and homepage in order. A
  single-page render can leave the listing stale. For a post named
  `my-new-post`, run

  ```sh
  quarto render posts/my-new-post/index.qmd
  quarto render posts/index.qmd
  quarto render index.qmd
  ```

- `post-render.sh` runs `python3 scripts/llms.py`. It builds
  [docs/llms.txt](docs/llms.txt) from the section lists in `docs/listings.json`
  and the rendered titles and descriptions. Edit the introduction and
  project links in [scripts/llms.py](scripts/llms.py). Keep drafts, previews
  and redirect aliases out of the index.
- Before committing, run `python3 scripts/llms.py --check`,
  `node tests/site-analytics.mjs` and `git diff --check`. Confirm each new
  public URL appears once. Include the updated `docs/llms.txt` with the
  rendered changes and verify [the live index](https://trent.me/llms.txt)
  after publishing.
