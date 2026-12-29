# Extended module development (v2.1 engineering)

This branch is not connected to the live HamHub flasher. It uses a separate 16-bit profile and manifest so existing cached v2.0 images remain unmodified.

| Request | Implementation and qualification |
|---|---|
| Satellite tracker | Existing donor SATELLITE_TLE, requiring GPS and debug link; pass prediction, sky plot, Doppler and TLE store; not SGP4. Upload fresh TLEs with the corresponding donor utility; check storage and physical behavior before flashing. |
| GPS repeater finder | Independently gated existing nearby UI; requires GPS/APRS RX and a codeplug containing located channels. Current/all zones, 25-500 km, up to 16 matches. No live database download. |
| P25 Phase II | Donor's upper-layer decoder exists, but its documented DM32 RF physical layer is missing; not a selectable radio mode. |
| TETRA | No verified radio implementation or supported RF physical layer identified in pinned source. |
| APRS Maps | APRS station/frame display is not a street map; an offline map/relative position UI and data pipeline need separate implementation. |
| POCSAG decoder | Existing FrankenFox BCH/parity and bit-frame decoder is exercised using host synthetic fixtures. No RF bit recovery or on-radio message UI yet. |

The default experimental profile adds GPS, APRS, Satellite and Nearby channels. The build runs actual native memory/stack gates, satellite host tests and POCSAG host fixture. A matching simulator is generated and hashed. Do not flash until bench validation and the new manifest-aware flasher integration are complete. No changes to the current live version.
