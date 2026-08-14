# -*- coding: utf-8 -*-
"""Tiled-VAE helper tests. No ComfyUI, no GPU: the wrapper is a proxy around
a fake VAE, and INPUT_TYPES is just a dict.
"""
import inspect
import unittest

from h3_multishot_utils import (
    H3InfiniteTakeSampler,
    H3MultishotMemorySampler,
    H3MultishotSampler,
    _TILED_VAE_SETTING_NAMES,
    _TiledVae,
    _maybe_tile_vae,
    _tiled_decode_kwargs,
    _tiled_vae_input_types,
)


WIDGET_NAMES = ("tiled_vae",) + _TILED_VAE_SETTING_NAMES


class FakeVae:
    def __init__(self, spatial=32, temporal=4):
        self.spatial = spatial
        self.temporal = temporal
        self.encode_calls = []
        self.decode_calls = []
        self.encode_tiled_calls = []
        self.decode_tiled_calls = []

    def spacial_compression_decode(self):
        return self.spatial

    def temporal_compression_decode(self):
        return self.temporal

    def encode(self, pixels):
        self.encode_calls.append(pixels)
        return ("enc", pixels)

    def decode(self, lat):
        self.decode_calls.append(lat)
        return ("dec", lat)

    def encode_tiled(self, pixels, **kwargs):
        self.encode_tiled_calls.append((pixels, kwargs))
        return ("enc_tiled", pixels, kwargs)

    def decode_tiled(self, lat, **kwargs):
        self.decode_tiled_calls.append((lat, kwargs))
        return ("dec_tiled", lat, kwargs)


class TiledVaeWidgetsTest(unittest.TestCase):
    def test_widget_defaults(self):
        w = _tiled_vae_input_types()
        self.assertEqual(tuple(w), WIDGET_NAMES)
        self.assertTrue(w["tiled_vae"][1]["default"])
        self.assertEqual(w["vae_tile_size"][1]["default"], 512)
        self.assertEqual(w["vae_tile_overlap"][1]["default"], 64)
        self.assertEqual(w["vae_temporal_size"][1]["default"], 64)
        self.assertEqual(w["vae_temporal_overlap"][1]["default"], 8)

    def test_widgets_are_last_on_every_sampler(self):
        for cls in (H3MultishotSampler, H3MultishotMemorySampler,
                    H3InfiniteTakeSampler):
            optional = cls.INPUT_TYPES()["optional"]
            names = list(optional)
            self.assertEqual(
                names[-len(WIDGET_NAMES):], list(WIDGET_NAMES),
                msg="%s must append tiled-VAE widgets last" % cls.__name__)

    def test_run_accepts_the_new_kwargs(self):
        for cls in (H3MultishotSampler, H3MultishotMemorySampler,
                    H3InfiniteTakeSampler):
            params = inspect.signature(cls.run).parameters
            for name in WIDGET_NAMES:
                self.assertIn(name, params, msg="%s.run missing %s"
                              % (cls.__name__, name))
                self.assertIsNotNone(params[name].default)
            self.assertIs(params["tiled_vae"].default, True)


class TiledVaeProxyTest(unittest.TestCase):
    def test_off_returns_the_original(self):
        vae = FakeVae()
        self.assertIs(_maybe_tile_vae(vae, tiled_vae=False), vae)

    def test_on_wraps(self):
        vae = FakeVae()
        wrapped = _maybe_tile_vae(vae, tiled_vae=True, tag="T")
        self.assertIsInstance(wrapped, _TiledVae)
        self.assertIs(wrapped._vae, vae)

    def test_encode_decode_pass_through_when_not_wrapped(self):
        vae = FakeVae()
        self.assertEqual(vae.encode("px"), ("enc", "px"))
        self.assertEqual(vae.decode("lat"), ("dec", "lat"))
        self.assertEqual(vae.encode_tiled_calls, [])
        self.assertEqual(vae.decode_tiled_calls, [])

    def test_wrapped_encode_uses_pixel_tiles(self):
        vae = FakeVae()
        wrapped = _TiledVae(vae, tile_size=512, overlap=64,
                            temporal_size=64, temporal_overlap=8, tag="T")
        out = wrapped.encode("px")
        self.assertEqual(out[0], "enc_tiled")
        self.assertEqual(vae.encode_calls, [])
        self.assertEqual(vae.encode_tiled_calls[0][1], {
            "tile_x": 512, "tile_y": 512, "overlap": 64,
            "tile_t": 64, "overlap_t": 8,
        })

    def test_wrapped_decode_divides_by_compression(self):
        vae = FakeVae(spatial=32, temporal=4)
        wrapped = _TiledVae(vae, tile_size=512, overlap=64,
                            temporal_size=64, temporal_overlap=8, tag="T")
        out = wrapped.decode("lat")
        self.assertEqual(out[0], "dec_tiled")
        self.assertEqual(vae.decode_calls, [])
        self.assertEqual(vae.decode_tiled_calls[0][1], {
            "tile_x": 16, "tile_y": 16, "overlap": 2,
            "tile_t": 16, "overlap_t": 2,
        })

    def test_overlap_clamp_matches_stock(self):
        vae = FakeVae(spatial=32, temporal=4)
        # overlap 200 with tile 512 is fine; overlap 200 with tile 256
        # must clamp to tile/4 = 64, then 64/32 = 2
        kwargs = _tiled_decode_kwargs(vae, 256, 200, 64, 8)
        self.assertEqual(kwargs["overlap"], 64 // 32)
        self.assertEqual(kwargs["tile_x"], 256 // 32)

    def test_non_temporal_vae_drops_frame_tiles(self):
        vae = FakeVae()
        vae.temporal_compression_decode = lambda: None
        kwargs = _tiled_decode_kwargs(vae, 512, 64, 64, 8)
        self.assertIsNone(kwargs["tile_t"])
        self.assertIsNone(kwargs["overlap_t"])
        self.assertEqual(kwargs["tile_x"], 16)

    def test_getattr_forwards(self):
        vae = FakeVae()
        vae.audio_sample_rate = 32000
        wrapped = _TiledVae(vae, tag="T")
        self.assertEqual(wrapped.audio_sample_rate, 32000)

    def test_legacy_encode_tiled_without_temporal_kwargs(self):
        class OldVae(FakeVae):
            def encode_tiled(self, pixels, tile_x=None, tile_y=None,
                             overlap=None):
                self.encode_tiled_calls.append(
                    (pixels, dict(tile_x=tile_x, tile_y=tile_y,
                                  overlap=overlap)))
                return ("enc_tiled_old", pixels)

        vae = OldVae()
        wrapped = _TiledVae(vae, tag="T")
        out = wrapped.encode("px")
        self.assertEqual(out[0], "enc_tiled_old")
        self.assertEqual(vae.encode_tiled_calls[0][1], {
            "tile_x": 512, "tile_y": 512, "overlap": 64,
        })


if __name__ == "__main__":
    unittest.main()
