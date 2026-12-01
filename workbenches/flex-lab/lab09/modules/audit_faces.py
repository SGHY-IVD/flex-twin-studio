"""Sample untouched official source images for the module appearance review."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from urllib.request import urlopen

from PIL import Image
from surface import FINISHES, linear

CDN = "https://cdn11.bigcommerce.com/s-zmwgbev7rb/products/"
PAGES = {
    "heater_rear": "heater-shaker-module",
    "deep": "deep-well-adapter",
    "hepa_top": "opentrons-flex-hepa-uv-module",
    "reader": "opentrons-flex-absorbance-plate-reader-module-gen1",
    "reader_rot": "opentrons-flex-absorbance-plate-reader-module-gen1",
    "stacker": "opentrons-flex-stacker-1",
    "vac_exploded": "opentrons-flex-vacuum-module-gen1",
    "vac_set": "opentrons-flex-vacuum-module-gen1",
    "vac_kit": "opentrons-flex-vacuum-module-gen1",
    "mag_iso": "opentrons-flex-magnetic-block-gen1",
    "cycler": "thermocycler-module-1",
    "temp": "temperature-module-gen2",
}
# x/y are fractions of the original, uncropped source image (upper left origin).
# Values are medians of 9 x 9 full-opacity samples, never picked from the background.
VIEWS = {
    "real_heater": (None, "Installed Heater-Shaker in a photographed laboratory", [
        (.626,.614,"silver enclosure","pale_metal_case"),
        (.440,.706,"dark short end panel","neutral_charcoal"),
        (.666,.491,"upper plate retaining rail","black_rail")]),
    "heater_rear": ("225/images/853/HeaterSHaker__08324.1729268547", "Rear ports and long right side, elevated three-quarter view", [
        (.742,.577,"silver enclosure","pale_metal_case"),
        (.239,.609,"rear port fascia","neutral_charcoal"),
        (.518,.387,"top contact platform","warm_contact_surface"),
        (.770,.266,"raised rail","black_rail")]),
    "deep": ("237/images/594/DEEPWELL_ADAPTOR__36977.1729268545", "Bare deep-well adapter, elevated three-quarter view", [
        (.534,.574,"96-seat machined land","satin_thermal_aluminum"),
        (.615,.617,"long edge face","satin_thermal_aluminum")]),
    "hepa_top": ("368/images/838/HEPAUV__99528.1729268552","Standalone top three-quarter view", [
        (.524,.436,"service lid","graphite_lid"),
        (.502,.347,"stationary top surround","graphite_lid"),
        (.628,.584,"side enclosure","soft_white_coat")]),
    "reader": ("383/images/898/PLATEREADER-1__76525.1730225067","Elevated side view, cover visible at right", [
        (.704,.274,"illumination cover top","graphite_lid"),
        (.660,.401,"detection body","soft_white_coat")]),
    "reader_rot": ("383/images/901/PLATEREADER-3__37273.1730225067","Overhead view, cover visible at right",[
        (.689,.469,"illumination cover top","graphite_lid")]),
    "stacker": ("402/images/921/DVT_Plate_Stacker_Module__98089.1737653068.1280.1280__34937.1738872851","Elevated side view, loaded hopper and extended pallet", [
        (.523,.341,"tower large side","silver_white_coat"),
        (.575,.410,"narrow dark door/loaded window region","neutral_smoke_window")]),
    "vac_exploded": ("447/images/995/Pump_For_Web.1151__90648.1786546468","Standalone vacuum pump, coupler visible",[
        (.650,.516,"pump silver face","pale_metal_case"),
        (.535,.273,"pump lid","graphite_lid"),
        (.660,.639,"coupler recess","dark_control"),
        (.620,.687,"coupler ring","brass_fitting")]),
    "vac_set": ("447/images/994/Pump_For_Web.1153__69223.1786546468","Installed manifold cover, upper left foreground",[
        (.405,.582,"collar face","soft_white_coat")]),
    "vac_kit": ("447/images/997/Pump_For_Web.1152__54857.1786546468","Bottle holder structure, raised retainer and lower seat",[
        (.716,.599,"retaining shelf","neutral_charcoal"),
        (.481,.892,"lower frame skirt","pale_metal_case")]),
    "mag_iso": ("260/images/843/MAGBLOCK__84586.1729268558","Magnetic block, elevated three-quarter view",[
        (.598,.660,"lower housing","pale_metal_case"),
        (.546,.609,"magnet bed","magnet_bed")]),
    "cycler": ("241/images/849/Thermocycler-1__21867.1729268547","Open lid, front and right side",[
        (.610,.307,"lid heated contact face","heated_lid_insert"),
        (.357,.706,"front fascia","neutral_charcoal"),
        (.633,.669,"side panel","silver_white_coat")]),
    "temp": ("140/images/859/Temperature-3__43288.1729268554","Temperature module, vent end and long side",[
        (.742,.571,"enclosure side","pale_metal_case"),
        (.406,.559,"upper deck","graphite_lid")]),
}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("images", type=Path, help="Review-only cache of original PNG/JPEG files")
    cli.add_argument("output", type=Path)
    cli.add_argument("--download", action="store_true", help="Fetch missing primary source images")
    args = cli.parse_args()
    args.images.mkdir(parents=True,exist_ok=True)
    observations = []
    for view, (key, desc, points) in VIEWS.items():
        real = view=="real_heater"
        url = "https://insights.opentrons.com/hubfs/HeaterShaker-6-22--03.jpg" if real else CDN+key+".1280.1280.png?c=1"
        source = ("https://insights.opentrons.com/lp/webinar-09-20-22-heater-shaker-intro" if real
                  else "https://opentrons.com/products/"+PAGES[view])
        path = args.images/("ref_"+view+(".jpg" if real else ".png"))
        if args.download and not path.exists():
            with urlopen(url,timeout=45) as response:
                path.write_bytes(response.read())
        with Image.open(path) as original:
            img = original.convert("RGBA")
        w,h = img.size
        observed = []
        for x,y,face,role in points:
            i,j = round(x*(w-1)),round(y*(h-1))
            pixels = [img.getpixel((i+dx,j+dy)) for dy in range(-4,5) for dx in range(-4,5)]
            if any(pixel[3] < 250 for pixel in pixels):
                raise ValueError(f"Review region is off the physical object: {view}/{face} at {i},{j}")
            measured=[int(median(rgb[c] for rgb in pixels)) for c in range(3)]
            color,metal,rough,_=FINISHES[role]
            observed.append(dict(face=face,centerPx=[i,j],sampleSRGB=measured,
                finish=role,estimatedAlbedoSRGB=color,glTFLinear=linear(color)[:3],
                metallic=metal,roughness=rough))
        observations.append(dict(id=view,source=source,image=url,view=desc,
            medium="laboratory photograph" if real else "official product gallery visualization",
            pixelDimensions=[w,h],sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            samples=observed))
    data=dict(method="Median 9 x 9 RGB values in the original 8-bit source, upper-left origin. Uncalibrated product imagery. The PBR estimates preserve material response under scene lighting; pixel values include lighting, metallic reflections, exposure, and compressed or composited imaging. Stacker window is seen loaded; the window patch is not a measurement of transmission.",views=observations)
    args.output.write_text(json.dumps(data,indent=2)+"\n")


if __name__=="__main__":
    main()
