# Independent AI-assisted heritage reconstructions

Five original procedural GLB meshes are generated from documented visible exterior characteristics and reference photographs. **They are not measured scans, not photogrammetry and not archival-grade reconstructions.** No source mesh, photo texture, copyrighted viewer data or restricted scan is copied. Models use original parametric geometry and PBR materials. Dimensions and ornamentation are illustrative unless stated otherwise. Model manifest preserves links, classification, uncertainty and checksums. GLBs are self-contained and use metres and Y-up.

- Erdene Zuu: three temple composition, based on Rubin Museum architectural documentation and public reference photographs.
- Amarbayasgalant: axial main hall, reddish roofs and portico, based on UNESCO and architectural sources.
- Choijin Lama: ochre walls, gold/green eaves and representative gate; not a surveyed plan.
- Deer stone: generic illustrative typology with invented motifs, not an individual archaeological site.
- Chinggis Khan equestrian statue: deliberately stylized educational study. Hidden by default in the app; the contemporary sculptural design may have third-party rights. Do not publish for commercial use without reviewing rights.

The local viewer has multilingual disclosure, source links, and download. No production deployment. The generated files are prototypes; an architectural expert should review geometry, details and site rights prior to public presentation. A visual resemblance does not establish permission to exploit a contemporary sculpture. Actual documented scans remain separate.

Build with Python 3.12:
```
python -m pip install "numpy>=1.26,<3" "trimesh>=4.5,<5" "scipy>=1.12,<2"
python pipelines/build_heritage_reconstructions.py
```
