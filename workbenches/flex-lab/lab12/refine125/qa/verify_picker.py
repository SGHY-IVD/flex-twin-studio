"""Exercise the UI with actual renderer materials, including a fresh inspection load."""
import argparse
from base64 import b64decode
import json
from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab12.qa.gameplay.verify import serve
from lab12.refine125.paint import PAINT, PALETTES, linear_rgba

OBSERVE = """(() => {
 const bus = window.__THREE_DEVTOOLS__ = new EventTarget();
 bus.addEventListener('observe',({detail:renderer})=>{
   if (!renderer.isWebGLRenderer) return;
   const draw = renderer.render;
   renderer.render = function(scene,camera,...args) {
     if (camera.isPerspectiveCamera && !camera.isArrayCamera) {
       window.checkedScene=scene;
       window.paintStill=()=>{
         draw.call(renderer,scene,camera);
         return renderer.domElement.toDataURL('image/jpeg',.94).split(',')[1];
       };
     }
     return draw.call(this,scene,camera,...args);
   };
 });
 window.materialSample=()=>{
   const paint={}, keep={};
   window.checkedScene?.traverse(o=>{
     if (!o.isMesh) return;
     for (const m of [].concat(o.material)) {
       const token=m.userData.fdt_material_token, c=m.color?.toArray();
       if (token?.startsWith('flex.paint.')) paint[m.uuid]=[token,c,m.roughness,m.metalness];
       else if (c && !m.userData.flexVisualLamp) keep[m.uuid]=c;
     }
   });
   return {paint,keep};
 };
})();"""


def run(entry, executable, images):
    factory = {t["id"]:t["appearance"]["color"] for t in PAINT.values()}
    maps = {p["id"]:{k:linear_rgba(v)[:3] for k,v in (factory | p["colors"]).items()} for p in PALETTES["palettes"]}
    stats = {}
    with serve(entry.resolve()) as (url, origin), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=executable, args=["--no-sandbox","--use-angle=swiftshader",
            "--enable-unsafe-swiftshader","--disable-dev-shm-usage","--disable-gpu-watchdog"])
        page = browser.new_page(offline=not origin,viewport={"width":1024,"height":630},
                                device_scale_factor=.85, reduced_motion="reduce")
        page.set_default_timeout(150000)
        page.add_init_script(OBSERVE)
        page.goto(url,wait_until="domcontentloaded")
        page.wait_for_function("window.flexReview?.state().ready && document.querySelector('#startup').hidden")
        page.locator('[data-mode="orbit"]').evaluate("b=>b.click()")
        page.locator('[data-shot="device"]').click()
        page.wait_for_function("Object.keys(materialSample().paint).length>12")

        def check(label, palette, before=None):
            expected = maps[palette]
            page.wait_for_function("""e=>Object.values(materialSample().paint).length>0 &&
                Object.values(materialSample().paint).every(([k,c])=>c.every((v,i)=>Math.abs(v-e[k][i])<1e-6))""",arg=expected)
            s = page.evaluate("materialSample()")
            if before:
                assert s["keep"] == before["keep"]
                assert s["paint"].keys() == before["paint"].keys()
                assert all(v[2:] == before["paint"][k][2:] for k,v in s["paint"].items())
            stats[label] = {"paintMaterials":len(s["paint"]),"protectedMaterials":len(s["keep"])}
            print(label,stats[label],flush=True)
            if images and label in {"factory","ink","sand"}:
                (images/f"palette-{label}.jpg").write_bytes(b64decode(page.evaluate("paintStill()")))
            return s

        picker = page.get_by_role("combobox",name="涂装预览")
        home = check("factory","factory")
        for name in ("ink","sand","factory"):
            picker.select_option(name)
            check("restored" if name=="factory" else name,name,home)
        picker.select_option("ink")
        asset="R03/modules/temperature_module_v2_left"
        page.locator(f'#assets [data-asset="{asset}"]').evaluate("b=>b.click()")
        page.locator("#inspect").click()
        page.wait_for_function("id=>flexReview.state().mode==='inspect'&&flexReview.state().preview&&flexReview.state().selected===id",arg=asset)
        page.wait_for_function("Object.keys(materialSample().paint).length>0 && Object.keys(materialSample().paint).length<20")
        temp=check("freshInspection","ink")
        picker.select_option("factory")
        check("restoredInspection","factory",temp)
        browser.close()
    return stats


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("entry",type=Path)
    p.add_argument("--chromium")
    p.add_argument("--images",type=Path)
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    if args.images: args.images.mkdir(parents=True,exist_ok=True)
    result=run(args.entry,args.chromium,args.images)
    print(json.dumps(result))
    if args.report: args.report.write_text(json.dumps(result,indent=2)+"\n")
