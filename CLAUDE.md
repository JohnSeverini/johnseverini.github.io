# Working on this repository

The source of johnseverini.com. GitHub Pages serves `docs/` from `main`, so a push to `main` is a release. Read `README.md` first: it gives the routine and says what is where.

## Rules

- **A push to `main` needs the owner's approval each time.** Local commits, branches and tags do not. Routine updates go straight onto `main`, without branches or pull requests. Use a branch for a large change, and merge it locally when it is approved.
- **`docs/` is build output.** Change `content/content.yaml`, `site/site.yaml`, a template or the stylesheet, then run `python site/build.py`. The build leaves the files listed under `keep` in `site/site.yaml` alone.
- **Published addresses keep working.** They are listed under `published_addresses` in `site/site.yaml`. Retire a page with a redirect. Only `404.html` may carry `noindex`. If the build reports a problem, fix its cause and leave the check in place.
- **Never point Quarto at `docs/`.** A full `quarto render` empties its output folder first. Quarto builds only the guide in `docs/brownbag/`, into `_quarto_out/`.
- **Facts come from `content/content.yaml`.** Do not write a publication, date, title or affiliation into a template. New or changed wording on the site needs approval.
- **The CV and the site share the content file.** After a change that touches the CV, run `python cv/build_cv.py`, then `python site/build.py`.
- **Images.** `content/images/` holds only images the site uses, each with a credit and a known source, and free to use or cleared.
- **Design changes need approval.** Check them at a phone width and a desktop width.
- **Keep the repository small.** Add no binary file the site does not use.
- **`_lab/` and `brownbag/` hold working files** and stay ignored by git. `_lab/BRIEF.md`, where it exists, records earlier decisions.
- **Spelling is American.**

## Before a commit that changes the site

1. `python site/build.py` passes its checks.
2. `git status` shows only what the change intends.
3. The changed pages have been looked at in a browser.
