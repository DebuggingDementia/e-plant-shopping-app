# Paradise Nursery

A small React storefront for browsing plant collections and trying a cart. The page follows “A little green. A different feeling.” from room scenes into the full catalog.

## Run locally

```sh
npm install
npm run dev
```

## Check and build

```sh
npm run lint
npm run build
npm run preview
```

The Vite base is `/e-plant-shopping-app/`, matching the GitHub Pages repository path. `npm run deploy` publishes `dist` through `gh-pages` when repository access is configured.

## Catalog and cart

`src/catalog.json` holds the 26 unique products from the original app, including their original names, prices, descriptions, and all five category memberships. A product present in two collections has one ID and one cart line. The Redux cart stores numeric USD prices; quantities, badge counts, line totals, and subtotal all come from that state.

The dedicated catalog lives at `?view=catalog`, so it works on GitHub Pages without a server route. Search, multiple collections, minimum and maximum price, and sort order are reflected in the URL. On mobile, category and price changes are staged in the filter drawer until **Show results** is selected. Product details use a native dialog with quantity selection.

This is a demo storefront. Checkout and payment are not implemented. Cart contents live in memory and reset on page reload.

Product photos were downloaded from the original catalog URLs and optimized for local serving. Editorial room images were generated for this redesign; see `ASSETS.md`.
