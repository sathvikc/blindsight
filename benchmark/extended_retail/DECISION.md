# Development decision (before confirmation)

No runtime proposal. No independently licensed real UPC-E product-label
photographs were established. The EAN-8 corpus candidate's record states
CC BY 4.0 but some sampled individual images contain obvious third-party
stock-watermark marks, so individual rights are not established. Exclude
that archive entirely from evaluation. See the final report for provenance.

Development on frozen synthetic inputs: standalone EAN-8 0/12 to 11/12
strict; UPC-E 0/12 to 12/12 typed expanded-text matches (0 strict);
mixed 8/16 to 16/16 representation matches; all malformed and negative
controls had no returns in either arm. Those are synthetic and limited.
The predeclared real-photo gate is unmet. Keep 0.7.4 and all existing
default behavior; run exactly the already frozen confirmation filter once
for the report, without modification or further tuning.
