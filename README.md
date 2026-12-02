# Roses and Candles - website

A fast, free-to-host website for **Roses and Candles** (trousseau packing, wedding gift packing, saree packaging, gift hampers).

- **Photos** are never listed in code. Drop them into a folder and they appear on the site.
- **Text, phone numbers, services** live in one file: [`site.json`](site.json).
- **Nothing to install** beyond Python 3.8+ (already on most computers). No database, no logins, no monthly bill.

## Live preview and browser-only updates

**View the website:** <https://roses-and-candles.pages.dev>

The site is hosted on Cloudflare Pages. You can review it while the business details and photos are still placeholders. Calls and WhatsApp enquiries will not reach the business until real numbers are added. A custom domain can be connected later.

**No local setup is needed to edit it:**

1. Sign in to your own GitHub account. The repository owner must first invite you through **Settings > Collaborators > Add people**; accept the invitation to get editing access.
2. **Update text/contact details:** [open the online editor for site.json](https://github.com/lakshaysharma14/roses-and-candles/edit/main/site.json), change the text inside the quotes, keep the quotes/commas/brackets intact, and choose **Commit changes** to `main`.
3. **Update photos:** [open the images folders on GitHub](https://github.com/lakshaysharma14/roses-and-candles/tree/main/images), choose the matching folder from section 2 below, then **Add file > Upload files > Commit changes** to `main`. Photos are discovered automatically; do not list them in `site.json`. Compress them before uploading.
4. Cloudflare automatically rebuilds after each commit. Allow a few minutes, then refresh the live website. There is no separate Publish button. If a build fails (for example, because a comma was removed), the last successful website stays live; check the project's **Deployments** tab in Cloudflare for the error.

The site and repository are public. Do not put passwords, private customer information or secret API tokens in them. When a custom domain is connected, update `siteUrl` in `site.json`; keep `basePath` empty for Cloudflare Pages.

---

## 1. See the site on your computer

```bash
python3 build.py --serve
```

Open <http://127.0.0.1:8123>. The site rebuilds by itself whenever you add a photo or edit `site.json` - just reload the browser tab. Press `Ctrl+C` to stop.

To build the final files only: `python3 build.py` (output goes to the `dist/` folder).

---

## 2. Changing photos (the everyday job)

All photos live under [`images/`](images). Each folder feeds one part of the site:

| Folder | Where the photos appear |
| --- | --- |
| `images/hero/` | Big slideshow at the top of the home page (wide / landscape photos work best) |
| `images/about/` | The two photos beside "Who we are" and on the About page |
| `images/services/trousseau-packing/` | Trousseau Packing gallery |
| `images/services/wedding-gift-packing/` | Wedding Gift Packing gallery |
| `images/services/saree-packaging/` | Saree Packaging gallery |
| `images/services/gift-hampers/` | Gift Hampers gallery |
| `images/brand/` | Optional `logo.png` (or .svg/.webp) and `og.jpg` (picture shown when the link is shared on WhatsApp) |

**Add** a photo: copy it into the folder. **Remove** it: delete it. **Replace** it: overwrite it with the same name. That is all - no code, no list to update.

Handy rules:

- **Order** - photos are sorted by file name. Name them `01-red-tray.jpg`, `02-gold-box.jpg` to control the order. The number is not shown on the site.
- **Caption / alt text** - taken from the file name (`red-silk-tray.jpg` becomes "Red silk tray"). Camera names like `IMG_2041.jpg` get a generic caption, so rename for the best result (also better for Google).
- **Service card picture** - the first photo of a service is used. To choose a different one, add a photo named `cover.jpg` to that folder (it is then used only as the cover, not repeated in the gallery).
- **Hide a photo without deleting it** - start the file name with `_` (for example `_draft.jpg`). It will not be published.
- **File types** - jpg, jpeg, png, webp, avif, gif, svg.
- **Size** - phone photos are often 4-8 MB, which makes the site slow. Resize to about **1600 px wide** and under **500 KB** before adding (the build warns about anything over 600 KB). Free tools: <https://squoosh.app> or <https://tinypng.com>.
- **Empty folder** - the site shows a pretty "Your photo here" tile, so nothing looks broken while you collect photos.

After changing photos, [publish](#4-publish-it-free) (section 4).

---

## 3. Changing text, phone, address, services

Open [`site.json`](site.json) in any text editor (Notepad, VS Code). Keep the quotes and commas as they are.

Things you must fill in before launch (the build prints a "Before you launch" list until they are done):

- `contact.people` - name and phone number(s)
- `contact.whatsapp` - number used by the WhatsApp buttons (with country code, e.g. `+91 98765 43210`)
- `contact.address` - shown in the footer, on the Contact page, and as a Google Map
- `siteUrl` - the final web address, e.g. `https://www.rosesandcandles.in` (needed for Google / sharing previews)

Other useful settings:

- `contact.email`, `contact.hours`, `social` (Instagram / Facebook / YouTube links, blank = hidden)
- `theme.primary` / `theme.accent` - change the colours of the whole site
- `hero`, `about`, `highlights`, `process` - the headlines and paragraphs
- `testimonials` - add real customer quotes (`{ "name": "...", "text": "..." }`). Empty = the section is hidden. Do not add made-up reviews.
- `googleReviewsUrl` - adds a "See our Google reviews" button

**Add a new service** (for example "Return Gifts"): copy one block inside `"services"`, give it a new unique `slug` (lowercase, dashes), and edit the text. Run `python3 build.py` - it creates `images/services/<slug>/` for you. Drop photos in. It appears in the menu, home page, footer and sitemap automatically.

**Remove a service**: delete its block from `site.json`.

---

## 4. Publish it (free)

### Recommended: Cloudflare Pages (free, very fast in India)

1. Create a free account at <https://pages.cloudflare.com> and a free GitHub account.
2. Put this folder in a new GitHub repository (GitHub Desktop or "Upload files" on github.com works - no command line needed).
3. Cloudflare Pages > **Create project** > connect the repository, then set:
   - **Build command:** `python3 build.py`
   - **Build output directory:** `dist`
   - If the build complains about the Python version, add the environment variable `PYTHON_VERSION` = `3.11`.
4. Every time a change is saved to GitHub (including adding photos through the GitHub website: *Add file > Upload files* inside the right `images/...` folder), the site rebuilds and goes live in about a minute.

No GitHub? You can also run `python3 build.py` and drag the `dist/` folder onto <https://app.netlify.com/drop> or the Cloudflare Pages "Upload assets" option. Do this again after each change.

### Alternative: GitHub Pages

A manual-only alternative workflow is included at [`.github/workflows/pages.yml`](.github/workflows/pages.yml). It is not used for the live Cloudflare site. If switching to GitHub Pages, enable *Settings > Pages > Source: GitHub Actions*, then use **Actions > GitHub Pages (manual alternative) > Run workflow** to publish updates. If you do not use a custom domain, set `"basePath": "/<repo-name>"` in `site.json`.

### Contact form

The form works immediately: it opens WhatsApp with the customer's message filled in. To also receive enquiries **by email** (free plan available):

1. Go to <https://web3forms.com>, enter the business email, and copy the access key they send.
2. Paste it into `form.web3formsAccessKey` in `site.json`.

The key is designed to be public, so it is safe in the website.

---

## 5. Cost

| Item | Cost |
| --- | --- |
| Hosting (Cloudflare Pages / GitHub Pages) | **Free** |
| SSL certificate (https) | **Free** |
| Contact form (Web3Forms) | **Free** |
| Google Maps embed, fonts | **Free** |
| Own domain such as `rosesandcandles.in` (optional but recommended) | about Rs 500-800 per year |

Without a domain the site is still live on a free address such as `roses-and-candles.pages.dev`. When you buy a domain, connect it in Cloudflare Pages > *Custom domains*, then update `siteUrl` in `site.json`.

---

## 6. Before you launch - checklist

- [ ] Real phone / WhatsApp number and address in `site.json`
- [ ] `siteUrl` set to the final web address
- [ ] Photos added to `hero/`, `about/` and each service folder (compressed)
- [ ] `logo` (optional) in `images/brand/`
- [ ] Web3Forms key added (optional) and a test enquiry sent
- [ ] Open the live site on a phone and tap each button (call, WhatsApp, menu)
- [ ] Submit `https://your-site/sitemap.xml` in [Google Search Console](https://search.google.com/search-console)
- [ ] Create / claim the free [Google Business Profile](https://business.google.com) so the shop shows on Google Maps

---

## 7. How it is built (for the curious)

| Path | Purpose |
| --- | --- |
| `site.json` | All editable text and settings |
| `images/` | All photos (auto-discovered) |
| `build.py` | Reads the two above, writes the finished site to `dist/` (Python standard library only) |
| `static/` | CSS, JavaScript and favicon |
| `dist/` | Generated output - do not edit, it is rebuilt every time |

Pages created: Home, About, Contact, one page per service, a 404 page, `sitemap.xml`, `robots.txt`, and caching headers for Cloudflare. The site also includes a lightbox photo viewer, a floating WhatsApp button, mobile menu, search-friendly titles / descriptions and structured data for Google.
