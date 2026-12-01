# MONGOLIA3D — Beyond the horizon

English-first open-data travel explorer for Mongolia. Nine UI languages: English, Russian, Simplified Chinese, Korean, Japanese, Kazakh, German, Turkish and Mongolian.

## Run locally

Node.js 22 recommended.

```sh
npm install
npm test
npm run dev
```

Open the Vite local URL. For routing, run `npm run build` then `npx wrangler dev` in a second terminal. Set VALHALLA_URL in an ignored .dev.vars file to your own Valhalla HTTPS endpoint. Without it, routing explicitly reports unavailable; map exploration and trip editing still work.

## Deploy

```sh
npm run build
npx wrangler login
npx wrangler deploy
```

Set VALHALLA_URL via Wrangler secret or Worker environment settings; optional VALHALLA_TOKEN for a private gateway. Build-time VITE_* variables configure imagery and terrain. See .env.example. Do not put secret tokens in VITE_* variables.

## Current functionality

- Real DEM-based terrain with 2D/3D switch and camera fly-to.
- 14 starter destinations with approximate coordinates, source discovery links, localized search and filters.
- Trip selection, ordering, day grouping and local persistence.
- Valhalla routing adapter and real-route GPX export.
- Supabase/PostGIS starter schema and OSM node import script.

## Not yet production-ready

The preview uses public raster and elevation endpoints. Production requires licensed/self-hosted tiles, verified national POIs, routing graph, database connection, admin/editor, licensed Cesium terrain, 3D heritage models, AI provider configuration, booking and offline packs. No live routing service, satellite imagery, or photogrammetry is bundled. Do not use approximate POIs as road entrances. See docs/ARCHITECTURE.md and docs/DATA_SOURCES.md.

## OSM importer

```sh
python -m pip install -r pipelines/requirements.txt
python pipelines/import_osm.py mongolia-latest.osm.pbf places-review.jsonl
```

Download the PBF from Geofabrik. Review coordinates, duplicates, translations and licensing before publishing. The importer only handles named nodes.

## Optional globe and AI guide

The globe is lazy-loaded. Set VITE_CESIUM_TERRAIN_URL to a licensed quantized-mesh terrain endpoint; otherwise the globe clearly uses an ellipsoid. The default MapLibre mode uses Terrarium elevation. The asset-copy script runs before dev/build.

For the optional AI guide set OPENAI_API_KEY as a Worker secret and AI_MODEL to an available Responses API model. Enable gateway rate limiting and a spend cap before exposing the endpoint. The guide uses the selected seed stops and client-reported route totals; it is not a verified itinerary. It remains unavailable without provider configuration.

## v0.2 platform expansion
National OSM snapshot and admin geometry are imported by GitHub Actions and stored under public/data (ODbL). The UI combines seed, source-checked and reviewed records, supports nine locales, GIS admin, trip fuel/cost inputs, configured weather, route optimization, booking requests, 3D/360 media viewer and PWA. See [deployment checklist](docs/DEPLOYMENT.md) for required service configuration and what remains unverified. No live bookings, server deployment or proprietary imagery is claimed.
