"""Join authored visual reviews with verified asset identity, motion, and appearance."""
import argparse
import collections
import hashlib
import json
import struct
from pathlib import Path

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[1]
PROJECT=LAB.parents[1]


def read(path):
    return json.loads(path.read_bytes())


def glb(path):
    raw=path.read_bytes()
    size=struct.unpack_from('<I',raw,12)[0]
    doc=json.loads(raw[20:20+size])
    binary=memoryview(raw)[28+size:]
    images=[]
    for image in doc.get('images',[]):
        view=doc['bufferViews'][image['bufferView']]
        offset=view.get('byteOffset',0)
        images.append(hashlib.sha256(binary[offset:offset+view['byteLength']]).hexdigest())
    return doc,hashlib.sha256(raw).hexdigest(),images


def visible_materials(doc):
    return {p['material'] for node in doc['nodes'] if 'mesh' in node
            for p in doc['meshes'][node['mesh']]['primitives'] if 'material' in p}


def revision_details(source,updated,source_images,new_images,manifest):
    used=visible_materials(updated)
    previous=source.get('materials',[])
    changed=[]
    for idx in sorted(used):
        material=updated['materials'][idx]
        if idx>=len(previous) or previous[idx]!=material:
            changed.append(material.get('name',f'material-{idx}'))
    previous_images=collections.Counter(source_images)
    final_images=collections.Counter(new_images)
    return {
        'layers':manifest['layers'],'materialSlotsUsed':len(used),
        'changedSlotCount':len(changed),'changedSlotExamples':changed[:5],
        'trianglesR08':manifest['trianglesR08'],'trianglesR09':manifest['triangles'],
        'embeddedImagesR08':len(source_images),'embeddedImagesR09':len(new_images),
        'addedOrReplacedImagePayloads':sum((final_images-previous_images).values()),
        'removedOrReplacedImagePayloads':sum((previous_images-final_images).values()),
    }


def bindings(doc):
    parts=collections.defaultdict(list)
    for node in doc['nodes']:
        if 'mesh' in node:
            for primitive in doc['meshes'][node['mesh']]['primitives']:
                if 'material' in primitive:
                    parts[primitive['material']].append(node.get('name',''))
    return [{
        'material':doc['materials'][k].get('name',f'material-{k}'),
        'meshNodeCount':len(set(nodes)), 'exampleNodes':list(dict.fromkeys(nodes))[:2],
    } for k,nodes in sorted(parts.items())]


def clips(doc):
    return [{
        'name':clip['name'],
        'targetNodes':sorted({doc['nodes'][c['target']['node']]['name']
                              for c in clip['channels'] if 'node' in c['target']})
    } for clip in doc.get('animations',[])]


def motion(row,doc,surfaces):
    aid=row['id']
    key=aid.split('/')[-1]
    baked=[x['name'] for x in surfaces if x['instance']==key] if row['family']=='room' else []
    rules={
        'room':'按实例区分。墙体/台面保留房间间接光；门扇、主机、甲板附件与可卸耗材使用各自局部材质和动态投影。',
        'flex':'主机外罩跟随主机根；前门及玻璃跟门轴，工具跟机头，托架、孔板和枪头盒跟相应安装位置。',
        'flex_robot_base_deck_rim_r02':'固定框跟主机；上下前门及各自玻璃、密封边跟前门转轴。',
        'flex_stacker_gen1':'堆栈壳体跟根，舱门板及把手随门铰、搬运件随托盘平台。',
        'flex_magnetic_block_v1':'磁力架跟甲板，弹性床和装在床上的耗材随弹簧平台。',
        'flex_hepa_uv_module':'上盖、H14 滤芯、预滤芯随各自检修节点移动，外框固定于模块。',
        'flex_thermocycler_module_v2':'内盖压板、外盖和铰链上的涂层随 HEATED_LID_HINGE；底盘与 caddy 跟模块。',
        'opentrons_flex_lid_absorbance_plate_reader_module':'盖顶和光源随可卸盖实体，光源侧不会留在空读板器上。',
        'absorbance_reader_v1':'读数腔与停盖平台跟模块；被取下的照明盖须从独立盖实体渲染。',
        'flex_stacker_labware_shuttle':'托盘及定位件与其承载的耗材随堆栈平移机构。',
        'nest_1p5ml_snapcap_tube_reference':'盖唇随 SNAPCAP_HINGE，锥形管身随容器根。',
    }
    if key in rules:
        rule=rules[key]
    elif key.startswith('flex_heater_shaker_module'):
        rule='机身与托架固定；两侧锁爪和平台各随本地部件，装入的适配器及板随 SHAKER_PLATFORM。'
    elif row['family']=='shaker':
        rule='适配器表面随适配器实体；装到热振模块后跟随平台。铝表面不得包含固定台面的阴影。'
    elif key.startswith('flex_96channel_') and not key.endswith('plate'):
        rule='外壳和锥嘴跟移液器根；退枪头横板随 TIP_EJECTOR_SLIDE。装上的枪头属于可拆子件。'
    elif row['family']=='tips':
        rule='已占用孔的枪头跟盒中位置，取出时随枪头实体；标签和分型缝贴到中板或底座。盒盖作为独立可移物。'
    elif row['family']=='room' and baked:
        rule='当前房间仅按名字给指定表面烘焙间接光。若将此布景移位或将抽屉/柜门做成活动件，移出对应固定光照后重新验光。'
    elif row['family']=='room' and key=='door':
        rule='门框固定，门扇的涂层、把手和观察窗随门轴。'
    elif row['family']=='room':
        rule='作为房间部件时沿自身根和局部边缘取样。该件没有 R08 静态间接光图绑定。'
    else:
        rule='随安装根或持有者变换，接缝/法线在模型局部表面取样。移除本件时，同件投射的接触阴影随之移除。'
    return {'attachment':rule,'r08Clips':clips(doc),'r08RoomLightmapSurfaces':baked}


