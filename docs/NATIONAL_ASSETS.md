# National open geographic assets — v0.3
No production account, token, or payment is needed to build these files.

## National baseline
The national envelope [87, 41, 120.5, 52.5] covers Mongolia with a margin. NASA Blue Marble Next Generation August 2004 original C1/D1 imagery (500 m native resolution) is downloaded once and reprojected into XYZ JPEG z4–8. AWS Open Data Terrarium elevation tiles are collected at z4–9 with validation. Native DEM sources vary. This is a national overview, not current 10 m countrywide imagery. It intentionally includes a border margin and does not use restricted Google or EOX source imagery. Credits and source URLs are embedded in each report.

## Regional detail
Eight tourist areas are requested from actual Copernicus GLO-30 DEM and Sentinel-2 L2A visual COGs at z12–14. Each successful pack includes source scene/date, source resolution, PNG tiles, offline manifest, and a GLB landscape mesh with real elevations and satellite texture. The mesh is locally projected at approximate true horizontal and vertical scale; it is NOT a scanned temple, statue, archaeological object or street-level reconstruction. Regional scene selection may fail if a single low-cloud source doesn't cover the region; failures are not silently replaced by artificial images. Tile packages are independent and must not be used as global coverage. National low zoom and regional detail can be combined with explicit layer bounds and fallback.

## Durable assets
The workflow publishes individually verified ZIP packages as GitHub release assets if both national jobs succeed. All source licenses and credits travel with the files; review applicable terms before redistribution or commercial use. Artifacts also persist for 90 days. Each source package is separately named so missing data is visible.

## Full national 10 m build
At 1.56 million km², 10 m RGB alone has about 15.6 billion pixels (roughly 47 GB uncompressed), before DEM, pyramids and backups. A full contemporary mosaic needs cloud/shadow masking, cross-scene mosaicking, partitioned download, processing and QC. Build regional COGs and PMTiles/3D tiles by province on dedicated storage before public deployment; do not falsely upscale the 500 m baseline. Current regional pipeline does not solve nationwide cloud/shadow mosaic.

## Actual scanned heritage
public/data/heritage-sources.json records research and public tours from rights holders. The monastery and statue source meshes must be explicitly licensed before bundling. The archive does not extract models from interactive viewers or bypass download controls. Do not publish sensitive archaeological coordinates or assets without institutional consent.

## Local preview, no production connections
Run `python scripts/install_atlas.py --tag data-v0.3-46746134703` from the cloned repository. It downloads verified public GitHub release ZIPs, checks every file, preserves reports/credits, and installs national tiles plus successful regional imagery and GLBs under public/. The web UI detects the manifest and starts in satellite mode; regional imagery overlays appear at detailed zoom. The national terrain uses its own z4–9 pyramid. Detailed regional elevation is viewable as independent GLB, not Cesium quantized mesh. The globe remains ellipsoid unless a separate terrain provider is configured. Run npm install and npm run dev. This does not configure Cloudflare, Supabase, or routing.
