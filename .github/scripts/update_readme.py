#!/usr/bin/env python3
"""Regenerate the AUTO-STATS section of README.md from live data.

Sources: GitHub REST API (public repo count, merged PRs, recent repos)
and the portfolio blog index (latest posts). Fails without touching
README.md if any source cannot be fetched, so a bad run never
publishes stale or half-written stats.
"""
import html
import json
import os
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path

USER = "shubhranillayek"
BLOG_INDEX = "https://shubhranillayek.github.io/blog/"
README = Path(__file__).resolve().parents[2] / "README.md"
START = "<!-- AUTO-STATS:START -->"
END = "<!-- AUTO-STATS:END -->"
EXCLUDED_REPOS = {"krishna-home"}  # private project, never list publicly


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"{USER}-profile-readme"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def fetch_json(url):
    return json.loads(fetch(url))


def build_section():
    user = fetch_json(f"https://api.github.com/users/{USER}")
    public_repos = user["public_repos"]

    prs = fetch_json(
        "https://api.github.com/search/issues"
        f"?q=author%3A{USER}+type%3Apr+is%3Amerged&per_page=100"
    )
    merged = prs["total_count"]
    repo_counts = Counter(
        item["repository_url"].split("/repos/")[1].split("/")[1]
        for item in prs["items"]
    )
    pr_repos = ", ".join(
        name for name, _ in sorted(repo_counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    )

    repos = fetch_json(
        f"https://api.github.com/users/{USER}/repos?per_page=100&sort=pushed"
    )
    recent = [
        r for r in repos
        if not r["fork"] and r["name"] not in (USER, f"{USER}.github.io")
        and r["name"].lower() not in EXCLUDED_REPOS
    ][:5]

    blog_html = fetch(BLOG_INDEX)
    posts, seen = [], set()
    for url, title in re.findall(
        r'<a[^>]+href="(https://shubhranillayek\.github\.io/blog/[^"/]+/)"[^>]*>([^<]+)</a>',
        blog_html,
    ):
        title = html.unescape(title).strip()
        if url in seen or title.lower().startswith("read "):
            continue
        seen.add(url)
        posts.append((title, url))
    if not posts:
        raise RuntimeError("no blog posts parsed from blog index")

    lines = [
        f"- **{public_repos} public repositories** on GitHub",
        f"- **{merged} open-source pull requests merged** so far ({pr_repos})",
        "",
        "**Latest from the blog**",
        "",
    ]
    lines += [f"- [{title}]({url})" for title, url in posts[:3]]
    lines += ["", "**Recently updated projects**", ""]
    for r in recent:
        lang = f" · {r['language']}" if r.get("language") else ""
        lines.append(f"- [{r['name']}]({r['html_url']}){lang} · updated {r['pushed_at'][:10]}")
    return "\n".join(lines)


def main():
    section = build_section()
    text = README.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(text):
        sys.exit(f"markers {START} / {END} not found in README.md")
    new_text = pattern.sub(f"{START}\n{section}\n{END}", text, count=1)
    if new_text == text:
        print("README already up to date")
        return
    README.write_text(new_text, encoding="utf-8")
    print("README AUTO-STATS section updated")


if __name__ == "__main__":
    main()
