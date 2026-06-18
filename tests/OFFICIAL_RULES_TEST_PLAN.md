# Official Rules Test Plan

This file tracks tests that protect the "official data is the only fact source" boundary.

Implemented executable coverage:

- Adapter stacking compatibility follows the child labware definition's `stackingOffsetWithLabware`.
- Lid compatibility data is audited from `compatibleParentLabware`, including cases where a broad `default` offset also exists.
- Tiprack lid compatibility data is audited from `compatibleParentLabware`.
- Legacy aliases cannot bypass official module or adapter compatibility in `InteractionPolicySystem`.

Pending once the main rules service exposes the required contract:

- Add an executable placement rule for `lid` entity kinds, then assert incompatible lids are rejected and hidden by UI policy.
- Split module results into `compatible` and `recommended` tiers instead of returning a flat candidate list.
- Assert recommended module choices against Protocol Designer's `RECOMMENDED_LABWARE_BY_MODULE`.
- Assert module allowlists against Protocol Designer's `COMPATIBLE_LABWARE_ALLOWLIST_BY_MODULE_TYPE`.
- Add Vacuum module staged rules for spacer, collar, dock, and labware placement.
- Add Flex Stacker rules for stack limits and recommended labware.
- Add 96-channel adapter visibility tests once pipette configuration is part of the world state.
- Add UI library tests for official category order, recommended-first grouping, and unavailable-item reason display.
