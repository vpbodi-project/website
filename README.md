# vPBodi documentation website

A lightweight GitHub Pages website for the vPBodi organization. It uses
GitHub-inspired colors, a responsive layout, a documentation sidebar, an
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
main and runs an hourly refresh to retrieve changes from the organization README.
If your default branch is different, update the push filter in the workflow.
Branch and organization policies may require enabling or approving Pages.

## Content sources

The organization homepage README is fetched from the following configurable
source during deployment, based on the organization name used in the project:

```json
"readme": {
  "repository": "vpbodi-project/.github",
  "ref": "main",
  "path": "profile/README.md"
}
```

If it is unavailable (for example if the repository is private or uses another
branch), the site uses `content/README.md` and labels it as a local starter.
No private repository data is automatically requested. To use the local
README permanently, set `readme` to `null`.

The site includes draft starter documentation under `docs/`. These examples
are not an official protocol specification. Replace them with your actual
documentation as the project develops. Markdown files in nested folders are
also supported and automatically added to navigation. Set the preferred order
and display names in the `navigation` array of `site.json`.

If your docs live in a different public repository, configure:

```json
"external_docs": {
  "repository": "vpbodi-project/protocol",
  "ref": "main",
  "path": "docs"
}
```

This example repository name is illustrative; replace it with the real
repository. The workflow clones the source and renders the Markdown at build
time. Links between Markdown pages in the chosen docs folder are resolved to
the hosted site. Relative links to other files in a remote repository resolve
to GitHub or raw URLs. Local images and PDF files under `docs/` are copied to
the website. Raw HTML is limited to safe documentation markup; scripts,
iframes, embedded SVG and arbitrary styles from the source README are removed.

If the organization README already embeds your status PNG using a picture tag,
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
