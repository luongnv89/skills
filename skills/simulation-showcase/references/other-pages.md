# Other pages

Everything that is not the simulation. Each page answers one question a visitor has after watching.

Contents: [Which pages](#which-pages) · [Facts](#facts) · [How it works](#how-it-works) · [Docs](#docs) · [Changelog](#changelog) · [Contact](#contact) · [Privacy and terms](#privacy-and-terms) · [Convert an existing site](#convert-an-existing-site)

## Which pages

| Page | File | Build it when | Link |
|---|---|---|---|
| How it works | `how-it-works.html` | Always | Header |
| Docs | `docs.html` | The visitor has a step to do outside the product's own screens: install, key, configuration | Header |
| Changelog | `changelog.html` | The project has releases, tags or a history file, or the user asks | Header |
| Contact | `contact.html` | A source gives a way to reach the maker. None found: skip the page and name the gap first on the report's `Decision` line | Header |
| Privacy | `privacy.html` | Always | Footer |
| Terms | `terms.html` | The product has accounts, paid plans or a trial | Footer |
| Pricing, FAQ, About | `<name>.html` | A source has the content, or the user asks | Header when it helps to decide, else footer |

Record each page as built or skipped, with the reason. If the user names the pages they want, build those and link only those. A long set of docs that already has a home elsewhere gets a link, not a copy.

Start each page from `assets/page.html`. Copy the header and footer from `index.html` unchanged, and put `aria-current="page"` on the page's own link.

## Facts

Take every command, flag, version, date, price and data practice from the project, its documents or the user. For a missing one write `<mark>[proof needed: refund period]</mark>` in its place and count it in the report. Never derive an install command from a package name, and never fill a gap with a typical value.

## How it works

The explanation the home page leaves out, in this order. Drop a part that has no source.

1. What happened in the simulation, beat by beat: the cause of the problem, and what the product changed.
2. What the product touches: files, accounts, network, permissions, and how to undo it.
3. What it does not do, and when to use something else.
4. Questions, when a source has them (an `id="faq"` section). Each answer starts with the answer.

Say here how the simulation was made: real run or documentation, what was shortened, what stood in for outside services.

## Docs

From nothing to the first working result: requirements, install, configure, first run with its expected output, commands or settings, troubleshooting, uninstall. Take flags from the argument definitions in the source, not only from the README. List only failures the project documents. The install command is the same as on the home page, letter for letter.

## Changelog

Newest first, each release with version and date, grouped as New, Improved, Fixed, Action needed. One plain sentence per item, about what the user can now do. No commit hashes, issue numbers or author handles. Show the five latest and link the rest.

## Contact

One line for each way to reach the maker, with what it is for: bugs, questions, security, sales. Use only channels a source gives: the issue tracker from `git remote get-url origin`, a security policy, an address the README prints. An email found only in git history or a package manifest is not published contact data: ask before using it. Add no form, because a static page has nowhere to send it.

## Privacy and terms

Drafts for the user to have reviewed; say so in the report, and open the file with `<!-- Draft: have this reviewed before publishing. -->`.

- **Privacy** covers the site and the product: what is collected, why, who receives it, how long it is kept, how to ask for deletion. Search the source for analytics packages and outbound calls first. Finding none is not proof: write a marker, not "collects nothing", unless the user confirms it.
- The site runs a script that plays the simulation and stores nothing. Check the finished pages for fonts, images or scripts from another host before you write that the site contacts nobody.
- **Terms** state only what a source supports: accounts, price, renewal, cancellation, liability, governing law.
- Claim no compliance (GDPR, HIPAA, SOC 2) that the user did not state.

## Convert an existing site

1. Run the *Repo Sync* in `SKILL.md`, then list every section on the current home page with its destination, before you change a file:

   ```text
   Section on home  | Goes to                  | Note
   Hero             | dropped                  | replaced by the simulation headline
   Features         | how-it-works.html        | merged with part 1
   FAQ              | how-it-works.html#faq    | anchor kept
   Testimonials     | about.html               | new page
   ```

   Move text; do not rewrite it. `dropped` is only for text the simulation or another page already says. Show the user each dropped section.
2. Keep the site's own header, footer, styles and build system. Add the simulation's markup, player and the needed parts of `showcase.css` to them. In a framework or template site, edit the source, not the built output, and run both checks on the built output. The browser check opens files from disk: when the build links its assets from the site root (`/assets/…`), build a copy with relative asset paths for it, or report it untested. `showcase.css` sets styles for `body`, headings and tables; when the site has its own, copy only the home page rules.
3. Search the whole project, not only the site, for links to moved anchors: `grep -rn 'index.html#\|href="#\|/#' <site> README.md docs`. Point each one at its new page. A link from another website to an old home page anchor still opens the home page; list those anchors in the report.
4. Search for sentences the change made false. A script now runs on the home page, so "this site uses no JavaScript" in a privacy page is wrong. So is "see the features below".
5. Check the Content-Security-Policy, in a `<meta>` tag, a `_headers` file or the server configuration: the player needs `script-src 'self'`, and it sets a style from the script, which needs no extra permission.
6. Keep the page title, canonical link, social tags, structured data and favicon. Update the description to the story. Update the sitemap when there is one.