def definition(asset_id):
    key=asset_id.split('/')[-1]
    definition_root=PROJECT/'shared-data/labware/definitions'
    candidates=[p for p in definition_root.glob(f'*/{key}/*.json') if p.stem.isdigit()]
    if not candidates:
        return None
    # Record all version identities, never select a newer geometry to drive the renderer.
    def order(p):
        return int(p.parent.parent.name),int(p.stem)
    versions=sorted(candidates,key=order)
    data=read(versions[-1])
    brand=data.get('brand',{})
    return {'candidateLoadName':key,'declaredBrand':brand.get('brand'),'listedBrandIds':brand.get('brandId',[]),
            'catalogVersions':[p.relative_to(PROJECT).as_posix() for p in versions]}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models',type=Path,help='R09 published GLBs. Also verify against adjacent assets-r09.json.')
    parser.add_argument('--output',type=Path,default=HERE/'catalog.json')
    args=parser.parse_args()
    reviews=read(HERE/'reviews.json')
    refs=read(HERE/'references.json')
    baseline=read(LAB/'assets-r08.json')['assets']
    expected_ids={r['id'] for r in baseline}
    assert len(expected_ids)==129 and expected_ids==set(reviews)
    actual=None
    if args.models:
        actual={r['id']:r for r in read(args.models.parent/'assets-r09.json')['assets']}
        if set(actual)!=expected_ids:
            raise ValueError('R09 manifest differs from source asset IDs')
    surfaces=read(LAB/'lab08/lighting/baked/surfaces.json')['objects']
    results=[]
    for index,row in enumerate(baseline):
        key=row['id']
        item=reviews[key]
        if any(r not in refs for r in item['references']):
            raise ValueError(f'{key} has an unknown reference')
        doc,sha,source_images=glb(LAB/row['model'])
        if sha!=row['sha256']:
            raise ValueError(f'R08 source differs for {key}')
        result={'index':index,'id':key,'title':row['title'],'family':row['family'],'role':row['role'],
                'model':row['model'],**item,'r08Sha256':sha,'r08UsedMaterials':bindings(doc),
                'motion':motion(row,doc,surfaces)}
        if info:=definition(key):
            result['definitionCandidate']=info
        if actual is not None:
            updated,revision,new_images=glb(args.models/(key+'.glb'))
            if revision!=actual[key]['sha256']:
                raise ValueError(f'R09 source differs for {key}')
            result['r09']={'sha256':revision,'glbChanged':revision!=sha,
                           **revision_details(doc,updated,source_images,new_images,actual[key])}
        results.append(result)
    report={'baseline':'9602641b354c4634766c5544b91238dc9e6afbb2','version':'R09',
            'scope':'R08 原模型逐件外观审查。R09 文件修订按发布字节独立核对。图片均非标定测色，资料未确认的颜色/工艺在备注中单列。',
            'counts':{'assets':len(results),'productGroups':len(set(r['productGroup'] for r in results)),
                      'referenceItems':len(refs),'evidenceScope':dict(collections.Counter(r['evidenceScope'] for r in results))},
            'references':refs,'assets':results}
    if actual is not None:
        report['counts']['revisedGlbs']=sum(r['r09']['glbChanged'] for r in results)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=1)+'\n')
    print(json.dumps(report['counts'],ensure_ascii=False))


if __name__=='__main__':
    main()
