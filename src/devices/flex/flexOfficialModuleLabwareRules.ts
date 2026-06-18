export type FlexModuleCompatibilityKey =
  | 'temperatureModuleType'
  | 'magneticModuleType'
  | 'thermocyclerModuleType'
  | 'heaterShakerModuleType'
  | 'magneticBlockType'
  | 'absorbanceReaderType'
  | 'flexStackerModuleType'
  | 'vacuumModuleType'
  | 'vacuumModuleTypeWithLabware'

export const PLATE_READER_MAX_LABWARE_Z_MM = 16

// Source: opentrons-source/protocol-designer/src/utils/labwareModuleCompatibility.ts
export const FLEX_MODULE_COMPATIBLE_LABWARE_ALLOWLIST: Record<FlexModuleCompatibilityKey, readonly string[]> = {
  temperatureModuleType: [
    'eppendorf_6_wellplate_16.8ml_flat',
    'agilent_24_wellplate_10ml_flat',
    'corning_6_wellplate_16.8ml_flat',
    'corning_12_wellplate_6.9ml_flat',
    'corning_24_wellplate_3.4ml_flat',
    'corning_48_wellplate_1.6ml_flat',
    'corning_96_wellplate_360ul_flat',
    'corning_384_wellplate_112ul_flat',
    'biorad_96_wellplate_200ul_pcr',
    'opentrons_24_aluminumblock_generic_2ml_screwcap',
    'opentrons_96_aluminumblock_generic_pcr_strip_200ul',
    'usascientific_12_reservoir_22ml',
    'usascientific_96_wellplate_2.4ml_deep',
    'agilent_1_reservoir_290ml',
    'axygen_1_reservoir_90ml',
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'nest_96_wellplate_200ul_flat',
    'opentrons_24_aluminumblock_nest_1.5ml_screwcap',
    'opentrons_24_aluminumblock_nest_1.5ml_snapcap',
    'opentrons_24_aluminumblock_nest_2ml_screwcap',
    'opentrons_24_aluminumblock_nest_2ml_snapcap',
    'opentrons_24_aluminumblock_nest_0.5ml_screwcap',
    'opentrons_96_well_aluminum_block',
    'opentrons_aluminum_flat_bottom_plate',
    'opentrons_96_deep_well_temp_mod_adapter',
  ],
  magneticModuleType: [
    'biorad_96_wellplate_200ul_pcr',
    'usascientific_96_wellplate_2.4ml_deep',
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'nest_96_wellplate_2ml_deep',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
  thermocyclerModuleType: [
    'biorad_96_wellplate_200ul_pcr',
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
  heaterShakerModuleType: [
    'opentrons_96_deep_well_adapter',
    'opentrons_96_flat_bottom_adapter',
    'opentrons_96_pcr_adapter',
    'opentrons_universal_flat_adapter',
    'opentrons_universal_flat_adapter_type_b',
  ],
  magneticBlockType: [
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'nest_96_wellplate_2ml_deep',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
    'armadillo_96_wellplate_200ul_pcr_full_skirt',
    'biorad_96_wellplate_200ul_pcr',
  ],
  absorbanceReaderType: [
    'opentrons_flex_lid_absorbance_plate_reader_module',
  ],
  flexStackerModuleType: [
    'opentrons_flex_96_filtertiprack_1000ul',
    'opentrons_flex_96_filtertiprack_200ul',
    'opentrons_flex_96_filtertiprack_50ul',
    'opentrons_flex_96_tiprack_1000ul',
    'opentrons_flex_96_tiprack_200ul',
    'opentrons_flex_96_tiprack_50ul',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
    'biorad_96_wellplate_200ul_pcr',
    'biorad_384_wellplate_50ul',
    'corning_24_wellplate_3.4ml_flat',
    'nest_96_wellplate_2ml_deep',
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'nest_96_wellplate_200ul_flat',
    'opentrons_tough_12_reservoir_22ml',
    'opentrons_tough_1_reservoir_300ml',
    'opentrons_tough_4_reservoir_72ml',
  ],
  vacuumModuleType: [
    'opentrons_vacuum_module_spacer_thingamajig',
    'opentrons_vacuum_module_gen1_collar_tall',
    'opentrons_vacuum_module_gen1_collar_short',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
  vacuumModuleTypeWithLabware: [
    'opentrons_vacuum_module_gen1_collar_tall',
    'opentrons_vacuum_module_gen1_collar_short',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
}

// Source: opentrons-source/protocol-designer/src/pages/Designer/DeckSetup/constants.ts
export const FLEX_MODULE_RECOMMENDED_LABWARE: Record<FlexModuleCompatibilityKey, readonly string[]> = {
  temperatureModuleType: [
    'opentrons_24_aluminumblock_generic_2ml_screwcap',
    'opentrons_96_well_aluminum_block',
    'opentrons_96_aluminumblock_generic_pcr_strip_200ul',
    'opentrons_24_aluminumblock_nest_1.5ml_screwcap',
    'opentrons_24_aluminumblock_nest_1.5ml_snapcap',
    'opentrons_24_aluminumblock_nest_2ml_screwcap',
    'opentrons_24_aluminumblock_nest_2ml_snapcap',
    'opentrons_24_aluminumblock_nest_0.5ml_screwcap',
    'opentrons_aluminum_flat_bottom_plate',
    'opentrons_96_deep_well_temp_mod_adapter',
  ],
  magneticModuleType: [
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'nest_96_wellplate_2ml_deep',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
  thermocyclerModuleType: [
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
  heaterShakerModuleType: [
    'opentrons_96_deep_well_adapter',
    'opentrons_96_flat_bottom_adapter',
    'opentrons_96_pcr_adapter',
    'opentrons_universal_flat_adapter',
    'opentrons_universal_flat_adapter_type_b',
  ],
  magneticBlockType: [
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'nest_96_wellplate_2ml_deep',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
  absorbanceReaderType: ['nest_96_wellplate_200ul_flat'],
  flexStackerModuleType: [
    'opentrons_flex_96_filtertiprack_1000ul',
    'opentrons_flex_96_filtertiprack_200ul',
    'opentrons_flex_96_filtertiprack_50ul',
    'opentrons_flex_96_tiprack_1000ul',
    'opentrons_flex_96_tiprack_200ul',
    'opentrons_flex_96_tiprack_50ul',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
    'biorad_96_wellplate_200ul_pcr',
    'biorad_384_wellplate_50ul',
    'corning_24_wellplate_3.4ml_flat',
    'nest_96_wellplate_2ml_deep',
    'nest_96_wellplate_100ul_pcr_full_skirt',
    'nest_96_wellplate_200ul_flat',
    'opentrons_tough_12_reservoir_22ml',
    'opentrons_tough_1_reservoir_300ml',
    'opentrons_tough_4_reservoir_72ml',
  ],
  vacuumModuleType: [
    'opentrons_vacuum_module_spacer_thingamajig',
    'opentrons_vacuum_module_gen1_collar_tall',
    'opentrons_vacuum_module_gen1_collar_short',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
  vacuumModuleTypeWithLabware: [
    'opentrons_vacuum_module_gen1_collar_tall',
    'opentrons_vacuum_module_gen1_collar_short',
    'opentrons_96_wellplate_200ul_pcr_full_skirt',
  ],
}
