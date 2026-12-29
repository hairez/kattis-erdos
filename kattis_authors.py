#!/usr/bin/env python3
"""Collect who authored which problem for which contest on open.kattis.com, for the co-author graph.

    python3 kattis_authors.py --contact you@example.com

Follows the Kattis terms on automated access: identifies itself with a contact
address, obeys robots.txt and waits between requests. Needs no login and no
packages. Pages are cached, so an interrupted run continues where it stopped;
kattis-cache/index.tsv lists the URL and fetch time of each one.
Writes kattis-authors.json.
"""
import argparse
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from datetime import date, datetime, timezone
from pathlib import Path

AUTHOR = re.compile(r'<a\s[^>]*href="(/problem-authors/[^"/?]+)"[^>]*>(.*?)</a>', re.S)
PROBLEM = re.compile(r'<a\s[^>]*href="/problems/([^"/?]+)"[^>]*>(.*?)</a>', re.S)
SOURCE = re.compile(r'<a\s[^>]*href="(/problem-sources/[^"/?]+)"[^>]*>(.*?)</a>', re.S)
USER = re.compile(r'<a\s[^>]*href="(/users/[^"/?]+)"')
COUNTRY = re.compile(r'<a\s[^>]*href="/countries/([A-Z]{3})"[^>]*>(.*?)</a>', re.S)
PAGE_SIZE = 100


def text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", fragment)).split())


class Client:
    def __init__(self, base, contact, delay, cache):
        self.base, self.delay, self.cache = base, delay, cache
        self.agent = f"kattis-coauthor-graph/1.0 (contact: {contact})"
        cache.mkdir(exist_ok=True)
        self.last = 0.0
        self.robots = urllib.robotparser.RobotFileParser()
        self.robots.parse(self.download("/robots.txt").splitlines())

    def download(self, path, missing_ok=False):
        for attempt in range(5):
            time.sleep(max(0, self.last + self.delay - time.monotonic()))
            self.last = time.monotonic()
            request = urllib.request.Request(self.base + path, headers={"User-Agent": self.agent})
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    return response.read().decode("utf-8")
            except urllib.error.HTTPError as error:
                if error.code == 404 and missing_ok:
                    return ""
                if error.code != 429 and error.code < 500:
                    sys.exit(f"Kattis answered {error.code} for {path}. Stopping; "
                             "if it is 403, ask Kattis support for access.")
                retry = error.headers.get("Retry-After", "")
                wait = int(retry) if retry.isdigit() else 30 * 2 ** attempt
            except (urllib.error.URLError, TimeoutError):
                wait = 10 * 2 ** attempt
            print(f"  waiting {wait}s before retrying {path}", file=sys.stderr)
            time.sleep(wait)
        sys.exit(f"Gave up on {path}. Run again later to continue.")

    def get(self, path, missing_ok=False):
        file = self.cache / (hashlib.sha1(path.encode()).hexdigest() + ".html")
        if file.exists():
            return file.read_text("utf-8")
        if not self.robots.can_fetch(self.agent, self.base + path):
            sys.exit(f"robots.txt does not allow {path}. Stopping.")
        body = self.download(path, missing_ok)
        file.write_text(body, "utf-8")
        index = self.cache / "index.tsv"
        if not index.exists():
            index.write_text("fetched_utc\turl\tfile\n", "utf-8")
        fetched = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with index.open("a", encoding="utf-8") as out:
            out.write(f"{fetched}\t{self.base}{path}\t{file.name}\n")
        return body

    def rows(self, path, pattern):
        """Every link matching pattern over all pages of a table, in order."""
        found, page = {}, 1
        while True:
            body = self.get(path if page == 1 else f"{path}?page={page}")
            links = {key: text(label) for key, label in pattern.findall(body)}
            new = [key for key in links if key not in found]
            found.update(links)
            if len(links) < PAGE_SIZE or not new:
                return found
            page += 1

    def country(self, path):
        """(code, name) of the country on an author's Kattis profile, or None."""
        user = USER.search(self.get(path))
        if not user:
            return None
        profile = self.get(user[1], missing_ok=True)
        return next(((code, text(name)) for code, name in COUNTRY.findall(profile) if text(name)), None)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--contact", required=True, help="your email, sent in the User-Agent")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    parser.add_argument("--out", type=Path, default=Path("kattis-authors.json"))
    parser.add_argument("--cache", type=Path, default=Path("kattis-cache"))
    parser.add_argument("--base", default="https://open.kattis.com")
    args = parser.parse_args()

    client = Client(args.base, args.contact, args.delay, args.cache)
    listing = client.rows("/problem-authors", AUTHOR)
    if not listing:
        sys.exit("Found no authors; the page layout may have changed.")
    print(f"{len(listing)} authors, at least {len(listing) * args.delay / 60:.0f} minutes")

    authors, problems, countries = [], {}, {}
    for i, (path, name) in enumerate(listing.items(), 1):
        found = client.rows(path, PROBLEM)
        problems.update(found)
        author = {"name": name, "problems": sorted(found)}
        country = client.country(path)
        if country:
            author["country"] = country[0]
            countries[country[0]] = country[1]
        authors.append(author)
        if i % 25 == 0 or i == len(listing):
            print(f"  {i}/{len(listing)}  {name}", flush=True)

    data = {"fetched": date.today().isoformat(), "authors": authors, "problems": problems,
            "countries": countries}
    args.out.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    print(f"Wrote {args.out}: {len(authors)} authors, {len(problems)} problems")

    contests, sources = client.rows("/problem-sources", SOURCE), {}
    print(f"{len(contests)} contests, about {len(contests) * args.delay / 60:.0f} minutes")
    for i, (path, name) in enumerate(contests.items(), 1):
        sources[name] = sorted(client.rows(path, PROBLEM))
        if i % 25 == 0 or i == len(contests):
            print(f"  {i}/{len(contests)}  {name}", flush=True)
    data["sources"] = sources
    args.out.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    print(f"Wrote {args.out} again, now with {len(sources)} contests. Done.")


if __name__ == "__main__":
    main()
