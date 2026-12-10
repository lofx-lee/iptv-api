import contextlib
import gzip
import io
import pickle
import tempfile
import unittest
from pathlib import Path
from unittest.mock import PropertyMock, patch

import main  # Load the update modules before channel to avoid their existing import cycle.
import utils.channel as channel


class ChannelOriginTest(unittest.TestCase):
    def tearDown(self):
        channel.frozen_channels.clear()

    def test_cached_720p_source_is_available_for_supply(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            template = Path(temp_dir) / "demo.txt"
            cache = Path(temp_dir) / "cache.pkl.gz"
            template.write_text("央视频道,#genre#\nCCTV-2\n", encoding="utf-8")
            source = {
                "url": "http://example.com/cctv2.m3u8",
                "origin": "subscribe",
                "delay": 200,
                "speed": 1.0,
                "resolution": "1280x720",
            }
            ipv6_source = {
                **source,
                "url": "http://[2001:db8::2]/cctv2.m3u8",
                "resolution": "1920x1080",
            }
            with gzip.open(cache, "wb") as file:
                pickle.dump({"央视频道": {"CCTV-2": [source, ipv6_source]}}, file)

            with patch.object(channel, "resource_path", return_value=str(template)), patch.object(
                channel.constants, "cache_path", str(cache)
            ), patch.object(type(channel.config), "open_supply", new_callable=PropertyMock, return_value=True), patch.object(
                type(channel.config), "open_filter_resolution", new_callable=PropertyMock, return_value=True
            ), contextlib.redirect_stdout(io.StringIO()):
                items = channel.get_channel_items()

            self.assertEqual(items["央视频道"]["CCTV-2"][0]["url"], source["url"])
            self.assertNotIn(source["url"], channel.frozen_channels)

            with patch.object(channel, "resource_path", return_value=str(template)), patch.object(
                channel.constants, "cache_path", str(cache)
            ), patch.object(type(channel.config), "open_supply", new_callable=PropertyMock, return_value=False), patch.object(
                type(channel.config), "open_filter_resolution", new_callable=PropertyMock, return_value=True
            ), contextlib.redirect_stdout(io.StringIO()):
                items = channel.get_channel_items()

            self.assertEqual([item["url"] for item in items["央视频道"]["CCTV-2"]], [ipv6_source["url"]])
            self.assertIn(source["url"], channel.frozen_channels)

    def test_same_host_sources_keep_origin_and_urls(self):
        data = {}
        with patch.object(channel.ip_checker, "get_ipv_type", return_value="ipv4"), patch.object(
            channel.ip_checker, "get_ip", return_value=None
        ):
            channel.append_data_to_info_data(
                data,
                "央视频道",
                "CCTV-2",
                [{"url": "http://example.com/long-address", "origin": "subscribe"}],
            )
            channel.append_data_to_info_data(
                data,
                "央视频道",
                "CCTV-2",
                [{"url": "http://example.com/short", "origin": "subscribe"}],
            )
        sources = data["央视频道"]["CCTV-2"]
        self.assertEqual(
            [item["url"] for item in sources],
            ["http://example.com/long-address", "http://example.com/short"],
        )
        self.assertTrue(all(item["origin"] == "subscribe" for item in sources))

    def test_history_recovers_missing_source_origin(self):
        data = {}
        with patch.object(channel.ip_checker, "get_ipv_type", return_value="ipv4"), patch.object(
            channel.ip_checker, "get_ip", return_value=None
        ), contextlib.redirect_stdout(io.StringIO()):
            channel.append_old_data_to_info_data(
                data,
                "央视频道",
                "CCTV-2",
                [{"url": "http://example.com/cctv2.m3u8", "origin": None}],
            )
        self.assertEqual(data["央视频道"]["CCTV-2"][0]["origin"], "subscribe")


if __name__ == "__main__":
    unittest.main()
