# Native spectral archive and real photo-based reconstruction

## Earth Index V7
The prior 222 original TCI files are published in the verified national release. The supplementary index is 222 × 13 = 2,886 TIFFs (12 reflectance channels plus PIXEL_MAP; source scene metadata per tile). B10 is absent from Level-2A. Earth Genome resampled its 20 and 60 m bands to a common 10 m UTM grid; this does not make the sensor observations 10 m. These are yearly surface-reflectance mosaics, not raw Level-1C acquisitions. The archive preserves exact supplier TIFF bytes and UInt16 values, verifies all blocks, grid alignment, SHA-256 and source scene index sets. Nodata outside the country or tile is not replaced artificially. No claims of perfect cloud coverage.

The CI audits every source file's HEAD and downloads a full multi-band example tile. Download the complete archive to your own large local disk (not GitHub ordinary Git or another giant release; source is already public). Review actual byte count in spectral-inventory.json before starting.

```powershell
python -m pip install -r pipelines/requirements-tiles.txt requests shapely
python pipelines/spectral_archive.py --output D:/mongolia-spectral --mode inventory
python pipelines/spectral_archive.py --output D:/mongolia-spectral --mode download --workers 3
```

Use --tile and --band to partition. The full run is required for nationalComplete=true. Existing verified files resume on subsequent runs. For exact per-scene raw acquisitions, use original Sentinel-2 L2A STAC links decoded from scene_metadata and PIXEL_MAP, a separate much larger collection.

## Photogrammetry
Use coherent overlapping original photos of each single structure, ideally 100–500+ high resolution photos, 75–85% overlap, different heights and full exterior circuit, permitted capture and no people/private interiors. Do not mix different buildings or build from generated images. Commons is a candidate photo set only; verify physical scene overlap and provenance before public use. CC BY-SA derivatives need attribution and compatible licensing.

```powershell
python -m pip install requests pillow
python pipelines/collect_heritage_photos.py --site erdene-eastern --output D:/heritage/erdene-eastern
python pipelines/photogrammetry.py D:/heritage/erdene-eastern --stage all --image-size 6000 --texture 8192 --refine
```

Install COLMAP, OpenMVS (InterfaceCOLMAP, DensifyPointCloud, ReconstructMesh, RefineMesh, TextureMesh) and Blender 4.x on PATH; use --gpu only with a working COLMAP CUDA build. CPU sparse uses compatible CLI flags; dense OpenMVS has a separate CPU implementation. This local dense chain is not yet end-to-end verified. A candidate photo set that fails sparse overlap is blocked. Master GLB and packed .blend are retained, no decimation/upscaling; actual atlas dimensions are recorded, not claimed from a requested maximum. Unscaled SfM does not establish metric accuracy. Review unseen surfaces, texture fidelity and scale against capture before publishing. No fabricated geometry is used as a fallback.

Sources: https://source.coop/earthgenome/earthindeximagery-v7 ; https://colmap.github.io/cli.html ; https://github.com/cdcseacave/openMVS/blob/develop/docs/wiki/Usage.md ; https://commons.wikimedia.org/wiki/Category:Erdene_Zuu_Monastery .

## Verified initial results
The nationwide source index has 2,886 supplementary TIFF files totaling 346,727,094,842 bytes, including 176,774,531 bytes of PIXEL_MAP. With the earlier TCI archive the total is 417,018,387,067 original bytes. The Kharkhorin tile 47TQN passed full block reads on all 13 supplementary files (1,567,285,200 values, 988 masked). The native spectral COGs are already public; keep the local copy on dedicated storage rather than duplicating 346 GB of source imagery in GitHub. For direct source inspection, use read_source_pixel.py with the verified index; it reads exact integer values and retains the original scene metadata, not interpolated values.
The Eastern Zuu candidate set contains six licensed original images. The COLMAP official Python binding 4.0.3 successfully reconstructed four registered images and 534 sparse points, with mean reprojection error ~0.764 px. The quality gate failed (minimum five registered images). No new dense mesh, OpenMVS texture, or Blender GLB has been claimed. Other Commons requests hit HTTP 429; respect that limit. More overlapping real photos are necessary.
For a new authorized capture:
```powershell
python pipelines/prepare_capture.py D:/capture/erdene D:/heritage/erdene-new --site erdene-new --author "Photographer" --permission-evidence "Your documented permission"
python pipelines/photogrammetry.py D:/heritage/erdene-new --stage all --image-size 6000 --texture 8192 --refine
```

## Verified published national PIXEL_MAP and local full installer
The published release https://github.com/bumerdene072-cyber/mongolia3d/releases/tag/mongolia-pixelmaps-46759122700 contains 222 original pixel maps, 222 scene metadata files and per-file receipts, 26,764,408,800 checked raster values. A pinned manifest and ZIP checksum protect the input to scripts/install_full_spectral.py. On Windows use scripts/install-full-spectral.ps1 -Destination D:/mongolia-spectral. A full local copy requires adequate disk space; do not imply the remote indexed COGs have been downloaded. The installer writes the national completion report only after every supplementary file and local checksum passes. The --only-tile flag is a test, never marks national completion.

## Full spectral GitHub release archive (explicitly requested)
The full-spectral-archive workflow pins the verified public source inventory SHA-256 and packs all 2,664 original spectral TIFFs (346,550,320,311 bytes) into bounded ZIPs, groups four per runner, runs four runners concurrently and publishes a release only after all remote SHA-256 values, native TIFF receipts, pixel counts and per-tile grid alignment reconcile. Pixel maps and scene metadata remain in the existing separate verified release. No paid production service or Git LFS is used. An unfinished draft is not a completed archive. Rerun failed jobs in the same workflow run to keep its release tag.
