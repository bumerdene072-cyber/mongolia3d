# Production data and deployment runbook

## Data audit
Run python pipelines/audit_catalog.py public/data/catalog.json artifacts/audit. Outputs exact per-language name coverage, schema validity and possible duplicate pairs within 250 m with matching category/name. No duplicate is automatically deleted and no untranslated name is fabricated. Review queue is an artifact, not verified publication.

## Real imagery pilot
The Earth Search pipeline uses Copernicus GLO-30 DSM and Sentinel-2 visual COGs. Kharkhorin was selected as a bounded initial area. The 30 m elevation and 10 m imagery are source resolutions, not a survey-quality 3D model. Full scene coverage, scene cloud <20%, and finite DEM pixels are checked. Scene cloud score does not guarantee local cloud-free coverage. A pilot artifact includes attribution, source IDs, imagery acquisition date and tile manifest. Do not configure these regional tiles as a nationwide source; add a spatial layer selector/coverage fallback or produce complete coverage first. For 1 m or better imagery use separately licensed data; do not upscale and label it high resolution.

## Production deployment
Cloudflare remains the public gateway. The manual Deploy Cloudflare production workflow requires repository Actions secrets CLOUDFLARE_API_TOKEN and CLOUDFLARE_ACCOUNT_ID; create an account-scoped deployment token, never commit it. Run manually only after reviewing target Worker and permissions. Configure runtime secrets through Wrangler/Cloudflare dashboard separately. For R2 create a bucket and add MAP_TILES binding as described in DEPLOYMENT.md. Pilot tiles are not automatically deployed.

Supabase needs a project explicitly selected in the user's account. Apply database migrations and test access controls in staging; do not reuse unrelated databases. Valhalla needs a dedicated persistent routing service. Do not expose unprotected route/AI endpoints; configure quotas, rate limits, and service authentication. Run real smoke tests against /api/health and a known route only after deployment.

## Heritage capture
Use licensed source files or permission-backed capture. Existing CyArk links are external only. Collect site owner's permission, capture date, model accuracy and license; keep raw drone/ground photos private if required. Process with OpenDroneMap or COLMAP, decimate and texture with Blender, export self-contained GLB; capture full equirectangular panorama; attach via GIS admin with credit and source. An elevation tile is not a heritage scan. No fabricated or AI-generated scan is represented as documentary material.

## References
https://registry.opendata.aws/copernicus-dem/
https://registry.opendata.aws/sentinel-2-l2a-cogs/
https://element84.com/earth-search/
https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia
