"""Compare finished assemblies, in millimetres, with the supplied official Flex deck JSON."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from verify import HERE, triangles, y_hits
from shaker_glb import locate, read, worlds

CORNERS=('ORIGIN','FRONT_RIGHT','REAR_LEFT','REAR_RIGHT')


def device(mm):
    x,y,z=mm
    return np.array([x,-z,y])


def audit(reference):
    data=reference.read_bytes()
    deck=json.loads(data)
    cutouts={a['id']:np.array(a['position']) for a in deck['locations']['cutouts']}
    areas={a['id']:a for a in deck['locations']['addressableAreas']}
    fixtures={a['id']:a for a in deck['cutoutFixtures']}
    rows=[]
    for lod in (0,1):
        host,_=read(HERE.parent/f'bare_host/GLB/Flex_Bare_Host_LOD{lod}.glb')
        world=worlds(host)
        for cid,expected in cutouts.items():
            m=world[locate(host,cid.upper()+'_ANCHOR')]
            np.testing.assert_allclose(m[:3,:3],np.eye(3),atol=1e-7)
            np.testing.assert_allclose(device(m[:3,3]*1000),expected,rtol=0,atol=.001)
        for family,fixture,surface in [('Heater_Shaker_GEN1','heaterShakerModuleV1','THERMAL_INTERFACE_PAD_MESH'),
                                       ('Temperature_GEN2','temperatureModuleV2','THERMOELECTRIC_SURFACE_MESH')]:
            model=read(HERE/f'GLB/Flex_{family}_LOD{lod}.glb')
            w=worlds(model[0])
            pts=np.array([device(w[locate(model[0],'LABWARE_PLACEMENT_'+s+'_ANCHOR')][:3,3]*1000) for s in CORNERS])
            t=triangles(model,{surface})
            for cid in fixtures[fixture]['mayMountTo']:
                area,=fixtures[fixture]['providesAddressableAreas'][cid]
                a=areas[area]
                box=a['boundingBox']
                width,depth=box['xDimension'],box['yDimension']
                origin=cutouts[cid]+a['offsetFromCutoutFixture']
                corners=np.array([[0,0,0],[width,0,0],[0,depth,0],[width,depth,0]])
                mounted=pts.copy()
                if a['orientation']=='right':
                    mounted[:,:2]=[width,depth]-mounted[:,:2]
                    mounted=mounted[::-1]
                err=np.max(np.abs(mounted+cutouts[cid]-(origin+corners)))
                height=a['offsetFromCutoutFixture'][2]
                heights=[y_hits(t,x,z).max() for x,z in [(32.1,-36.2),(64.2,-25.1),(95.1,-57.2)]]
                assert err<.001 and max(abs(np.array(heights)-height))<.001
                rows.append(dict(lod=lod,fixture=fixture,cutout=cid,workspaceOriginDeviceMm=origin.tolist(),
                                 workspaceWidthDepthMm=[width,depth],maxCornerErrorMm=float(err),meshLandingsMm=heights))
    return dict(officialDeck='Opentrons/opentrons:shared-data/deck/definitions/5/ot3_standard.json',
                blobSHA1=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest(),
                deckCornerRelativeToRobotMm=deck['cornerOffsetFromOrigin'],hostCutoutsPerLOD=len(cutouts),cases=rows)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('deck',type=Path);cli.add_argument('report',type=Path)
    a=cli.parse_args()
    a.report.write_text(json.dumps(audit(a.deck),indent=2)+'\n')
