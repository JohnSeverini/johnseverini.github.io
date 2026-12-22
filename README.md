# johnseverini.com

The source of [johnseverini.com](https://johnseverini.com). GitHub Pages serves the `docs/` folder of the `main` branch.

## Changing the site

1. Edit `content/content.yaml`. It holds everything the pages say.
2. Run `python site/build.py`. It builds the pages, checks them, and updates `docs/`.
3. Open `docs/index.html` in a browser to look at the result.
4. Commit and push. The push puts the change online.

If a check fails, the build says what is wrong in plain words and leaves `docs/` alone. `python site/build.py --check` builds and checks without touching `docs/`.

## Changing the CV

1. Edit `content/content.yaml`. The website and the PDF share it.
2. Run `python cv/build_cv.py`, then `python site/build.py`.
3. Commit and push.

The first command compiles the PDF with LaTeX and writes the date into its title. The second puts the PDF on the site and updates the date on the CV page. The PDF's address stays the same from one version to the next.

## What is where

| Folder or file | What it holds |
| --- | --- |
| `content/content.yaml` | The text and facts: homepage text, publications, CV entries, profiles, image credits |
| `content/images/`, `content/fonts/` | The images and fonts the site uses |
| `content/files/cv.pdf` | The PDF CV, written by the CV build |
| `site/site.yaml` | Settings: page titles and descriptions, banners, redirects, files to keep |
| `site/templates/`, `site/static/site.css` | How the pages are laid out and styled |
| `site/build.py` | The site build |
| `cv/` | The CV build and its LaTeX template |
| `docs/` | The published site. The build writes it. Do not edit it by hand |
| `_quarto.yml`, `styles.css`, `images/` | Settings for the one page still built with Quarto (see below) |

## Images

`content/images/` holds only images the site uses. To use a new one, put the file there, name it in `content.yaml` or `site.yaml`, and add its credit to the `images` list at the end of `content.yaml`. The build names any file that no page uses. Remove such files.

## Removing or renaming a page

Every address the site has published is listed under `published_addresses` in `site/site.yaml`. The build stops if one of them would lead nowhere. To retire a page, add a redirect for it under `redirects` in the same file. A redirect can carry a `remove_after` date. After that date the build drops the redirect and no longer requires the address.

## The Quarto guide

`docs/brownbag/` is a guide built with Quarto. Its source is the folder `brownbag/`, which is not in this repository. The site build never changes the guide or the files it loads. They are listed under `keep` in `site/site.yaml`.

To update the guide:

1. Run `quarto render`. The output goes to `_quarto_out/`, never to `docs/`.
2. Copy `_quarto_out/brownbag/`, `_quarto_out/site_libs/`, `_quarto_out/styles.css` and `_quarto_out/search.json` over the same names in `docs/`.
3. If a page of the site links to the guide, list it under `sitemap_extra` in `site/site.yaml`, with its date.
4. Run `python site/build.py`. It checks that the guide finds every file it loads.

## Setup

`pip install -r requirements.txt` installs what the builds need. The CV build also needs LaTeX with `pdflatex`, such as MiKTeX or TeX Live.

## The earlier site

The tag `old-site` marks the last commit of the Quarto site that this one replaced in December 2026.
