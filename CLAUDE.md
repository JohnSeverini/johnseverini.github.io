# Working on this repository

This is the source of johnseverini.com, John Severini's academic website. GitHub Pages serves `docs/` from `main`, so a push to `main` is a release. `README.md` gives the routine and says what is where. Read it first.

## Rules

- **Nothing goes live without John's word.** Never push to `main`, or merge into it, unless John has said to. Local commits, branches and tags need no approval.
- **Routine updates go straight onto `main`.** John's routine is to edit the content file, run the build, then commit and push from VS Code. Do not add branches or pull requests to it. Use a branch only for a large change to the build, the templates or the design, or for work that will sit unfinished. When such a branch is done and John says so, merge it into `main` locally and push. John does not use pull requests.
- **`docs/` is build output.** Change `content/content.yaml`, `site/site.yaml`, a template or the stylesheet, then run `python site/build.py`. Never edit `docs/` by hand. The files listed under `keep` in `site/site.yaml` are the exception: the build leaves them alone.
- **Search ranking must not suffer.** Every address under `published_addresses` in `site/site.yaml` must keep working. Retire a page with a redirect, never by deleting it. Only `404.html` may carry `noindex`. Page titles match those of the earlier site on purpose. If the build reports a problem, fix its cause. Do not weaken the check.
- **Never point Quarto at `docs/`.** A full `quarto render` empties its output folder first. Quarto builds only the brownbag guide, into `_quarto_out/`.
- **The brownbag guide is linked from no page.** It stays reachable at its address and stays in the sitemap.
- **Facts come from `content/content.yaml`.** Do not write a publication, date, title or affiliation into a template. Do not add text in John's voice that he has not approved.
- **The CV and the site share the content file.** After a change that touches the CV, run `python cv/build_cv.py`, then `python site/build.py`.
- **Images.** `content/images/` holds only images the site uses. Each needs a credit and a known source. Do not add an image that is under copyright without the owner's permission.
- **Do not restyle.** The design was chosen deliberately. Change the look only when John asks, and check the result at a phone width and a desktop width.
- **Keep the repository small.** Add no binary file the site does not use, and say how much a change adds.
- **Private material stays out.** `_lab/` (design history, notes, the archive of images considered) and `brownbag/` (the guide's source) are ignored by git and must stay ignored.

## Before a commit that changes the site

1. `python site/build.py` passes its checks.
2. `git status` shows only what the change intends.
3. The changed pages have been looked at in a browser.

## Where the history is

`_lab/BRIEF.md`, on the machine where it exists, records the design decisions and the reasons for them. It is private and is not in the repository.
