# Mongolia modern 10 m source archive
Earth Genome Earth Index Imagery V7 (2025-08-16 to 2026-08-16), CC BY 4.0, derived from Sentinel-2 L2A. https://source.coop/earthgenome/earthindeximagery-v7
Native TCI COG is 10980 x 10980 RGB pixels at 10 m in individual UTM zones. The workflow discovers intersecting tiles with STAC, checks each COG header, audits footprints and creates a downsampled national preview. The pilot downloads a whole native TCI file, checks every raster block and records SHA-256. An inventory is NOT a completed local archive. The preview is NOT a 10 m output. Footprint and overview audits do not establish every native pixel is cloud/nodata-free.

## Full native archive on your own disk
Install Python 3.12 and run from the repository root:
```powershell
python -m pip install -r pipelines/requirements-tiles.txt requests shapely
python pipelines/national_10m.py --output D:/mongolia-10m --mode inventory
python pipelines/national_10m.py --output D:/mongolia-10m --mode download --workers 3
```
No credentials or production deployment. Check the exact source byte sum in inventory.json; allow extra space for processing. Downloads are partitioned by native tile, resume partial files, verify hashes and all raster blocks, retain original image and source scene metadata. Do not store tens of GB in ordinary Git commits. For a smaller batch, add --tile with an exact id from inventory; multiple --tile arguments are allowed. The dataset retains source pixel-map links; downloading those optional large rasters is not included.
After downloading, use QGIS to view the native COGs as a mosaic across UTM zones, or build separate UTM VRTs with GDAL. For web tiles, create a separately generated Web Mercator pyramid with a clearly stated effective resolution; do not call an overview a native 10 m file.
## Heritage
The original monument file must come from an authorized rights holder. scripts/import_heritage_glb.py preserves the original GLB bytes, validates mesh and embedded assets, and records the supplied license evidence, capture method and checksum. It does not establish legal rights independently. No AI mesh, DEM landscape, fictional reconstruction or restricted viewer extraction is accepted as an original scan. See docs/HERITAGE_ACQUISITION.md. No scans are bundled by this script.

## Full release archive (no production services)
The dedicated full-native-10m workflow downloads the previously verified national inventory and partitions the original TCI files into <=1.5 GB native-byte groups. No data is resampled. It uses bounded parallelism, a 100 GB total transfer safety cap and individual ZIP checks. It creates a draft release and publishes it only when all IDs, source sizes, ZIP digests and uploaded release asset digests match. If any job fails, the draft remains incomplete. Download the published release only once national-completion.json exists and nationalComplete=true; a draft is not a complete national archive. No optional PIXEL_MAP or raw bands are copied.
