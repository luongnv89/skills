# Framework-Specific SEO Configuration

The samples use `https://example.com`, placeholder titles and `screens/dashboard.png` as stand-ins. In real code, use the site origin, the title the approved plan names, and the real screenshot the plan names for `og:image` as an absolute URL with its alt text (`references/hooked-titles-and-media.md`); leave the image lines out when the plan has none.

## Next.js

### Metadata API (App Router)
```tsx
// app/layout.tsx
export const metadata = {
  metadataBase: new URL('https://example.com'), // makes relative image paths absolute
  title: { default: 'Site Name', template: '%s | Site Name' },
  description: 'Site description',
  openGraph: {
    title: 'Site Name',
    description: 'Site description',
    url: 'https://example.com',
    siteName: 'Site Name',
    images: [{ url: '/screens/dashboard.png', width: 1200, height: 630, alt: 'What the screenshot shows' }],
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Site Name',
    description: 'Site description',
    images: [{ url: '/screens/dashboard.png', alt: 'What the screenshot shows' }],
  },
  robots: { index: true, follow: true },
  alternates: { canonical: 'https://example.com' },
};
```

### next-sitemap
```js
// next-sitemap.config.js
module.exports = {
  siteUrl: 'https://example.com',
  generateRobotsTxt: true,
  robotsTxtOptions: {
    additionalSitemaps: ['https://example.com/server-sitemap.xml'],
  },
};
```

### Key files
- `public/robots.txt` or generated via next-sitemap
- `app/sitemap.ts` for dynamic sitemap
- `app/robots.ts` for dynamic robots.txt
- `public/llms.txt` only if the user chose it (optional; Google Search does not use it)

## Nuxt

### SEO Configuration
```ts
// nuxt.config.ts
export default defineNuxtConfig({
  app: {
    head: {
      charset: 'utf-8',
      viewport: 'width=device-width, initial-scale=1',
      title: 'Site Name',
      meta: [
        { name: 'description', content: 'Site description' },
        { property: 'og:title', content: 'Site Name' },
        { property: 'og:description', content: 'Site description' },
        { property: 'og:image', content: 'https://example.com/screens/dashboard.png' },
        { property: 'og:image:alt', content: 'What the screenshot shows' },
      ],
    },
  },
  modules: ['nuxt-simple-sitemap', '@nuxtjs/robots'],
  sitemap: { siteUrl: 'https://example.com' },
});
```

### Per-page SEO
```vue
<script setup>
useSeoMeta({
  title: 'Page Title',
  ogTitle: 'Page Title',
  description: 'Page description',
  ogDescription: 'Page description',
  ogImage: {
    url: 'https://example.com/screens/dashboard.png',
    alt: 'What the screenshot shows',
  },
})
</script>
```

## Astro

### Head component
```astro
---
// src/components/SEOHead.astro
const { title, description, image, imageAlt, canonical } = Astro.props;
// image (the screenshot's served path) and imageAlt are passed together; with no alt, no image tag.
// Astro.site comes from `site` in astro.config.mjs (see Sitemap below); without it, new URL throws.
const imageUrl = image && imageAlt?.trim() && new URL(image, Astro.site).href;
---
<title>{title}</title>
<meta name="description" content={description} />
<link rel="canonical" href={canonical || Astro.url.href} />
<meta property="og:title" content={title} />
<meta property="og:description" content={description} />
{imageUrl && <meta property="og:image" content={imageUrl} />}
{imageUrl && <meta property="og:image:alt" content={imageAlt} />}
<meta property="og:url" content={canonical || Astro.url.href} />
<meta name="twitter:card" content="summary_large_image" />
```

### Sitemap
```js
// astro.config.mjs
import sitemap from '@astrojs/sitemap';
export default defineConfig({
  site: 'https://example.com',
  integrations: [sitemap()],
});
```

### Static files
Place `robots.txt` (and `llms.txt`, if the user chose it) in `public/` directory.

## Hugo

### Config
```toml
# hugo.toml
baseURL = "https://example.com"
title = "Site Name"

[params]
  description = "Site description"
  # No site-wide share image: each page with a real screenshot sets its own (front matter below).

[outputs]
  home = ["HTML", "RSS", "sitemap"]
```

### Page front matter
```yaml
---
title: Page Title
images: ["/screens/dashboard.png"]   # the embedded opengraph partial outputs it with absURL (baseURL must be the site origin)
image_alt: What the screenshot shows   # keep the key lowercase
---
```
Every page that sets `images`, or bundles a `feature`, `cover` or `thumbnail` image, also sets `image_alt`.

### Head template
```html
<!-- layouts/_partials/head.html (Hugo 0.146+; older versions call template "_internal/opengraph.html") -->
<title>{{ .Title }} | {{ .Site.Title }}</title>
<meta name="description" content="{{ .Description | default .Site.Params.description }}">
<link rel="canonical" href="{{ .Permalink }}">
{{ partial "opengraph.html" . }}
{{ with .Params.image_alt }}<meta property="og:image:alt" content="{{ . }}">{{ end }}
{{ partial "twitter_cards.html" . }}
{{ with .Params.image_alt }}<meta name="twitter:image:alt" content="{{ . }}">{{ end }}
{{ partial "schema.html" . }}
```

### Static files
Place `robots.txt`, `sitemap.xml` (and `llms.txt`, if the user chose it) in `static/` directory.

## SvelteKit

### Per-page SEO
```svelte
<svelte:head>
  <title>{title}</title>
  <meta name="description" content={description} />
  <meta property="og:title" content={title} />
  <meta property="og:description" content={description} />
  <link rel="canonical" href={url} />
</svelte:head>
```

### Static files
Place in `static/` directory.

## Vue (Vite)

### vue-meta or @unhead/vue
```ts
useHead({
  title: 'Page Title',
  meta: [
    { name: 'description', content: 'Description' },
    { property: 'og:title', content: 'Page Title' },
  ],
  link: [{ rel: 'canonical', href: 'https://example.com/page' }],
});
```

## Static HTML

All tags go directly in `<head>`:
```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Page Title | Site Name</title>
  <meta name="description" content="Page description">
  <link rel="canonical" href="https://example.com/page">
  <meta property="og:title" content="Page Title">
  <meta property="og:description" content="Page description">
  <meta property="og:image" content="https://example.com/screens/dashboard.png">
  <meta property="og:image:alt" content="What the screenshot shows">
  <meta property="og:url" content="https://example.com/page">
  <meta property="og:type" content="website">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="Page Title">
  <meta name="twitter:description" content="Page description">
  <meta name="twitter:image" content="https://example.com/screens/dashboard.png">
  <meta name="twitter:image:alt" content="What the screenshot shows">
  <script type="application/ld+json">
  { "@context": "https://schema.org", "@type": "WebPage", ... }
  </script>
</head>
```

Place `robots.txt`, `sitemap.xml` (and `llms.txt`, if the user chose it) in root directory.

## Common Packages

| Framework | Sitemap | Robots | SEO Meta |
|---|---|---|---|
| Next.js | next-sitemap | next-sitemap | Metadata API |
| Nuxt | nuxt-simple-sitemap | @nuxtjs/robots | useSeoMeta() |
| Astro | @astrojs/sitemap | manual | manual / astro-seo |
| Gatsby | gatsby-plugin-sitemap | gatsby-plugin-robots-txt | react-helmet / Gatsby Head |
| Hugo | Built-in | Built-in template | Built-in templates |
| SvelteKit | Manual / svelte-sitemap | Manual | svelte:head |
