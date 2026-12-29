# Kattis author numbers

The site is available at https://hairez.github.io/kattis-erdos/

Erdős numbers for problem authors on open.kattis.com. A static site: no build step, no server code, no outside requests.

## View it locally

    python3 -m http.server 8000

Then open http://localhost:8000. Opening index.html directly does not work, because browsers block it from reading the data file.

## Publish it

Upload every file in this folder, keeping `vendor/` as it is.

- GitHub Pages: push the files to a repository, then Settings > Pages > Deploy from a branch > main, / (root).
- Any other static host: upload the folder as it is.

## Update the data

    python3 kattis_authors.py --contact you@example.com

Delete the `kattis-cache` folder first to pick up new problems. The script replaces `kattis-authors.json`, adds contests (which enables "Linked by: Same contest") and the country on each author's Kattis profile (which turns their dot into a flag) and does not set a default centre. To choose one, add `"center": "Harry Zhang"` at the top level of the JSON; otherwise the page starts with the person who has the lowest average distance.

## Files

- index.html: the page
- kattis-authors.json: the data
- kattis_authors.py: the script that collects it
- kattis-cache/index.tsv: the URL and fetch time (UTC) of every open.kattis.com page the data was built from; the pages themselves are not included
- vendor/: d3, the Ubuntu font and the flags ([circle-flags](https://github.com/HatScripts/circle-flags)), with their licences

Unofficial, not made by or affiliated with Kattis.
