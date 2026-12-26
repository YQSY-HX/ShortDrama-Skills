import copy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "skills/episode-prompt/scripts"
sys.path.insert(0, str(ENGINE))
import storyboard as sb


class StoryTests(unittest.TestCase):
    def setUp(self):
        self.plan = sb.read_json(ROOT / "examples/末班之前/storyboard.json")
        self.moods = sb.read_json(ENGINE / "moods.json")
        self.a, self.b = self.plan["episodes"][0]["blocks"]
        self.c, self.d = self.plan["episodes"][1]["blocks"]

    def run_plan(self):
        return sb.compile_plan(self.plan, self.moods)

    def outputs(self):
        return sb.render(self.plan, self.moods, self.run_plan())

    def test_reference_files(self):
        files = self.outputs()
        base = ROOT / "examples/末班之前"
        for name, data in files.items():
            if name.endswith(".md"):
                target = base / ("声音.md" if "BGM" in name else name)
                self.assertEqual(target.read_text(encoding="utf-8-sig"), data)

    def test_cli_no_partial_output(self):
        import subprocess
        self.b["start"]["NORA"].update(left="-", right="WATCH")
        with tempfile.TemporaryDirectory() as tmp:
            bad, dest = Path(tmp) / "bad.json", Path(tmp) / "bad_out"
            bad.write_text(sb.json.dumps(self.plan), encoding="utf-8")
            res = subprocess.run([sys.executable, "-X", "utf8", str(ENGINE / "storyboard.py"),
                                  str(bad), "--out", str(dest)], capture_output=True)
            self.assertEqual(res.returncode, 2)
            self.assertIn(b"NORA.left", res.stderr)
            self.assertFalse(dest.exists())

    def test_snapshots(self):
        original = copy.deepcopy(self.plan)
        timeline = self.run_plan()
        self.assertEqual(len(timeline), 4)
        self.assertEqual([b["from_ms"] for b in timeline], [0, 6000, 0, 5000])
        for x, y in zip(timeline, timeline[1:]):
            self.assertEqual(x["end"], y["start"])
        self.assertEqual(self.plan, original)
        self.assertEqual(timeline[0]["start"]["NORA"]["left"], "-")

    def test_prompts(self):
        files = self.outputs()
        p = files["单集提示词/第1集.md"]
        self.assertEqual(p.count("承接状态："), 2)
        self.assertEqual(p.count("本段结束状态："), 2)
        self.assertIn("{{Mixed 3}}", p)
        self.assertIn("文字设定", p)
        self.assertIn("00:02.5", p)
        self.assertIn("00:06-00:12", p)
        self.assertIn("Don’t fix", p)
        self.assertNotIn("剪映", p)

    def test_bad_visual(self):
        self.a["shots"][0]["visual"] = "@TICKET 出现过早"
        with self.assertRaisesRegex(sb.PlanError, "S01 画面引用未出场"):
            self.run_plan()

    def test_mapping(self):
        p = self.outputs()["单集提示词/第1集.md"]
        self.assertIn("{{Mixed 1}} 主体1（Nora）", p)
        self.assertIn("主体1（Nora）用左手", p)
        self.assertNotIn("@NORA", p)

    def test_music(self):
        m = self.outputs()["第01-02集_BGM与音效建议.md"]
        for phrase in ["不换曲", "留白", "换曲", "对白期间压低", "0s-2.5s", "悬疑"]:
            self.assertIn(phrase, m)

    def test_changed_hand(self):
        self.b["start"]["NORA"].update(left="-", right="WATCH")
        with self.assertRaisesRegex(sb.PlanError, "B01 → B02.*NORA.left"):
            self.run_plan()

    def test_cross_episode(self):
        self.c["start"]["ROOM"]["light"] = "正午"
        with self.assertRaisesRegex(sb.PlanError, "B02 → B03.*ROOM.light"):
            self.run_plan()

    def test_declared_time_jump(self):
        self.d["start"]["ROOM"]["light"] = "正午"
        self.d["reasons"] = {"ROOM.light": "次日正午，字幕卡后重新建立光线"}
        self.assertIn("人工复核 ROOM.light", self.outputs()["切点核对.md"])

    def test_partial_exception(self):
        self.d["start"]["NORA"].update(pose="站立", position="门口")
        self.d["reasons"] = {"NORA.pose": "省略起身"}
        with self.assertRaisesRegex(sb.PlanError, "NORA.position"):
            self.run_plan()

    def test_stale_reason(self):
        self.d["reasons"] = {"NORA.pose": "次日"}
        with self.assertRaisesRegex(sb.PlanError, "多余"):
            self.run_plan()

    def test_scene_change(self):
        self.plan["assets"]["YARD"] = {"kind":"scene", "name":"院外"}
        self.d["start"]["YARD"] = self.d["start"].pop("ROOM")
        self.d["slots"].pop("ROOM")
        self.d["reasons"] = {"YARD":"切到院外", "ROOM":"离开修表铺"}
        self.assertEqual(self.run_plan()[-1]["boundary"], {"ROOM":"离开","YARD":"进入"})

    def test_unknown_asset(self):
        self.a["shots"][0]["changes"]["GHOST"] = {}
        with self.assertRaisesRegex(sb.PlanError, "未登记"):
            self.run_plan()

    def test_missing_hand(self):
        del self.b["start"]["NORA"]["left"]
        with self.assertRaisesRegex(sb.PlanError, "缺失字段"):
            self.run_plan()

    def test_ownership(self):
        self.b["start"]["NORA"]["right"] = "WATCH"
        with self.assertRaisesRegex(sb.PlanError, "重复持有"):
            self.run_plan()

    def test_dangling(self):
        self.b["shots"][0]["changes"]["WATCH"] = None
        with self.assertRaisesRegex(sb.PlanError, "未引用在场道具"):
            self.run_plan()

    def test_duplicate_slots(self):
        self.b["slots"]["WATCH"] = 1
        with self.assertRaisesRegex(sb.PlanError, "重复素材槽位"):
            self.run_plan()

    def test_action_replay(self):
        self.c["shots"][0]["finishes"] = "OpenOuter"
        with self.assertRaisesRegex(sb.PlanError, "重复完成"):
            self.run_plan()

    def test_reused_shot(self):
        self.d["shots"][0]["id"] = "S01"
        with self.assertRaisesRegex(sb.PlanError, "重复 ID"):
            self.run_plan()

    def test_too_long(self):
        self.plan["max_clip_ms"] = 5999
        with self.assertRaisesRegex(sb.PlanError, "超过片段上限"):
            self.run_plan()

    def test_duration_mismatch(self):
        self.b["shots"][0]["ms"] += 1
        with self.assertRaisesRegex(sb.PlanError, "时长不符"):
            self.run_plan()

    def test_speech(self):
        self.b["shots"][1]["dialogue"]["ms"] = 4001
        with self.assertRaisesRegex(sb.PlanError, "对白超时"):
            self.run_plan()

    def test_track(self):
        self.c["shots"][1]["cue"] = "续"
        with self.assertRaisesRegex(sb.PlanError, "停乐后"):
            self.outputs()

    def test_mood(self):
        self.c["shots"][1]["mood"] = "自定义"
        with self.assertRaisesRegex(sb.PlanError, "未配置情绪"):
            self.run_plan()

    def test_invalid_number(self):
        self.c["shots"][1]["ms"] = True
        with self.assertRaisesRegex(sb.PlanError, "整数"):
            self.run_plan()

    def test_duplicate_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "bad.json"
            f.write_text('{"n":1,"n":2}')
            with self.assertRaisesRegex(sb.PlanError, "重复 JSON"):
                sb.read_json(f)

    def test_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "试 跑"
            files = self.outputs()
            sb.publish(files, dest)
            sb.publish(files, dest)
            output = dest / "切点核对.md"
            output.write_text("已审核", encoding="utf-8")
            with self.assertRaisesRegex(sb.PlanError, "保留旧稿"):
                sb.publish(files, dest)
            self.assertEqual(output.read_text(encoding="utf-8"), "已审核")


if __name__ == "__main__":
    unittest.main()

