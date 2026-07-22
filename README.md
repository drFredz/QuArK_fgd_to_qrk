# QuArK FGD to QRK

Convert Valve-style FGD entity definition files into QuArK QRK entity files.

Originally written for Kingpin: Life of Crime, but may also work with other games that use FGD files.

Features

- Parses @PointClass
- Parses @SolidClass
- Parses @BaseClass
- Supports inherited base classes
- Supports entity properties
- Supports choices
- Supports spawnflags and flags
- Supports entity descriptions
- Supports bounding boxes
- Supports studio model definitions
- Generates Toolbox Folders
- Generates Point (:e) and Brush (:b) entities
- Generates Entity Forms (:form)

Known Limitations

- mdlskin generation is not currently implemented.
- Brush entities are generated with t_triggerpoly=!.
- Point entities are generated with origin = "0 0 0".
- Single-model studio() definitions are converted to mdl.
- Multi-model studio() definitions are converted to a model selection list.
- Some QuArK-specific features cannot be inferred from FGD files and may require manual editing.

Usage

    python3 quark_fgd_to_qrk.py

Place your FGD file in the same directory as:

    kingpin.fgd

The script generates:

    KPEntities.qrk

Notes

- Brush entities are generated with t_triggerpoly=!
- Point entities are generated with origin = "0 0 0"
- Single-model studio() definitions are converted to mdl
- Multi-model studio() definitions are converted to a model selection list
- Some QuArK-specific features cannot be inferred from FGD files and may require manual editing

Tested With

- QuArK 6.6
- Kingpin: Life of Crime
