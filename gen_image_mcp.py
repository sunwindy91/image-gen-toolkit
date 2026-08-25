#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
MCP Server · 图片生成（image-gen）
================================================
把 gen_image.py 封装为 MCP 工具，供任何 MCP 客户端（Cursor / Claude Code 等）调用。
Key 封装在 gen_image.py 内，本 server 与调用方均不接触 key。

Cursor 配置：
  Settings → MCP → Add server →
    类型: stdio
    命令: <你的 python 解释器路径>
    参数: <本文件绝对路径>
"""
import os
import subprocess
import sys
from fastmcp import FastMCP

mcp = FastMCP("image-gen")

# 相对定位：与本脚本同目录的 gen_image.py；python 用当前解释器或环境变量
SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_image.py")
PYTHON = os.environ.get("GENIMAGE_PYTHON") or sys.executable


@mcp.tool()
def image_gen(prompt: str, size: str = "1024x1792", model: str = "dall-e-3", user: str = "mcp", count: int = 1) -> str:
    """生成任意风格、任意规格的 AI 图片，返回保存路径（批量时返回多张路径）。
    prompt: 图片内容与风格描述（必填，如"一只戴草帽的小狗，水彩风格"）
    size: 宽x高（任意规格，如 1080x1920 抖音竖屏 / 1024x1024 方形 / 1920x1080 横屏）
    model: gpt-4o-image（质量最高，推荐；失败自动降级 dall-e-3）或 dall-e-3（默认，更便宜）
    user: 归档目录标识（图片保存到 生成图片库/<user>/ 下）
    count: 生成张数（1-5，默认 1；自动加序号）
    """
    n = max(1, min(int(count), 5))
    cmd = [PYTHON, SCRIPT, "--prompt", prompt, "--size", size, "--model", model, "--user", user, "--count", str(n)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600000, cwd=os.path.dirname(SCRIPT))
    except subprocess.TimeoutExpired:
        return "错误：生成超时（>10分钟）"
    return (r.stdout or r.stderr).strip()


@mcp.tool()
def image_gen_usage(user: str = "") -> str:
    """查询图片生成用量统计：总次数/总费用（估算）/按调用者/按模型。可传 user 过滤某个调用者。"""
    cmd = [PYTHON, SCRIPT, "--usage"]
    if user:
        cmd += ["--user", user]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60000, cwd=os.path.dirname(SCRIPT))
    except subprocess.TimeoutExpired:
        return "错误：查询超时"
    return (r.stdout or r.stderr).strip()


if __name__ == "__main__":
    mcp.run(transport="stdio")
