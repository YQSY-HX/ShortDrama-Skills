"""ShortDrama Skills 0.2.0: offline storyboard validation and rendering."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import tempfile


class PlanError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise PlanError(message)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"重复 JSON 键 {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)


def obj(value, where, required="", optional=""):
    require(isinstance(value, dict), f"{where} 应为对象")
    if required:
        missing = set(required.split()) - value.keys()
        extra = value.keys() - set((required + " " + optional).split())
        require(not missing and not extra,
                f"{where} 缺失字段 {sorted(missing)}，未知字段 {sorted(extra)}")
    return value


def sequence(value, where):
    require(isinstance(value, list) and value, f"{where} 应为非空数组")
    return value


def text(value, where):
    require(isinstance(value, str) and value.strip() and not re.search(r"[\r\n|]", value),
            f"{where} 需要非空单行文本，不能含表格分隔符")
    return value


def number(value, where, low=1, high=86400000):
    require(type(value) is int and low <= value <= high, f"{where} 需为 {low} 到 {high} 之间的整数")
    return value


def key_id(value, where):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", value),
            f"{where} 无效 ID {value!r}")
    return value


# Seconds are formatted only on output. Integer milliseconds avoid cumulative rounding.
def sec(ms):
    return f"{ms // 1000}.{ms % 1000:03d}".rstrip("0").rstrip(".")


def clock(ms):
    minutes, rest = divmod(ms, 60000)
    suffix = f".{rest % 1000:03d}".rstrip("0") if rest % 1000 else ""
    return f"{minutes:02d}:{rest // 1000:02d}{suffix}"


FIELDS = {
    "scene": "light ambience axis condition",
    "character": "position pose gaze left right phase appearance",
    "prop": "condition",
}
LABEL = dict(light="光线", ambience="底声", axis="轴线", condition="状态", position="位置",
             pose="姿态", gaze="视线", left="左手", right="右手", phase="动作进度", appearance="外观")


def check_state(state, assets, where):
    """Only active entities are listed. Ownership is derived from hand slots."""
    obj(state, where)
    scenes = []
    owners = {}
    for name, record in state.items():
        require(name in assets, f"{where} 未登记资产 {name}")
        kind = assets[name]["kind"]
        if kind == "scene":
            scenes.append(name)
        obj(record, f"{where}.{name}", FIELDS[kind])
        for field, value in record.items():
            path = f"{name}.{field}"
            text(value, f"{where} {path}")
            if field in ("left", "right") and value != "-":
                require(value in state and assets.get(value, {}).get("kind") == "prop",
                        f"{where} {path} 未引用在场道具 {value}")
                require(value not in owners, f"{where} {value} 被重复持有 {owners.get(value)} / {path}")
                owners[value] = path
    require(len(scenes) == 1, f"{where} 必须恰有一个场景")


def differences(before, after):
    result = {}
    for name in sorted(before.keys() | after.keys()):
        if name not in before or name not in after:
            result[name] = "进入" if name in after else "离开"
        else:
            for field in sorted(after[name]):
                old, new = before[name][field], after[name][field]
                if old != new:
                    result[f"{name}.{field}"] = f"{old} → {new}"
    return result


def advance(state, patch, assets, where):
    # Never mutate the previous snapshot. A null record removes an entity.
    updated = state.copy()
    for name, values in obj(patch, where).items():
        require(name in assets, f"{where} 未登记资产 {name}")
        if values is None:
            require(name in state, f"{where} 无法移除不在场资产 {name}")
            del updated[name]
        else:
            updated[name] = {**state.get(name, {}), **obj(values, where)}
    check_state(updated, assets, where)
    return updated


def handoff(before, start, reasons, where):
    obj(reasons, where)
    delta = differences(before, start)
    for field, change in delta.items():
        require(field in reasons, f"{where} 未解释跳变 {field} {change}")
        text(reasons[field], f"{where} {field} 转场原因")
    require(reasons.keys() == delta.keys(), f"{where} 多余的转场说明 {sorted(reasons.keys() - delta.keys())}")
    return delta


ASSET_TOKEN = re.compile(r"@([A-Za-z][A-Za-z0-9_-]*)")


def compile_plan(plan, moods):
    obj(plan, "计划", "version style language max_clip_ms assets episodes")
    require(plan["version"] == "0.2.0", "不支持的分镜版本")
    for field in ("style", "language"):
        text(plan[field], field)
    limit = number(plan["max_clip_ms"], "max_clip_ms")
    assets = obj(plan["assets"], "assets")
    for name, asset in assets.items():
        key_id(name, "assets")
        obj(asset, name, "kind name")
        text(asset["name"], name)
        require(text(asset["kind"], name) in FIELDS, f"{name} 资产类型无效")
    obj(moods, "情绪表")
    for mood, cue in moods.items():
        text(mood, "情绪")
        obj(cue, mood, "search avoid")
        for field in cue:
            text(cue[field], mood)

    ids, completed = set(), set()
    timeline = []
    prev = None
    episodes = sequence(plan["episodes"], "episodes")
    require(len(episodes) <= 999, "最多支持 999 集")
    for ep, episode in enumerate(episodes, 1):
        obj(episode, f"第{ep}集", "title duration_ms blocks")
        text(episode["title"], "title")
        expected = number(episode["duration_ms"], "duration_ms")
        cursor = 0
        for block in sequence(episode["blocks"], "blocks"):
            obj(block, "片段", "id start shots", "reasons slots")
            bid = key_id(block["id"], "片段")
            require(bid not in ids, f"重复 ID {bid}")
            ids.add(bid)
            start = state = block["start"]
            check_state(start, assets, bid)
            reasons = block.get("reasons", {})
            before = prev["end"] if prev else start
            edge = f"{prev['id'] if prev else '开场'} → {bid}"
            delta = handoff(before, start, reasons, edge)
            begin = cursor
            refs = list(state)
            shots = []
            for shot in sequence(block["shots"], bid):
                obj(shot, bid, "id ms camera visual sound mood intensity cue changes",
                    "dialogue finishes")
                sid = key_id(shot["id"], bid)
                require(sid not in ids, f"重复 ID {sid}")
                ids.add(sid)
                duration = number(shot["ms"], sid)
                for field in ("camera", "visual", "sound", "mood", "cue"):
                    text(shot[field], f"{sid}.{field}")
                number(shot["intensity"], sid, 1, 10)
                require(shot["mood"] in moods, f"{sid} 未配置情绪 {shot['mood']}")
                require(shot["cue"] in ("起", "续", "停", "换"), f"{sid} 无效音乐动作")
                require(cursor or shot["cue"] != "续", f"{sid} 集首不能续用未建立的配乐")
                if "finishes" in shot:
                    event = key_id(shot["finishes"], sid)
                    require(event not in completed, f"{sid} 重复完成动作 {event}")
                    completed.add(event)
                nxt = advance(state, shot["changes"], assets, sid)
                for key in ASSET_TOKEN.findall(shot["visual"]):
                    require(key in state or key in nxt, f"{sid} 画面引用未出场资产 {key}")
                refs.extend(k for k in nxt if k not in refs)
                if "dialogue" in shot:
                    line = obj(shot["dialogue"], sid, "speaker words tone ms")
                    for field in ("speaker", "words", "tone"):
                        text(line[field], sid)
                    who = line["speaker"]
                    require(who == "OS" or (who in state.keys() | nxt.keys() and
                            assets[who]["kind"] == "character"), f"{sid} 说话人不在场 {who}")
                    require(number(line["ms"], sid) <= duration, f"{sid} 对白超时")
                shots.append({**shot, "from_ms": cursor, "to_ms": cursor + duration,
                              "delta": differences(state, nxt)})
                cursor += duration
                state = nxt
            require(cursor - begin <= limit, f"{bid} 超过片段上限，按稳定动作节点重新分段")
            slots = obj(block.get("slots", {}), bid)
            for name, slot in slots.items():
                require(name in refs, f"{bid} 素材槽引用了不在场资产 {name}")
                number(slot, f"{bid} 槽位", 1, 999)
            require(len(slots) == len(set(slots.values())), f"{bid} 重复素材槽位")
            refs.sort(key=lambda key: slots.get(key, 1000))
            prev = dict(id=bid, slots=slots, episode=ep, from_ms=begin, to_ms=cursor,
                        refs=refs, start=start, end=state, shots=shots,
                        boundary=delta, reasons=reasons)
            timeline.append(prev)
        require(cursor == expected, f"第{ep}集时长不符，预期 {expected} ms，实际 {cursor} ms")
    return timeline

def describe(state, assets, names=None):
    names = names or {}
    def label(field, value):
        if field in ("left", "right"):
            value = "空" if value == "-" else assets[value]["name"]
        return LABEL[field] + "=" + value

    return "；".join(names.get(k, f"{assets[k]['name']}({k})") + " " + "，".join(
        label(field, record[field]) for field in FIELDS[assets[k]["kind"]].split())
        for k, record in state.items())


def prompt(block, plan):
    assets = plan["assets"]
    start = block["from_ms"]
    parts, names = [], {}
    for i, key in enumerate(block["refs"], 1):
        slot = block["slots"].get(key)
        source = "{{Mixed " + str(slot) + "}}" if slot else "文字设定"
        names[key] = f"主体{i}（{assets[key]['name']}）"
        parts.append(f"{source} {names[key]}")
    mapping = "，".join(parts)
    lines = [f"### 【{clock(start)}-{clock(block['to_ms'])}】", mapping,
             "承接状态：" + describe(block["start"], assets, names),
             "参考上述主体，" + plan["style"] + "。从此刻继续，已完成动作不重演。"]
    for i, s in enumerate(block["shots"], 1):
        line = s.get("dialogue")
        visual = ASSET_TOKEN.sub(lambda m: names[m[1]], s["visual"])
        dialogue = ""
        if line:
            speaker = names[line["speaker"]] if line["speaker"] != "OS" else "旁白"
            dialogue = f" {plan['language']}，{speaker}（{line['tone']}）：“{line['words']}”。"
        lines += [f"镜头{i}【{clock(s['from_ms']-start)}-{clock(s['to_ms']-start)}】",
                  f"{s['camera']}。{visual}{dialogue} 同期声：{s['sound']}。",
                  "要求：无字幕，无背景音乐，保持身份、动作方向及道具归属，避免瞬移。"]
    lines += ["本段结束状态：" + describe(block["end"], assets, names), "全局风格：" + plan["style"]]
    return "\n\n".join(lines)


def render(plan, moods, timeline):
    count = len(plan["episodes"])
    audio = ["# 剪映配乐与音效建议", "时间来自分镜预估，未实测成片。按画面事件定位，关键词仅供试搜。"]
    review = ["# 切点核对", "结构检查通过。以下均为预期状态，待对照片段末帧和下一段首帧。",
              "核对持物、轴线、光线与动作进度，记录一致、冲突、不可见或不适用。"]
    files = {"timeline.json": json.dumps({"version": plan["version"], "assets": plan["assets"],
                                         "blocks": timeline}, ensure_ascii=False, indent=2)}
    prev = None
    for ep, episode in enumerate(plan["episodes"], 1):
        audio += [f"\n## 第{ep:02d}集：{episode['title']}（{sec(episode['duration_ms'])}s）",
                  "", "| 时间 | 剧情节点 | 情绪 | 剪映搜索与处理 | 音效 |", "|---|---|---|---|---|"]
        prompts = []
        track = None
        last_intensity = None
        for b in (x for x in timeline if x["episode"] == ep):
            prompts.append(prompt(b, plan))
            if prev:
                review += [f"\n## {prev['id']} → {b['id']} · 第{ep}集 {clock(b['from_ms'])}",
                           f"\n上一镜：{prev['shots'][-1]['visual']}",
                           "\n交接：" + describe(prev["end"], plan["assets"])]
                for key, value in b["boundary"].items():
                    review.append(f"\n- 人工复核 {key} {value}。原因：{b['reasons'][key]}")
                if not b["boundary"]:
                    review.append("\n- 起始状态与上段结束状态逐项一致。")
                review.append(f"\n下一镜：{b['shots'][0]['visual']}")
                a, c = prev["shots"][-1], b["shots"][0]
                if a["camera"] == c["camera"]:
                    review.append("\n- 机位描述相同，请检查是否出现无意跳切。")
                review.append("\n- [ ] 已看片。差异与处理：________")
            prev = b
            for s in b["shots"]:
                level, mood, cue = s["intensity"], s["mood"], s["cue"]
                if cue == "停":
                    track = None
                    advice = "撤乐留白，保留同期声"
                elif cue == "续":
                    require(track is not None, f"{s['id']} 停乐后不能直接续")
                    direction = "推高" if level > last_intensity else "减弱" if level < last_intensity else "维持"
                    advice = f"沿用{track}，{direction}，不换曲"
                else:
                    require((cue == "起") == (track is None), f"{s['id']} 请检查起乐与换曲")
                    track = mood
                    profile = moods[mood]
                    advice = f"{'淡入' if cue == '起' else '转场换曲'}，试搜 {profile['search']}，避开{profile['avoid']}"
                if s.get("dialogue") and track:
                    advice += "，对白期间压低"
                last_intensity = level
                event = ASSET_TOKEN.sub(lambda m: plan["assets"][m[1]]["name"], s["visual"])
                audio.append(f"| {sec(s['from_ms'])}s-{sec(s['to_ms'])}s | {s['id']} {event} | "
                             f"{mood} {level}/10 | {advice} | {s['sound']} |")
        files[f"单集提示词/第{ep}集.md"] = "\n\n---\n\n".join(prompts)
    files[f"第01-{count:02d}集_BGM与音效建议.md"] = "\n".join(audio)
    files["切点核对.md"] = "\n".join(review)
    return {k: v.rstrip("\n") + "\n" if k.endswith(".md") else v for k, v in files.items()}


def publish(files, dest):
    # Never replace a reviewed file, even when only one differs.
    if dest.exists():
        for name, value in files.items():
            path = dest / name
            require(path.is_file() and path.read_bytes() == value.encode("utf-8"),
                    f"输出目录存在差异 {name}，请用新目录以保留旧稿")
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp) / "draft"
        for name, value in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value.encode("utf-8"))
        os.rename(folder, dest)


def main():
    parser = argparse.ArgumentParser(description="离线检查分镜、生成独立片段提示词与剪映配乐建议")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, help="不指定时只校验")
    parser.add_argument("--moods", type=Path, default=Path(__file__).with_name("moods.json"))
    args = parser.parse_args()
    try:
        plan, moods = read_json(args.plan), read_json(args.moods)
        timeline = compile_plan(plan, moods)
        files = render(plan, moods, timeline)
        if args.out:
            publish(files, args.out)
        print(f"通过 · {len(plan['episodes'])} 集 / {len(timeline)} 段 / "
              f"{sum(len(b['shots']) for b in timeline)} 镜 / {len(timeline)-1} 个切点 · "
              f"{args.out or '仅检查'}")
    except (OSError, ValueError) as exc:
        print(f"检查失败：{exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

