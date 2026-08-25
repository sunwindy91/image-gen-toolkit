#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
通用生图工具（dall-e-3 / gpt-4o-image via openai-next）
================================================
用法（任何 agent 或人调用，均无需接触 key）：
  python gen_image.py --prompt "一只戴眼镜的橘猫" [--size 1024x1792] [--model gpt-4o-image] [--user cursor] [--count 3]
  python gen_image.py --usage [--user xx]      # 查询用量统计（次数/费用汇总）

Key 只从 ~/.codex/auth.json 读取，脚本内不硬编码、不打印、不落盘。
每次成功生成自动记录到 生成图片库/_usage/usage.jsonl（审计）。
"""
import argparse, base64, datetime, json, os, re, sys, urllib.request
from PIL import Image

# 输出目录：默认放在脚本同级的 生成图片库/；可用环境变量 GENIMAGE_ROOT 覆盖
ARCHIVE_ROOT = os.environ.get("GENIMAGE_ROOT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "生成图片库")
USAGE_LOG = os.path.join(ARCHIVE_ROOT, "_usage", "usage.jsonl")

API_URL = os.environ.get("GENIMAGE_API_URL") or "https://api.openai-next.com/v1/images/generations"

# 每张费用估算（人民币；openai-next 为第三方中转，按官方价估算，仅用于记账）
MODEL_PRICES = {
    "dall-e-3":     {"1024x1024": 0.35, "1024x1792": 0.70, "1792x1024": 0.70},
    "gpt-4o-image": {"1024x1024": 0.45, "1024x1792": 0.90, "1792x1024": 0.90},
    "dall-e-2":     {"1024x1024": 0.10},
}

def load_key():
    """优先读环境变量 OPENAI_API_KEY（或 OPENAI_NEXT_KEY）；
    兼容 fallback：~/.codex/auth.json（若存在，且其中含 OPENAI_API_KEY 字段）。"""
    for name in ("OPENAI_API_KEY", "OPENAI_NEXT_KEY"):
        v = os.environ.get(name)
        if v:
            return v
    auth_path = os.path.expanduser("~/.codex/auth.json")
    if os.path.exists(auth_path):
        try:
            with open(auth_path, encoding="utf-8") as f:
                auth = json.load(f)
            key = auth.get("OPENAI_API_KEY") or auth.get("api_key")
            if key:
                return key
        except Exception:
            pass
    sys.exit("FAIL: 未找到 API Key。请设置环境变量 OPENAI_API_KEY（或 OPENAI_NEXT_KEY）。")
    return None

def est_cost(model, official_size):
    return MODEL_PRICES.get(model, {}).get(official_size, 0.50)

def log_usage(user, model, size, out, count=1):
    try:
        os.makedirs(os.path.dirname(USAGE_LOG), exist_ok=True)
        cost = est_cost(model, size) * count
        rec = {
            "t": datetime.datetime.now().isoformat(timespec="seconds"),
            "user": user, "model": model, "size": size, "count": count,
            "est_cost": round(cost, 2), "out": out,
        }
        with open(USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass

def show_usage(user_filter=None):
    if not os.path.exists(USAGE_LOG):
        print("无用量记录（还没有成功生成的调用）")
        return
    rows = []
    for line in open(USAGE_LOG, encoding="utf-8"):
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    if user_filter:
        rows = [r for r in rows if r.get("user") == user_filter]
    total_calls = sum(r.get("count", 1) for r in rows)
    total_cost = round(sum(r.get("est_cost", 0) for r in rows), 2)
    by_user = {}
    by_model = {}
    for r in rows:
        u = r.get("user", "?")
        m = r.get("model", "?")
        by_user.setdefault(u, {"calls": 0, "cost": 0.0})
        by_user[u]["calls"] += r.get("count", 1)
        by_user[u]["cost"] += r.get("est_cost", 0)
        by_model.setdefault(m, {"calls": 0, "cost": 0.0})
        by_model[m]["calls"] += r.get("count", 1)
        by_model[m]["cost"] += r.get("est_cost", 0)
    print("=== 用量统计 ===")
    print("总次数:", total_calls, " 总费用(估算): ¥" + str(total_cost))
    print("按调用者:")
    for u, v in sorted(by_user.items(), key=lambda x: -x[1]["cost"]):
        print("  " + u + ": " + str(v["calls"]) + " 次 / ¥" + str(round(v["cost"], 2)))
    print("按模型:")
    for m, v in sorted(by_model.items(), key=lambda x: -x[1]["cost"]):
        print("  " + m + ": " + str(v["calls"]) + " 次 / ¥" + str(round(v["cost"], 2)))
    print("（费用为估算，实际以 openai-next 账单为准）")

def generate_one(key, model, prompt, official, target_w, target_h, out):
    """生成单张并保存+裁切，成功返回 True。"""
    payload = {
        "model": model, "prompt": prompt, "size": official,
        "n": 1, "response_format": "b64_json",
    }
    req = urllib.request.Request(
        API_URL, data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": "Bearer " + key,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=240) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        with open(out, "wb") as f:
            f.write(base64.b64decode(data["data"][0]["b64_json"]))
        im = Image.open(out).convert("RGB")
        if im.size != (target_w, target_h):
            iw, ih = im.size
            target_ratio = target_w / target_h
            cur_ratio = iw / ih
            if cur_ratio > target_ratio:
                nw = int(ih * target_ratio)
                x = (iw - nw) // 2
                im = im.crop((x, 0, x + nw, ih))
            else:
                nh = int(iw / target_ratio)
                y = (ih - nh) // 2
                im = im.crop((0, y, iw, y + nh))
            im = im.resize((target_w, target_h), Image.LANCZOS)
            im.save(out)
        return True
    except Exception as e:
        print("ERR(" + model + "):", type(e).__name__, str(e)[:200])
        return False

def main():
    ap = argparse.ArgumentParser(description="生图工具（key 封装在脚本内，调用方无需知道 key）")
    ap.add_argument("--prompt", default=None, help="图片描述（中文/英文均可；--usage 模式不需要）")
    ap.add_argument("--model", default="dall-e-3",
                    choices=["dall-e-3", "gpt-4o-image", "dall-e-2"],
                    help="生图模型：dall-e-3=默认 / gpt-4o-image=GPT-4o 原生（质量更高、中文更稳；失败自动降级 dall-e-3）/ dall-e-2=低配")
    ap.add_argument("--size", default="1024x1792",
                    help="任意规格 WxH（如 1024x1024 / 1080x1920 / 900x1600）；先生成最接近的官方尺寸，再精确裁切")
    ap.add_argument("--user", default="default",
                    help="调用者标识（如 cursor / dsh / zx）；图片自动归档到 生成图片库/<user>/ 下")
    ap.add_argument("--out", default=None, help="可选：自定义完整输出路径（不传则自动归档命名）")
    ap.add_argument("--count", type=int, default=1, help="批量生成张数（默认 1；>1 时自动加序号）")
    ap.add_argument("--usage", action="store_true", help="查询用量统计（次数/费用汇总，可按 --user 过滤）")
    args = ap.parse_args()

    # ---- 用量查询模式 ----
    if args.usage:
        show_usage(args.user if args.user != "default" else None)
        return

    if not args.prompt:
        sys.exit("ERR: 需要 --prompt（或使用 --usage 查询用量）")

    key = load_key()

    # 解析任意规格 WxH，选择最接近的官方尺寸生成，最后裁切到目标规格
    m = re.match(r"^(\d+)x(\d+)$", args.size)
    if not m:
        sys.exit("ERR: --size 格式应为 WxH，如 1080x1920")
    target_w, target_h = int(m.group(1)), int(m.group(2))
    if target_w == target_h:
        official = "1024x1024"
    elif target_h > target_w:
        official = "1024x1792"  # 竖屏
    else:
        official = "1792x1024"  # 横屏
    if args.size != official:
        print("note: 官方仅支持 3 种固定尺寸，先用 " + official + " 生成，再裁切到 " + args.size)

    # ---- 批量生成循环（含模型降级 + 用量审计）----
    ok_count = 0
    for i in range(1, args.count + 1):
        out = args.out
        if out is None:
            user_dir = os.path.join(ARCHIVE_ROOT, args.user)
            os.makedirs(user_dir, exist_ok=True)
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            kw = re.sub(r"[\\/:*?\"<>|\s]+", "_", args.prompt)[:16].strip("_") or "img"
            suffix = f"_{i}" if args.count > 1 else ""
            out = os.path.join(user_dir, f"{ts}_{kw}{suffix}.png")
            if i == 1:
                print("archive:", args.user, "->", user_dir)
        elif args.count > 1:
            p, ext = os.path.splitext(out)
            out = f"{p}_{i}{ext}"

        # 生成单张；gpt-4o-image 失败自动降级 dall-e-3
        used_model = args.model
        ok = generate_one(key, args.model, args.prompt, official, target_w, target_h, out)
        if not ok and args.model != "dall-e-3":
            print("note: " + args.model + " 失败，自动降级 dall-e-3 重试")
            used_model = "dall-e-3"
            ok = generate_one(key, "dall-e-3", args.prompt, official, target_w, target_h, out)

        if ok:
            ok_count += 1
            log_usage(args.user, used_model, args.size, out)
            print("SAVED:", os.path.abspath(out))
            print("SIZE:", os.path.getsize(out), "bytes | 规格", args.size)
        else:
            print("FAIL 第", i, "张生成失败")

    print("完成:", ok_count, "/", args.count, "张")

if __name__ == "__main__":
    main()
