# Same pixel numbers, different rendered color

This is an original synthetic patch. Its stored RGB channels are #990000, but the embedded ICC matrix swaps red and green. A color-managed browser renders it green.

![A synthetic patch with a swapped-primary ICC profile](swapped.png)

```sh
blindsight examples/icc-color/swapped.png -m colors
# dominant: dark red #990000 (100%)

blindsight examples/icc-color/swapped.png -m colors --color-mode icc-srgb
# colors: embedded RGB ICC v4 converted to 8-bit sRGB ...
# dominant: green #009900 (100%)
```

The default describes decoded channel values; the explicit mode describes the bounded ICC-to-sRGB visual view. The source pixels are not rewritten. See the [profile limits](../../docs/reference/reading-images.md#profile-managed-colors). Regenerate the original example with make_example.py and Pillow ImageCms (the generated profile timestamp may differ).
