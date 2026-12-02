"""Install the R12 startup screen in an already prepared workbench staging tree."""

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent


def replace_once(source, marker, replacement):
    if source.count(marker) != 1:
        raise ValueError(f"Expected a single startup integration point: {marker}")
    return source.replace(marker, replacement)


def prepare(stage):
    ui = Path(stage) / "ui"
    index = ui / "index.html"
    page = index.read_text()
    revision = re.search(r'<div class="version">([^<]+)</div>', page)[1]
    splash = (HERE / "splash.html").read_text().replace("STARTUP_REVISION", revision)
    bootstrap = (HERE / "splash.js").read_text()
    page = replace_once(page, '<img id="poster" src="POSTER_SRC"', '<img id="poster" hidden')
    for tag in ("header", "main", "footer"):
        page = replace_once(page, f"<{tag}>", f'<{tag} data-workbench inert aria-hidden="true">')
    page = replace_once(page, "<body>", '<body data-startup>\n' + splash + "\n<script>" + bootstrap + "</script>")
    index.write_text(page)
    with (ui / "style.css").open("a") as stream:
        stream.write("\n" + (HERE / "splash.css").read_text())

    runtime = Path(stage) / "pack/runtime.js"
    source = runtime.read_text()
    source = replace_once(source, "async function externalAsset(file, expected)", (HERE / "read-stream.js").read_text() +
                          "\nasync function externalAsset(file, expected, onProgress)")
    source = replace_once(source, "const data = await response.arrayBuffer();", "const data = await readResponse(response, onProgress);")
    source = replace_once(source, "function loadModelData(id)", "function loadModelData(id, onProgress)")
    source = replace_once(source, "index.models[key]);\n  const rec", "index.models[key],onProgress);\n  const rec")
    source = replace_once(source, "  await Promise.all(rec.pages.map", """  let pages = 0;
  let copied = 0;
  function progress() {
    onProgress?.({pages, totalPages:rec.pages.length, bytes:copied, totalBytes:rec.size});
  }
  progress();
  await Promise.all(rec.pages.map""")
    source = replace_once(source, "      output.set(data.subarray(src, src + len), dst);\n    }",
                          """      output.set(data.subarray(src, src + len), dst);
      if (onProgress) copied += len;
    }
    if (onProgress) {pages++; progress();}""")
    runtime.write_text(source)

    app = ui / "app.js"
    source = "const startup=window.flexStartup;\n" + app.read_text()
    replacements = [
        ("async function init(){bindUI();try{", """async function init(){try{
 await startup.phase('graphics');
 bindUI();startup.enableCatalog();"""),
        (" const base=await loadAsset('room');", " await startup.phase('room');\n const base=await loadAsset('room');"),
        ("async function loadAsset(id){const gl=await loader.parseAsync(await loadModelData(id),'');", """async function loadAsset(id){
 const openingRoom = id === 'room' && startup.pending;
 const bytes = await loadModelData(id,openingRoom ? startup.progress : undefined);
 if(openingRoom)await startup.phase('structure');
 const gl=await loader.parseAsync(bytes,'');"""),
        ("mechanisms.player.register(gl,id);return gl;", "mechanisms.player.register(gl,id);startup.loadedModel();return gl;"),
        (" const baked = await loadDiffuseAtlas", " await startup.phase('materials');\n const baked = await loadDiffuseAtlas"),
        (" const persisted=(()=>", " await startup.phase('assembly');\n const persisted=(()=>"),
        (" initializing=false;ready=true;", " await startup.phase('frame');\n initializing=false;ready=true;"),
        ("function frame(t){drawId=0;", "function frame(t){drawId=0;\n if(initializing || failed)return;"),
        ("renderer.render(scene,cam);if(act", """if(startup.pending){
   try {renderer.render(scene,cam);startup.firstFrame();}
   catch(error){failed=true;ready=false;startup.fail(error);console.error(error);}
 }else{renderer.render(scene,cam);}
 if(act"""),
        ("}catch(e){failed=true;loading('');", "}catch(e){failed=true;startup.fail(e);loading('');"),
    ]
    for marker, replacement in replacements:
        source = replace_once(source, marker, replacement)
    app.write_text(source)
