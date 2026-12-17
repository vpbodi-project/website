# vPBodi documentation website

A lightweight GitHub Pages website for the vPBodi organization. It uses
GitHub-inspired blue accents, a README-driven landing page, a responsive documentation sidebar, an
on-page outline, a theme switcher and local full-text document search.

The generated site serves ordinary static HTML, CSS and JavaScript. No server,
API token or hosted database is required.

## Deploy

1. Create a public repository named `vpbodi-project.github.io` in your
   `vpbodi-project` organization. This gives you a root URL at
   `https://vpbodi-project.github.io/`. Alternatively use a public repository
   called `website` and host the project at
   `https://vpbodi-project.github.io/website/`.
2. Extract the archive into the repository root and commit/push the source
   files (including `.github/workflows/pages.yml`) to `main`.
3. On the repository go to **Settings → Pages → Build and deployment → Source**
   and select **GitHub Actions**.
4. Under **Actions → Deploy documentation**, start a manual workflow if
   necessary. The deployment job will show the actual website URL.

The workflow uses the GitHub Pages deployment artifact, rebuilds on pushes to
main and runs an hourly refresh to retrieve changes from the project README and documentation.
If your default branch is different, update the push filter in the workflow.
Branch and organization policies may require enabling or approving Pages.

## Content sources

The landing page renders the README itself: its opening blocks form the large
intro, remaining sections appear directly on the page, without a README card
or duplicate headline. The source defaults to the project repository:

```json
"readme": {
  "repository": "vpbodi-project/vpbodi",
  "ref": "main",
  "path": "README.md"
},
"external_docs": {
  "repository": "vpbodi-project/vpbodi",
  "ref": "main",
  "path": "docs"
}
```

Replace the repository, ref or paths if yours differ. The website clones each
unique public repository/branch once per deployment, so both contents come
from the same revision when configured identically. File and folder lookups
tolerate a unique case-insensitive match. Links within the selected docs are
rewritten to the website when possible. The `navigation` array determines the
preferred ordering; other Markdown files are automatically listed.

If a configured repository cannot be cloned, deployment fails rather than
overwriting the last deploy. If the repository succeeds but its README is
missing, a clearly labeled local starter is used. If the docs directory is
missing or empty, a documentation availability page is generated rather than
failing or silently substituting draft docs.

For offline preview, or to host your own content directly in this repository,
set the remote source fields to `null` and maintain `content/README.md` and
`docs/`. Their included contents are non-normative starter drafts.

Markdown files are rendered with Pandoc. Raw HTML is limited to safe
documentation markup; scripts, iframes, embedded SVG and arbitrary styles
from source content are removed. Assets in public remote repositories are
linked to raw URLs; supported local images and PDFs under docs are copied.

If the project README already embeds your status PNG using a picture tag,
that markup is supported. Image URLs must be publicly accessible. The build
does not invent progress data or automatically generate a status image.

## Local development

Install Python 3.10+ and [Pandoc](https://pandoc.org/installing.html), then:

```bash
python -m pip install -r requirements.txt
python scripts/build.py
python -m http.server 8000 --directory _site
```

Browse to `http://localhost:8000`. Use `python scripts/build.py --sync` to
also fetch the configured public GitHub sources.

The archive contains a prebuilt offline preview in `_site/`. Open
`_site/index.html` to view it directly; search requires an HTTP server.
The build workflow publishes only the generated `_site/` directory, not the
source code. The folder is ignored by Git because it is regenerated.

## Customize

- `site.json`: site name, description, links, README source and docs navigation
- `assets/style.css`: colors and responsive layout
- `assets/site.js`: theme switcher, mobile navigation, search
- `content/README.md`, `docs/`: local content

## License

The starter website source is licensed under Apache License 2.0. Any
documentation fetched from other repositories retains its own original license.
