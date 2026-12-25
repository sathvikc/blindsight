# Inspect a later animation frame

This generated status animation has a QR code only on decoder frame 2.

```bash
blindsight examples/animation-frames/status.gif -m codes -f json
blindsight examples/animation-frames/status.gif --frame-index 2 -m codes -f json
```

The first command returns zero decoded codes. The second returns `{"type":"QR","value":"FRAME-ONLY-2468"}`; the source-frame notice records decoder index 2, not the entire animation. Both OpenCV and optional ZXing verified that exact result.

![The actual independently decoded frame 2, with a visible QR code](frame-2.png)

Use the same frame index when inspecting a region of an animated source. Later-frame selection supports GIF and WebP only; APNG decoder index zero is described and explicitly identified if it is a fallback image. See [the frame contract](../../docs/reference/reading-images.md#animated-raster-frames).
