import argparse
from contextlib import nullcontext
import json
import unittest
from unittest.mock import patch

import spawn


class RexSpawnTest(unittest.TestCase):
    def test_host_alias_resolves_to_rex_label(self):
        with patch.object(spawn, "rex_json", return_value={"hosts": [
            {"host": {"label": "Mac Mini"}},
        ]}):
            self.assertEqual(spawn.resolve_host("macmini"),
                             ("Mac Mini", ["rex", "-S", "Mac Mini"]))

    def test_remote_path_must_be_absolute(self):
        with self.assertRaisesRegex(RuntimeError, "绝对路径"):
            spawn.workspace("relative", True)
        self.assertEqual(spawn.workspace("/tmp/work/./repo", True),
                         ("/tmp/work/./repo", "/tmp/work/repo"))

    def test_reuses_rex_window_and_selects_client_without_touching_trust(self):
        args = argparse.Namespace(
            on="macmini", cwd="/tmp/project", project="PeakNode", name="mobile-build",
            session="session:abc", title="测试", task="任务\n含空格", resume="resume-id",
            program="/tmp/claude", background=False, client="client:123",
        )
        rex = ["rex", "-S", "Mac Mini"]
        responses = [
            {"host_id": "remote"}, {"host_id": "local"},
            {"sessions": []}, {"session_id": "session:abc"},
        ]
        with patch.object(spawn, "resolve_host", return_value=("Mac Mini", rex)), \
             patch.object(spawn, "rex_json", side_effect=responses), \
             patch.object(spawn, "session_lock", return_value=nullcontext()), \
             patch.object(spawn, "mesh_channel", return_value="plugin:mesh@sunkit"), \
             patch.object(spawn, "command", side_effect=[
                 json.dumps({"window_id": "window:def", "block_ids": ["block:xyz"]}),
                 "", "Quick safety check — Yes, I trust this folder",
             ]) as commands:
            result = spawn.run(args)
        launch, select, capture = [call.args[0] for call in commands.call_args_list]
        self.assertEqual(launch[:8],
                         rex + ["window", "new", "-s", "session:abc", "测试"])
        self.assertEqual(launch[-6:], ["/tmp/claude", "--resume", "resume-id",
                                      "任务\n含空格", "--channels", "plugin:mesh@sunkit"])
        self.assertIn("MESH_SESSION_NAME=mobile-build", launch)
        self.assertIn("--interactive", launch)
        self.assertEqual(select, rex + ["-C", "client:123", "do", "session.select",
                                       "session_id=session:abc", "window_id=window:def"])
        self.assertEqual(capture, rex + ["capture", "-b", "block:xyz", "--trim"])
        self.assertTrue(result["visible"])
        self.assertTrue(result["needs_user_action"])

    def test_remote_fallback_to_local_server_is_rejected(self):
        args = argparse.Namespace(on="macmini")
        with patch.object(spawn, "resolve_host", return_value=("Mac Mini", ["rex"])), \
             patch.object(spawn, "rex_json", return_value={"host_id": "local"}):
            with self.assertRaisesRegex(RuntimeError, "未切换"):
                spawn.run(args)


if __name__ == "__main__":
    unittest.main()
