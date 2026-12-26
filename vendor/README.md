# Closed files for the MT6582 chip

Graphics, sound, radio, camera and phone files that MediaTek and its suppliers give out only in compiled form. They are not under this repository's licence.

Except for `lineage-14.1/`, they come unchanged from [`android_vendor_highscreen_giraffe`](https://github.com/DeVviL/android_vendor_highscreen_giraffe), branch `lineage-15.1`, commit `df35c1455e1e7ca9ae88c256f7c504950449d990`. [`rom/assemble.py`](../rom/assemble.py) takes only what the tablet needs. Nothing here comes from a tablet's own storage.

`lineage-14.1/` holds five files of the same repository's branch `lineage-14.1`, commit `838c9c8c378945574a168dc74a6e9ffd54852357`. They are used instead of those with the same name:

| Files | Why the older ones |
|---|---|
| `libdpframework.so` | The picture scaler. The newer one needs a kernel interface (`/proc/mtk_cmdq`) that this kernel doesn't have |
| `lib3a.so`, `libfeatureio.so`, `libimageio.so`, `libimageio_plat_drv.so` | Camera. The newer ones need further files that were never published |

Three files are changed while building, by `rom/assemble.py`:

- `libcameracustom.so`, MediaTek's list of camera chips, gets the names of this tablet's chips and their direction (`patch_cameras`).
- `libMtkOmxVdec.so`, the video decoder, calls `rom/libcodecs` and hands over pictures that the GPU can read (`patch_decoder`).
- `libMtkOmxVenc.so`, the video encoder, refuses widths that it would damage (`ENCODER_CODE`).
