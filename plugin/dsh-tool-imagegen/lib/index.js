// 白小纯图像生成工具插件 - DSH (Cordis) 插件（ESM）
// 在 DSH 会话中直接调用本机生图工具 gen_image.py（任意风格/任意规格/自动归档）
// key 封装在 gen_image.py 内，本插件与调用方均不接触 key

import { defineTool } from "@deepseek-ai/dsh-tools";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import path from "node:path";
import { fileURLToPath } from "node:url";

const execFileP = promisify(execFile);

// 相对定位：插件仓库与 gen_image.py 的约定位置（可用环境变量覆盖）
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.join(__dirname, "..", "..");
const PYTHON = process.env.GENIMAGE_PYTHON || "python";
const SCRIPT = process.env.GENIMAGE_SCRIPT || path.join(REPO_ROOT, "gen_image.py");
const TIMEOUT_MS = 300000; // 生图最长 5 分钟

export const name = "tool-imagegen";
export const inject = ["tools"];

const tool = defineTool({
  name: "image_gen",
  description:
    "生成图片工具：任意风格、任意规格（AI 生图，dall-e-3 / gpt-4o-image）。" +
    "用法：prompt=内容与风格描述（必填）；size=宽x高（可选，默认 1024x1792，如 1080x1920 / 1024x1024 / 1920x1080）；" +
    "model=模型（可选，gpt-4o-image 质量最高 / dall-e-3 默认）。" +
    "生成的图片自动归档到 生成图片库/dsh/ 目录，返回完整保存路径。",
  parameters: {
    prompt: { type: "string", description: "图片内容与风格描述（必填）" },
    size: { type: "string", description: "规格 宽x高，默认 1024x1792" },
    model: { type: "string", description: "gpt-4o-image（推荐）或 dall-e-3（默认）" },
  },
  output: {
    schema: { type: "json" },
    render(args, value) {
      return [{ type: "text", text: JSON.stringify(value) }];
    },
  },
  async execute(args, exec) {
    const a = ["--prompt", (args && args.prompt) || ""];
    if (args && args.size) a.push("--size", args.size);
    if (args && args.model) a.push("--model", args.model);
    a.push("--user", "dsh");
    try {
      const { stdout } = await execFileP(PYTHON, [SCRIPT, ...a], { timeout: TIMEOUT_MS, windowsHide: true });
      return { ok: true, output: stdout.trim() };
    } catch (e) {
      return { ok: false, error: (e && e.message) || String(e) };
    }
  },
});

export function apply(ctx) {
  console.log("[imagegen] apply called");
  const tools = ctx.get("tools");
  console.log("[imagegen] tools service present:", tools !== undefined);
  ctx.inject(["tools"], (t) => {
    console.log("[imagegen] inject tools callback fired, registering...");
    t.register(tool);
    console.log("[imagegen] tool registered via inject");
  });
  // 兜底：tools 已可用时直接注册（避免 inject 永不触发）
  if (tools) {
    try {
      tools.register(tool);
      console.log("[imagegen] tool registered directly");
    } catch (e) {
      console.log("[imagegen] direct register error:", e.message);
    }
  }
}
