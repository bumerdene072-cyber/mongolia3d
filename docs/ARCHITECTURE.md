# Architecture and rollout

## Implemented preview
React + Vite, MapLibre GL JS with Terrarium DEM and an interactive OSM raster layer, 14 curated approximate POIs, 9 UI dictionaries and translated POI names, local trip persistence, ordered stops, day grouping, a Cloudflare Worker Valhalla proxy and GPX export after successful routing. No route is invented when routing is unavailable.

## Production boundaries
- Web: MapLibre terrain is the initial engine. A lazy CesiumJS globe adapter supports configured quantized mesh and imagery; 3D Tiles integration remains to be built. Do not label an extruded or approximate object a photogrammetric scan.
- GIS: acquire Geofabrik Mongolia extracts, Copernicus DEM and licensed satellite imagery. Use GDAL to reproject, generate DEM/imagery pyramids; Planetiler/PMTiles for vector tiles; host on R2/CDN with attribution and appropriate cache headers. The included Python importer covers named OSM nodes only; extend it for ways/relations and region geometry. Keep ODbL-derived data provenance and license obligations.
- API: Workers gateway; configure privately operated Valhalla over HTTPS, rate limits and abuse prevention before production; regenerate graph on OSM updates. Validate seasonal tracks, bridges, fuel stops and local road conditions. Route estimates are not guarantees.
- Storage: apply Supabase/PostGIS migration; service credentials only server-side. Add approved destination import, editor roles, moderation, asset upload signed URLs, and public APIs. Current browser catalog is static, not connected to Supabase.
- AI: retrieve only reviewed POIs, request route matrix and weather from validated services; enforce travel/day budgets and citations; no fabricated availability. An optional Responses API guide is implemented for selected stops and client-reported route totals; reviewed retrieval, optimization, weather integration and bookings are not implemented.
- Localization: en default; ru, zh (Simplified), ko, ja, kk (Cyrillic), de, tr, mn. Human review required for translations. Add localized descriptions, metadata, hreflang and language-specific search indexes when the catalog API is built.
- Virtual tours: acquire licensed panoramic assets, glTF/GLB and 3D Tiles; link by POI; lazy load and offer 2D fallback. No scans are bundled.
- Offline: create opt-in licensed PMTiles packs and GPX; never bulk download standard OSM public tiles. No offline map cache in preview.
- Security: add gateway rate limiting, CSP with validated tile domains, admin authentication, audit logs, monitoring, backups and privacy policy. Review vendor coverage in target countries.
