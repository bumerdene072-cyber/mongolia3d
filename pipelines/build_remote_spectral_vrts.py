"""Virtual full-resolution mosaic bands referencing public original COGs.
No downloaded raster values are modified; remote VRT requires internet.
Also produce a local ready-to-download manifest and sample per-pixel provenance."""
import argparse,json,xml.etree.ElementTree as ET
from pathlib import Path
import rasterio
from spectral_archive import KEYS,BASE,COL,PERIOD
def main(src,out):
    info=json.loads(src.read_text())
    if info["dataset"]!=COL or info["period"]!=PERIOD or info["fileCount"]!=2886:raise ValueError("Invalid complete source manifest")
    out.mkdir(parents=True,exist_ok=True);assets={(a["tile"],a["key"]):a for a in info["items"]}
    # Each tile retains its original UTM grid and all channels; no cross-zone warp.
    for tile in info["tiles"]:
        tid=tile["id"]
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",GDAL_HTTP_TIMEOUT="60"),rasterio.open(tile["tci"]) as ds:
            root=ET.Element("VRTDataset",rasterXSize=str(ds.width),rasterYSize=str(ds.height))
            ET.SubElement(root,"SRS").text=ds.crs.to_wkt()
            ET.SubElement(root,"GeoTransform").text=", ".join(map(str,ds.transform.to_gdal()))
            meta=ET.SubElement(root,"Metadata");ET.SubElement(meta,"MDI",key="SOURCE").text=info["source"];ET.SubElement(meta,"MDI",key="LICENSE").text=info["license"]
            for n,k in enumerate(KEYS,1):
                a=assets[tid,k]
                if k=="PIXEL_MAP":
                    with rasterio.open(a["url"]) as pm:
                        dt={"uint8":"Byte","uint16":"UInt16","uint32":"UInt32","int16":"Int16","int32":"Int32"}.get(pm.dtypes[0])
                        if not dt or pm.transform!=ds.transform or pm.crs!=ds.crs or pm.shape!=ds.shape:raise ValueError("Pixel map grid/type mismatch")
                        nodata=pm.nodata
                else:dt="UInt16";nodata=0
                band=ET.SubElement(root,"VRTRasterBand",dataType=dt,band=str(n));ET.SubElement(band,"Description").text=k
                if nodata is not None:ET.SubElement(band,"NoDataValue").text=str(nodata)
                simple=ET.SubElement(band,"SimpleSource");ET.SubElement(simple,"SourceFilename",relativeToVRT="0").text="/vsicurl/"+a["url"];ET.SubElement(simple,"SourceBand").text="1"
                for tag in ("SrcRect","DstRect"):ET.SubElement(simple,tag,xOff="0",yOff="0",xSize=str(ds.width),ySize=str(ds.height))
        ET.ElementTree(root).write(out/(tid+".vrt"),encoding="utf-8",xml_declaration=True)
    print("VRTS",len(info["tiles"]),"bands each",len(KEYS),"native source bytes",info["totalBytes"],flush=True)
    (out/"README.json").write_text(json.dumps({"source":info["source"],"license":info["license"],"attribution":info["attribution"],"period":info["period"],"count":len(info["tiles"]),"scope":"Remote virtual files, not local COG downloads. All data read at supplier grid. 20/60 m native channels already resampled upstream. Pixel map is categorical; never bilinear resample."},indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("inventory",type=Path);p.add_argument("output",type=Path);a=p.parse_args();main(a.inventory,a.output)
