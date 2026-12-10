/* Thin batch shim over libmypaint (brush engine): paints many strokes in one call onto a fresh transparent fixed-size surface and
 * returns premultiplied float RGBA. Used by engine/brush.py (ctypes). Build: tools/build_third_party.sh (builds libmypaint) + `make -C tools`.
 */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <mypaint-brush.h>
#include <mypaint-fixed-tiled-surface.h>
#include <mypaint-tiled-surface.h>

#define TS 64

int mp_paint(int W, int H, const char *brush_json, int nstrokes, int npts, const float *pts, const float *hsv, const float *rad, const float *opq,
             float dt, float *out)
{
    MyPaintFixedTiledSurface *fs = mypaint_fixed_tiled_surface_new(W, H);
    if (!fs) return -1;
    MyPaintSurface *surf = mypaint_fixed_tiled_surface_interface(fs);
    {   /* libmypaint's fixed surface starts opaque white (memset 255): clear every tile to transparent */
        MyPaintTiledSurface *ts0 = (MyPaintTiledSurface *)fs;
        int tw0 = (W + TS - 1) / TS, th0 = (H + TS - 1) / TS;
        for (int ty = 0; ty < th0; ty++)
            for (int tx = 0; tx < tw0; tx++) {
                MyPaintTileRequest rq;
                mypaint_tile_request_init(&rq, 0, tx, ty, 0);
                mypaint_tiled_surface_tile_request_start(ts0, &rq);
                memset(rq.buffer, 0, TS * TS * 4 * sizeof(uint16_t));
                mypaint_tiled_surface_tile_request_end(ts0, &rq);
            }
    }
    MyPaintBrush *b = mypaint_brush_new();
    if (!mypaint_brush_from_string(b, brush_json)) { mypaint_brush_unref(b); mypaint_surface_unref(surf); return -2; }
    for (int s = 0; s < nstrokes; s++) {
        mypaint_brush_set_base_value(b, MYPAINT_BRUSH_SETTING_COLOR_H, hsv[3 * s]);
        mypaint_brush_set_base_value(b, MYPAINT_BRUSH_SETTING_COLOR_S, hsv[3 * s + 1]);
        mypaint_brush_set_base_value(b, MYPAINT_BRUSH_SETTING_COLOR_V, hsv[3 * s + 2]);
        mypaint_brush_set_base_value(b, MYPAINT_BRUSH_SETTING_RADIUS_LOGARITHMIC, rad[s]);
        mypaint_brush_set_base_value(b, MYPAINT_BRUSH_SETTING_OPAQUE, opq[s]);
        mypaint_brush_reset(b);
        mypaint_brush_new_stroke(b);
        mypaint_surface_begin_atomic(surf);
        const float *p = pts + (size_t)s * npts * 3;
        mypaint_brush_stroke_to(b, surf, p[0], p[1], 0.0f, 0.0f, 0.0f, 10.0, 1.0f, 0.0f, 0.0f, 0);          /* jump to the start without ink */
        for (int k = 0; k < npts; k++)
            mypaint_brush_stroke_to(b, surf, p[3 * k], p[3 * k + 1], p[3 * k + 2], 0.0f, 0.0f, (double)dt, 1.0f, 0.0f, 0.0f, 0);
        mypaint_brush_stroke_to(b, surf, p[3 * (npts - 1)], p[3 * (npts - 1) + 1], 0.0f, 0.0f, 0.0f, (double)dt, 1.0f, 0.0f, 0.0f, 0);
        mypaint_surface_end_atomic(surf, NULL);
    }
    MyPaintTiledSurface *ts = (MyPaintTiledSurface *)fs;
    int tw = (W + TS - 1) / TS, th = (H + TS - 1) / TS;
    for (int ty = 0; ty < th; ty++)
        for (int tx = 0; tx < tw; tx++) {
            MyPaintTileRequest req;
            mypaint_tile_request_init(&req, 0, tx, ty, 1);
            mypaint_tiled_surface_tile_request_start(ts, &req);
            const uint16_t *buf = req.buffer;
            for (int y = 0; y < TS; y++) {
                int yy = ty * TS + y; if (yy >= H) break;
                for (int x = 0; x < TS; x++) {
                    int xx = tx * TS + x; if (xx >= W) break;
                    const uint16_t *px = buf + (y * TS + x) * 4;
                    float *o = out + ((size_t)yy * W + xx) * 4;
                    o[0] = px[0] / 32768.0f; o[1] = px[1] / 32768.0f; o[2] = px[2] / 32768.0f; o[3] = px[3] / 32768.0f;
                }
            }
            mypaint_tiled_surface_tile_request_end(ts, &req);
        }
    mypaint_brush_unref(b);
    mypaint_surface_unref(surf);
    return 0;
}
