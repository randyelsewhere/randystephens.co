# randystephens.co

The source of randystephens.co: a small static site, built with Python and hosted on Cloudflare Workers.
How changes flow (branch, preview, approval, merge) is in `CLAUDE.md` and the site operations guide.

## Folders

- `content/`: every page's words, as Markdown.
- `images/`: photos, profile image and favicon.
- `src/assets/`: styles, the small script, and self-hosted fonts (Newsreader and Inter, SIL Open Font License).
- `src/root/`: `_headers` (security and caching), `_redirects`, `robots.txt`.
- `build.py`: turns all of the above into `dist/` (not committed; Cloudflare builds it).
- `scripts/check_site.py`: the automated check that runs on every pull request.

## Build and check locally

```
pip install -r requirements.txt
python3 build.py
python3 scripts/check_site.py
```

## Cloudflare (Workers Builds)

- Production branch: `main`
- Build command: `pip install -r requirements.txt && python3 build.py`
- Deploy command: `npx wrangler deploy` (the default)
- Builds for non-production branches: on (gives every PR a preview link)

## Contact form

The form posts to Web3Forms, which emails each message. Paste the access key into `FORM_ACCESS_KEY` at the top of `build.py`.
Until then the form says it isn't connected yet instead of sending.

## Redirects

The old Squarespace address with a typo, `/perspectives/nobody-cnobody-cnobody-canceled-the-culture-they-just-stopped-protecting-it`, redirects to `/perspectives/nobody-canceled-the-culture`. `/cart` redirects to the home page.
