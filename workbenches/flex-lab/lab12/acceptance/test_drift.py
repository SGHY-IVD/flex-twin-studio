"""Regression probes for parts that previously passed a visual or metadata-only audit."""
import unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np

import check
import verify_official


class DriftTests(unittest.TestCase):
    def test_old_hex_depth_with_correct_shank(self):
        path = check.LAB / "caddies/Flex_Deck_Socket_Head.glb"
        bolt = check.triangles(check.read(path), {"Flex_Deck_Socket_Head"})
        check.screw_depth(bolt,0,0)
        y = bolt[:,:,1]
        y[np.isclose(y,check.HEAD_TOP-check.DRIVE_DEPTH,atol=.0001)] = check.HEAD_TOP-1.07
        with self.assertRaises(AssertionError):
            check.screw_depth(bolt,0,0)

    def test_retracted_shank_with_correct_hex(self):
        path = check.LAB / "caddies/Flex_Deck_Socket_Head.glb"
        bolt = check.triangles(check.read(path), {"Flex_Deck_Socket_Head"})
        bolt[:,:,1] = np.maximum(bolt[:,:,1],-6.35)
        with self.assertRaises(AssertionError):
            check.screw_depth(bolt,0,0)

    def test_same_workspace_shift_in_both_lods(self):
        def shifted(file):
            doc, binary = check.read(file)
            if "Temperature" in Path(file).name:
                node = doc["nodes"][check.locate(doc,"LABWARE_PLACEMENT_ORIGIN_ANCHOR")]
                node.setdefault("translation",[0,0,0])[0] += .001
            return doc,binary
        with patch.object(verify_official,"read",shifted), self.assertRaises(AssertionError):
            verify_official.audit(check.DECK)

    def test_rim_registration(self):
        path = check.LAB / "bare_host/GLB/Flex_Bare_Host_LOD1.glb"
        rim = np.asarray(check.opening())
        rim[0,0] += .4
        with self.assertRaisesRegex(ValueError,"rim wall"):
            check.host_interface(path,rim)


if __name__ == "__main__":
    unittest.main()
