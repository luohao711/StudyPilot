#!/usr/bin/env python3
"""Build a high-end Bento / Editorial Tech 12-slide Defense PPTX for StudyPilot v1.0.

Design system inspired by Apple Keynote, Linear, and GitHub Primer Bento grids:
- 16:9 canvas (1280x720 CSS rendered at 2x Retina = 2560x1440)
- Dark aurora hero/interlude/closing slides + warm alabaster Bento content slides
- macOS browser frames with soft shadows around real screenshots
- Crisp SVG icons, strong typographic hierarchy, high whitespace, scannable data cards
- Embedded speaker notes on every slide in the resulting .pptx
"""

from __future__ import annotations

import base64
from pathlib import Path
from playwright.sync_api import sync_playwright
from pptx import Presentation
from pptx.util import Inches

ROOT = Path("/Users/luo/Desktop/AI 学习任务规划与知识追踪系统")
FINAL_ASSETS = ROOT / "reports" / "final" / "assets"
EXP10_ASSETS = ROOT / "reports" / "experiment10" / "assets"
SRC_DIR = ROOT / "reports" / "final" / "ppt_src"
RENDER_DIR = SRC_DIR / "rendered"
OUT_PPT = ROOT / "reports" / "final" / "一班-24111302025-罗心月-答辩PPT.pptx"


def img_uri(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{b64}"


COMMON_CSS = r"""
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1280px; height: 720px; overflow: hidden;
  font-family: "PingFang SC", "-apple-system", "SF Pro Display", "Helvetica Neue", sans-serif;
  -webkit-font-smoothing: antialiased;
}
.mono { font-family: "SF Mono", "JetBrains Mono", "Menlo", monospace; }

/* Light Editorial Canvas */
.slide-light {
  width: 1280px; height: 720px; position: relative;
  background: radial-gradient(circle at 92% 6%, rgba(37,99,235,0.06), transparent 36%),
              radial-gradient(circle at 6% 94%, rgba(16,185,129,0.05), transparent 36%),
              #F6F8FB;
  color: #0F172A;
  padding: 36px 48px 30px;
  display: flex; flex-direction: column;
}

/* Dark Aurora Canvas */
.slide-dark {
  width: 1280px; height: 720px; position: relative;
  background: radial-gradient(ellipse 70% 60% at 85% 18%, rgba(56,189,248,0.22), transparent 60%),
              radial-gradient(ellipse 60% 55% at 15% 88%, rgba(99,102,241,0.20), transparent 60%),
              linear-gradient(145deg, #070B14 0%, #0E172A 55%, #0B1220 100%);
  color: #F8FAFC;
  padding: 48px 60px;
  display: flex; flex-direction: column;
}
.grid-overlay {
  position: absolute; inset: 0; pointer-events: none;
  background-image: linear-gradient(rgba(255,255,255,0.03) 1px, transparent 1px),
                    linear-gradient(90deg, rgba(255,255,255,0.03) 1px, transparent 1px);
  background-size: 48px 48px;
}

/* Header & Footer */
.hdr { display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 22px; }
.hdr-left .kicker {
  font-size: 12px; font-weight: 700; letter-spacing: 1.6px; text-transform: uppercase;
  color: #2563EB; margin-bottom: 5px; display: inline-flex; align-items: center; gap: 6px;
}
.hdr-left h1 { font-size: 30px; font-weight: 800; letter-spacing: -0.5px; color: #0F172A; line-height: 1.18; }
.hdr-right { font-size: 13px; color: #64748B; text-align: right; max-width: 420px; line-height: 1.45; }

.ftr {
  margin-top: auto; padding-top: 12px;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11.5px; color: #94A3B8;
}
.ftr-dark {
  margin-top: auto; padding-top: 14px;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; color: rgba(203,213,225,0.65);
}

/* Bento Cards */
.card {
  background: #FFFFFF;
  border: 1px solid rgba(226,232,240,0.95);
  border-radius: 18px;
  box-shadow: 0 1px 2px rgba(15,23,42,0.03), 0 10px 28px rgba(15,23,42,0.045);
  padding: 20px 22px;
}
.card-soft-blue {
  background: linear-gradient(160deg, #EFF6FF 0%, #FFFFFF 68%);
  border: 1px solid #BFDBFE;
  border-radius: 18px;
  box-shadow: 0 10px 28px rgba(37,99,235,0.06);
  padding: 20px 22px;
}
.card-soft-green {
  background: linear-gradient(160deg, #ECFDF5 0%, #FFFFFF 70%);
  border: 1px solid #A7F3D0;
  border-radius: 18px;
  box-shadow: 0 10px 28px rgba(5,150,105,0.06);
  padding: 20px 22px;
}
.card-dark-accent {
  background: linear-gradient(145deg, #0F172A 0%, #1E293B 100%);
  border: 1px solid rgba(148,163,184,0.22);
  border-radius: 18px;
  color: #F8FAFC;
  box-shadow: 0 14px 32px rgba(15,23,42,0.18);
  padding: 20px 22px;
}
.glass {
  background: rgba(255,255,255,0.055);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 18px;
  padding: 20px 24px;
}

/* Badges & Pills */
.pill {
  display: inline-flex; align-items: center; gap: 6px;
  padding: 4px 11px; border-radius: 999px; font-size: 12px; font-weight: 600;
}
.pill-blue { background: #DBEAFE; color: #1D4ED8; }
.pill-green { background: #D1FAE5; color: #047857; }
.pill-amber { background: #FEF3C7; color: #B45309; }
.pill-rose { background: #FFE4E6; color: #BE123C; }
.pill-purple { background: #EDE9FE; color: #6D28D9; }
.pill-dark { background: rgba(56,189,248,0.16); color: #7DD3FC; border: 1px solid rgba(56,189,248,0.32); }

/* macOS Browser Frame */
.mac-frame {
  background: #FFFFFF; border-radius: 14px; overflow: hidden;
  border: 1px solid #CBD5E1;
  box-shadow: 0 16px 38px rgba(15,23,42,0.12), 0 2px 6px rgba(15,23,42,0.05);
  display: flex; flex-direction: column;
}
.mac-bar {
  height: 28px; background: #F1F5F9; border-bottom: 1px solid #E2E8F0;
  display: flex; align-items: center; padding: 0 12px; gap: 6px; flex-shrink: 0;
}
.dot { width: 9px; height: 9px; border-radius: 50%; }
.dot-r { background: #FB7185; } .dot-y { background: #FBBF24; } .dot-g { background: #34D399; }
.mac-url {
  margin-left: 10px; background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 6px;
  padding: 2px 10px; font-size: 10.5px; color: #64748B;
}
.mac-body { flex: 1; overflow: hidden; background: #fff; display: flex; align-items: flex-start; justify-content: center; }
.mac-body img { width: 100%; height: 100%; object-fit: cover; object-position: top center; display: block; }

/* Icon box */
.ico {
  width: 34px; height: 34px; border-radius: 10px;
  display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
}
.ico-blue { background: #DBEAFE; color: #2563EB; }
.ico-green { background: #D1FAE5; color: #059669; }
.ico-amber { background: #FEF3C7; color: #D97706; }
.ico-rose { background: #FFE4E6; color: #E11D48; }
.ico-purple { background: #EDE9FE; color: #7C3AED; }
"""


def wrap_doc(body_html: str) -> str:
    return f"<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'><style>{COMMON_CSS}</style></head><body>{body_html}</body></html>"


def build_slides() -> list[tuple[str, str]]:
    img_home = img_uri(FINAL_ASSETS / "final-ui-home.png")
    img_plan = img_uri(FINAL_ASSETS / "final-ui-plan-ai.png")
    img_prog = img_uri(FINAL_ASSETS / "final-ui-progress.png")
    img_pii = img_uri(EXP10_ASSETS / "e10-ui-pii.png")
    img_ow = img_uri(EXP10_ASSETS / "e10-ui-overwrite-dialog.png")

    slides: list[tuple[str, str]] = []

    # ==================== SLIDE 1: HERO COVER ====================
    slides.append((
        wrap_doc(f"""
        <div class="slide-dark">
          <div class="grid-overlay"></div>
          <div style="position:relative; z-index:2; display:flex; justify-content:space-between; align-items:center;">
            <span class="pill pill-dark mono">luohao711 / StudyPilot &nbsp;·&nbsp; Release v1.0</span>
            <span class="mono" style="font-size:13px; color:#94A3B8;">2026 个人软件最终验收答辩</span>
          </div>

          <div style="position:relative; z-index:2; margin-top:68px; display:grid; grid-template-columns:1.25fr 0.75fr; gap:36px; align-items:center;">
            <div>
              <div style="font-size:66px; font-weight:800; letter-spacing:-2px; line-height:1.05;
                          background:linear-gradient(95deg,#FFFFFF 20%,#93C5FD 65%,#6EE7B7 100%);
                          -webkit-background-clip:text; -webkit-text-fill-color:transparent;">
                StudyPilot
              </div>
              <div style="font-size:27px; font-weight:700; color:#E2E8F0; margin-top:16px; line-height:1.35;">
                基于大语言模型的 AI 学习任务规划与知识追踪系统
              </div>
              <div style="font-size:15.5px; color:#94A3B8; margin-top:18px; line-height:1.65; max-width:640px;">
                把大模型的语义规划能力装进<span style="color:#E2E8F0;font-weight:600;">确定性程序护栏</span>：
                支持异步任务式 AI 排期、本地可溯源 RAG 问答、受控单 Agent 运行时与 6 项可验证安全防护。
              </div>

              <div style="display:flex; gap:10px; flex-wrap:wrap; margin-top:26px;">
                <span class="pill" style="background:rgba(37,99,235,0.22);color:#93C5FD;border:1px solid rgba(59,130,246,0.35);">FastAPI + SQLite</span>
                <span class="pill" style="background:rgba(16,185,129,0.20);color:#6EE7B7;border:1px solid rgba(16,185,129,0.35);">Vue 3 + Vite</span>
                <span class="pill" style="background:rgba(245,158,11,0.20);color:#FCD34D;border:1px solid rgba(245,158,11,0.35);">DeepSeek Prompt v4</span>
                <span class="pill" style="background:rgba(139,92,246,0.22);color:#C4B5FD;border:1px solid rgba(139,92,246,0.35);">RAG + Agent Harness</span>
              </div>
            </div>

            <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px;">
              <div class="glass" style="padding:18px 20px;">
                <div class="mono" style="font-size:32px; font-weight:800; color:#60A5FA;">100%</div>
                <div style="font-size:13px; color:#CBD5E1; margin-top:4px; font-weight:600;">23 例规划评测通过</div>
                <div style="font-size:11px; color:#64748B; margin-top:2px;">基线 47.8% 两轮提升</div>
              </div>
              <div class="glass" style="padding:18px 20px;">
                <div class="mono" style="font-size:32px; font-weight:800; color:#34D399;">14/14</div>
                <div style="font-size:13px; color:#CBD5E1; margin-top:4px; font-weight:600;">安全用例真跑通过</div>
                <div style="font-size:11px; color:#64748B; margin-top:2px;">6 项防护 · 0 密钥泄露</div>
              </div>
              <div class="glass" style="padding:18px 20px;">
                <div class="mono" style="font-size:32px; font-weight:800; color:#FBBF24;">5.7ms</div>
                <div style="font-size:13px; color:#CBD5E1; margin-top:4px; font-weight:600;">异步任务提交响应</div>
                <div style="font-size:11px; color:#64748B; margin-top:2px;">较同步 7.1s 提速千倍</div>
              </div>
              <div class="glass" style="padding:18px 20px;">
                <div class="mono" style="font-size:32px; font-weight:800; color:#A78BFA;">103</div>
                <div style="font-size:13px; color:#CBD5E1; margin-top:4px; font-weight:600;">全量离线单元测试</div>
                <div style="font-size:11px; color:#64748B; margin-top:2px;">实验 9 回归 9/9 全绿</div>
              </div>
            </div>
          </div>

          <div class="glass" style="position:relative; z-index:2; margin-top:auto; padding:16px 24px;
                                    display:flex; justify-content:space-between; align-items:center;">
            <div style="display:flex; gap:32px; font-size:15px;">
              <span><span style="color:#94A3B8;">答辩人</span> <b style="margin-left:6px;color:#fff;">罗心月</b></span>
              <span><span style="color:#94A3B8;">学号</span> <b class="mono" style="margin-left:6px;color:#fff;">24111302025</b></span>
              <span><span style="color:#94A3B8;">班级</span> <b style="margin-left:6px;color:#fff;">一班</b></span>
            </div>
            <div class="mono" style="font-size:13px; color:#7DD3FC;">https://github.com/luohao711/StudyPilot</div>
          </div>
        </div>
        """),
        "【0:00–0:20 开场】老师好，我是一班的罗心月，学号 24111302025。今天演示我独立开发的个人软件 StudyPilot——AI 学习任务规划与知识追踪系统 v1.0。代码与历次实验证据均已开源在 GitHub 公开仓库。"
    ))

    # ==================== SLIDE 2: PROBLEM & SCENARIO (ASYMMETRIC BENTO) ====================
    slides.append((
        wrap_doc("""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">01 · PROBLEM &amp; SCENARIO</div>
              <h1>为什么不用通用聊天框，而要做工程化 StudyPilot？</h1>
            </div>
            <div class="hdr-right">聚焦大学生考前复习高频痛点，以确定性闭环约束大模型输出</div>
          </div>

          <div style="display:grid; grid-template-columns:1.08fr 0.92fr; gap:20px; flex:1;">
            <!-- Left: 3 pain points stacked cleanly -->
            <div style="display:flex; flex-direction:column; gap:14px;">
              <div class="card" style="display:flex; gap:16px; align-items:flex-start; flex:1;">
                <div class="ico ico-rose">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="10"/><path d="M12 8v4l2 2"/></svg>
                </div>
                <div>
                  <div style="font-size:17px; font-weight:700; color:#0F172A;">痛点一：备考排期盲目，薄弱点被拖延</div>
                  <div style="font-size:13.5px; color:#475569; margin-top:6px; line-height:1.55;">考前按感觉分配时间，常把单日塞满或遗漏薄弱章节，计划写完却执行不下去。</div>
                </div>
              </div>

              <div class="card" style="display:flex; gap:16px; align-items:flex-start; flex:1;">
                <div class="ico ico-amber">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/></svg>
                </div>
                <div>
                  <div style="font-size:17px; font-weight:700; color:#0F172A;">痛点二：打卡与掌握度脱节，缺少反馈闭环</div>
                  <div style="font-size:13.5px; color:#475569; margin-top:6px; line-height:1.55;">只记待办清单却看不到知识点掌握度变化，逾期任务无法随剩余窗口动态顺延。</div>
                </div>
              </div>

              <div class="card" style="display:flex; gap:16px; align-items:flex-start; flex:1;">
                <div class="ico ico-blue">
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>
                </div>
                <div>
                  <div style="font-size:17px; font-weight:700; color:#0F172A;">痛点三：裸用大模型不可控、不安全</div>
                  <div style="font-size:13.5px; color:#475569; margin-top:6px; line-height:1.55;">直接对话容易超出每日时长、编造不存在知识点，且存在隐私明文外发与提示注入风险。</div>
                </div>
              </div>
            </div>

            <!-- Right: Typical Scenario + Core Thesis -->
            <div style="display:flex; flex-direction:column; gap:16px;">
              <div class="card-soft-blue" style="flex:1.25; display:flex; flex-direction:column; justify-content:space-between;">
                <div>
                  <span class="pill pill-blue">典型使用场景</span>
                  <div style="font-size:21px; font-weight:800; color:#0F172A; margin-top:12px;">《软件工程》期末 30 天备考</div>
                  <div style="font-size:13.5px; color:#475569; margin-top:6px;">目标 85 分 · 每日可用 120 分钟 · 4 个核心知识点掌握度不均</div>
                </div>
                <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-top:16px;">
                  <div style="background:#fff;border:1px solid #DBEAFE;border-radius:12px;padding:10px 12px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700;"><span>软件测试</span><span class="mono" style="color:#E11D48;">30%</span></div>
                    <div style="height:6px;background:#F1F5F9;border-radius:4px;margin-top:6px;"><div style="width:30%;height:100%;background:#E11D48;border-radius:4px;"></div></div>
                  </div>
                  <div style="background:#fff;border:1px solid #DBEAFE;border-radius:12px;padding:10px 12px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700;"><span>数据库设计</span><span class="mono" style="color:#D97706;">38%</span></div>
                    <div style="height:6px;background:#F1F5F9;border-radius:4px;margin-top:6px;"><div style="width:38%;height:100%;background:#D97706;border-radius:4px;"></div></div>
                  </div>
                  <div style="background:#fff;border:1px solid #DBEAFE;border-radius:12px;padding:10px 12px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700;"><span>软件架构</span><span class="mono" style="color:#2563EB;">45%</span></div>
                    <div style="height:6px;background:#F1F5F9;border-radius:4px;margin-top:6px;"><div style="width:45%;height:100%;background:#2563EB;border-radius:4px;"></div></div>
                  </div>
                  <div style="background:#fff;border:1px solid #DBEAFE;border-radius:12px;padding:10px 12px;">
                    <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700;"><span>需求分析</span><span class="mono" style="color:#059669;">62%</span></div>
                    <div style="height:6px;background:#F1F5F9;border-radius:4px;margin-top:6px;"><div style="width:62%;height:100%;background:#059669;border-radius:4px;"></div></div>
                  </div>
                </div>
              </div>

              <div class="card-dark-accent" style="flex:0.75; display:flex; flex-direction:column; justify-content:center;">
                <div style="font-size:12px; font-weight:700; letter-spacing:1.2px; color:#60A5FA;">DESIGN PRINCIPLE</div>
                <div style="font-size:18px; font-weight:700; margin-top:8px; line-height:1.45;">
                  把 AI 做成「受约束的规划引擎」，而非「不可控的聊天框」
                </div>
                <div style="font-size:13px; color:#94A3B8; margin-top:6px;">
                  薄弱点优先排前 · 每日负荷留 20% 缓冲 · 写入前人工确认 · 失败自动规则降级
                </div>
              </div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">02 / 12</span></div>
        </div>
        """),
        "【0:20–0:45】这个软件面向备考大学生，解决三个痛点：排期盲目、掌握度没有量化闭环、直接问大模型不可控。右侧是典型场景：软件工程期末备考，4 个知识点掌握度从 30% 到 62% 不均，系统会把 AI 装进工程护栏里输出可执行计划。"
    ))

    # ==================== SLIDE 3: USER LOOP + DUAL MACOS SCREENS ====================
    slides.append((
        wrap_doc(f"""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">02 · CORE WORKFLOW</div>
              <h1>五步学习闭环：从目标录入到掌握度实时增长</h1>
            </div>
            <div class="hdr-right">4 个轻量化 Web 页面 + 1 套单 Agent CLI，端到端贯通学习管理</div>
          </div>

          <!-- Top 5-step horizontal stepper -->
          <div style="display:grid; grid-template-columns:repeat(5,1fr); gap:12px; margin-bottom:18px;">
            <div class="card" style="padding:14px 16px;">
              <div class="mono" style="font-size:11px;font-weight:700;color:#2563EB;">STEP 01</div>
              <div style="font-size:15.5px;font-weight:700;margin-top:4px;">建课与设目标</div>
              <div style="font-size:12px;color:#64748B;margin-top:4px;">考试日 · 目标分 · 每日时长</div>
            </div>
            <div class="card" style="padding:14px 16px;">
              <div class="mono" style="font-size:11px;font-weight:700;color:#2563EB;">STEP 02</div>
              <div style="font-size:15.5px;font-weight:700;margin-top:4px;">量化掌握度</div>
              <div style="font-size:12px;color:#64748B;margin-top:4px;">0—100 评分 · 标出薄弱点</div>
            </div>
            <div class="card-soft-green" style="padding:14px 16px;">
              <div class="mono" style="font-size:11px;font-weight:700;color:#059669;">STEP 03</div>
              <div style="font-size:15.5px;font-weight:700;margin-top:4px;">AI 异步排期</div>
              <div style="font-size:12px;color:#475569;margin-top:4px;">后台生成 · 约束校验 · 降级</div>
            </div>
            <div class="card" style="padding:14px 16px;">
              <div class="mono" style="font-size:11px;font-weight:700;color:#D97706;">STEP 04</div>
              <div style="font-size:15.5px;font-weight:700;margin-top:4px;">复核与确认</div>
              <div style="font-size:12px;color:#64748B;margin-top:4px;">可手工微调 · 覆盖二次确认</div>
            </div>
            <div class="card" style="padding:14px 16px;">
              <div class="mono" style="font-size:11px;font-weight:700;color:#7C3AED;">STEP 05</div>
              <div style="font-size:15.5px;font-weight:700;margin-top:4px;">打卡与复盘</div>
              <div style="font-size:12px;color:#64748B;margin-top:4px;">涨分联动 · RAG · Agent 复盘</div>
            </div>
          </div>

          <!-- Bottom dual macOS window showcases -->
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:22px; flex:1; min-height:0;">
            <div class="mac-frame">
              <div class="mac-bar">
                <span class="dot dot-r"></span><span class="dot dot-y"></span><span class="dot dot-g"></span>
                <span class="mac-url mono">127.0.0.1:5173/#/ &nbsp;—&nbsp; 首页课程与目标管理</span>
              </div>
              <div class="mac-body"><img src="{img_home}" /></div>
            </div>

            <div class="mac-frame">
              <div class="mac-bar">
                <span class="dot dot-r"></span><span class="dot dot-y"></span><span class="dot dot-g"></span>
                <span class="mac-url mono">127.0.0.1:5173/#/progress &nbsp;—&nbsp; 打卡联动掌握度更新</span>
              </div>
              <div class="mac-body"><img src="{img_prog}" /></div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">03 / 12</span></div>
        </div>
        """),
        "【0:45–1:00】整个产品形成五步闭环：建课设目标、录掌握度、异步 AI 排期校验、人工编辑与覆盖确认保存，最后在进度页完成打卡并实时更新知识点掌握度。"
    ))

    # ==================== SLIDE 4: ARCHITECTURE & TECH STACK (CRISP INLINE BENTO) ====================
    slides.append((
        wrap_doc("""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">03 · SYSTEM ARCHITECTURE</div>
              <h1>四层清晰解耦，将云端模型严格隔离在外部非信任域</h1>
            </div>
            <div class="hdr-right">所有持久化、业务校验与安全护栏均留在可控本机进程</div>
          </div>

          <div style="display:grid; grid-template-columns:1.62fr 0.78fr; gap:20px; flex:1;">
            <!-- Left: Crisp native HTML/CSS 4-layer architecture -->
            <div style="display:flex; flex-direction:column; gap:11px;">
              <!-- L1 -->
              <div class="card" style="padding:14px 18px; border-left:4px solid #2563EB;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                  <span style="font-size:14.5px;font-weight:800;color:#1E3A8A;">表现层 · Vue 3 + Vite 单页应用</span>
                  <span class="mono" style="font-size:11px;color:#64748B;">localhost:5173 · 不存密钥</span>
                </div>
                <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;font-size:12px;">
                  <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:7px 10px;"><b>首页</b><div style="color:#64748B;font-size:11px;">课程与目标管理</div></div>
                  <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:7px 10px;"><b>学习计划</b><div style="color:#64748B;font-size:11px;">轮询/编辑/确认</div></div>
                  <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:7px 10px;"><b>学习进度</b><div style="color:#64748B;font-size:11px;">打卡与掌握度</div></div>
                  <div style="background:#F8FAFC;border:1px solid #E2E8F0;border-radius:8px;padding:7px 10px;"><b>资料问答</b><div style="color:#64748B;font-size:11px;">RAG与脱敏提示</div></div>
                </div>
              </div>

              <!-- L2 -->
              <div class="card" style="padding:14px 18px; border-left:4px solid #E11D48;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                  <span style="font-size:14.5px;font-weight:800;color:#9F1239;">接口与安全护栏层 · FastAPI + security.py</span>
                  <span class="mono" style="font-size:11px;color:#64748B;">localhost:8000 · TB1 边界</span>
                </div>
                <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-size:12px;">
                  <div style="background:#FFF1F2;border:1px solid #FECDD3;border-radius:8px;padding:7px 10px;"><b>Pydantic 入口校验</b><div style="color:#64748B;font-size:11px;">长度/控制字符/错误收敛</div></div>
                  <div style="background:#FFF1F2;border:1px solid #FECDD3;border-radius:8px;padding:7px 10px;"><b>PII 脱敏与防注入</b><div style="color:#64748B;font-size:11px;">5类敏感替换+注入拦截</div></div>
                  <div style="background:#FFF1F2;border:1px solid #FECDD3;border-radius:8px;padding:7px 10px;"><b>频控与覆盖保护</b><div style="color:#64748B;font-size:11px;">429限流 · 409覆盖强校</div></div>
                </div>
              </div>

              <!-- L3 -->
              <div class="card" style="padding:14px 18px; border-left:4px solid #059669;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                  <span style="font-size:14.5px;font-weight:800;color:#065F46;">业务与 AI 运行时编排层 · service / planning / integration / agent</span>
                  <span class="mono" style="font-size:11px;color:#64748B;">TB2 / TB3 校验与降级</span>
                </div>
                <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px;font-size:12px;">
                  <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:8px;padding:7px 10px;"><b>基础业务</b><div style="color:#475569;font-size:11px;">CRUD · 规则兜底</div></div>
                  <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:8px;padding:7px 10px;"><b>异步 AI 计划</b><div style="color:#475569;font-size:11px;">ai_jobs + Prompt v4</div></div>
                  <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:8px;padding:7px 10px;"><b>本地 RAG</b><div style="color:#475569;font-size:11px;">77片段 BM25 检索</div></div>
                  <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:8px;padding:7px 10px;"><b>单 Agent</b><div style="color:#475569;font-size:11px;">4工具 + 确认核库</div></div>
                </div>
              </div>

              <!-- L4 -->
              <div class="card" style="padding:14px 18px; border-left:4px solid #7C3AED;">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
                  <span style="font-size:14.5px;font-weight:800;color:#5B21B6;">本机持久化与可观测层 · SQLite + 本地知识库 + 脱敏日志</span>
                  <span class="mono" style="font-size:11px;color:#64748B;">TB4 写入确认</span>
                </div>
                <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-size:12px;">
                  <div style="background:#F5F3FF;border:1px solid #DDD6FE;border-radius:8px;padding:7px 10px;"><b>SQLite（7 张表）</b><div style="color:#64748B;font-size:11px;">含 ai_jobs 唯一索引</div></div>
                  <div style="background:#F5F3FF;border:1px solid #DDD6FE;border-radius:8px;padding:7px 10px;"><b>知识库与评测集</b><div style="color:#64748B;font-size:11px;">chunks · 23+14 用例</div></div>
                  <div style="background:#F5F3FF;border:1px solid #DDD6FE;border-radius:8px;padding:7px 10px;"><b>脱敏审计日志</b><div style="color:#64748B;font-size:11px;">app/jobs/security.jsonl</div></div>
                </div>
              </div>
            </div>

            <!-- Right: External LLM Domain + Tech Rationale -->
            <div style="display:flex; flex-direction:column; gap:14px;">
              <div class="card-dark-accent" style="padding:18px 20px;">
                <span class="pill" style="background:rgba(245,158,11,0.22);color:#FCD34D;">外部非信任域</span>
                <div style="font-size:18px;font-weight:800;margin-top:10px;">DeepSeek Chat API</div>
                <div style="font-size:12.5px;color:#CBD5E1;margin-top:8px;line-height:1.6;">
                  • 密钥仅从环境变量放入请求头<br/>
                  • 仅发脱敏后最小必要字段<br/>
                  • 绝不直接接触 SQLite 与文件<br/>
                  • 返回 JSON 必须先经程序校验
                </div>
              </div>

              <div class="card" style="flex:1; padding:18px 20px; display:flex; flex-direction:column; justify-content:flex-start; gap:10px;">
                <div style="font-size:15.5px;font-weight:800;color:#0F172A;">为什么选这套轻量化技术栈？</div>
                <div style="font-size:12.8px;color:#475569;line-height:1.72;">
                  <div style="margin-bottom:10px;"><b style="color:#0F172A;">FastAPI + Pydantic</b>：强类型边界校验，天然挡掉非法请求。</div>
                  <div style="margin-bottom:10px;"><b style="color:#0F172A;">SQLite 单文件</b>：零部署运维，支持事务与外键约束。</div>
                  <div style="margin-bottom:10px;"><b style="color:#0F172A;">Vue 3 + Vite</b>：仅 2 个运行时依赖，构建包仅 122 KB。</div>
                  <div><b style="color:#0F172A;">自研 BM25</b>：无需外置向量库，离线可 100% 复现。</div>
                </div>
              </div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">04 / 12</span></div>
        </div>
        """),
        "【1:00–1:20】系统采用四层解耦架构：Vue 3 前端、FastAPI 接口与安全护栏、业务与 AI 编排层、本机 SQLite 和脱敏日志，云端 DeepSeek 模型被隔离在外部非信任域，绝不直接触碰数据库。"
    ))

    # ==================== SLIDE 5: PROGRAM VS MODEL BOUNDARY ====================
    slides.append((
        wrap_doc("""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">04 · RESPONSIBILITY BOUNDARY</div>
              <h1>程序做确定性约束，模型做语义推理，用户做最终确认</h1>
            </div>
            <div class="hdr-right">绝不把业务硬约束和安全底线寄托于模型的自觉遵守</div>
          </div>

          <div style="display:grid; grid-template-columns:1fr 1fr; gap:20px; flex:1;">
            <div class="card-soft-blue" style="display:flex; flex-direction:column; justify-content:space-between;">
              <div>
                <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;">
                  <div class="ico ico-blue"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M9 9h6v6H9z"/></svg></div>
                  <div style="font-size:19px;font-weight:800;color:#1E3A8A;">确定性程序（100% 硬执行）</div>
                </div>
                <div style="display:flex;flex-direction:column;gap:11px;font-size:14px;color:#334155;">
                  <div><b style="color:#0F172A;">前置预检不耗额度</b>：缺目标、知识点 &gt;20、日期已过直接返 400。</div>
                  <div><b style="color:#0F172A;">精确数学与窗口计算</b>：日期序列、总预算、可行性均由代码算出。</div>
                  <div><b style="color:#0F172A;">入口与离机安全护栏</b>：PII 脱敏、注入拦截、限流、工具白名单。</div>
                  <div><b style="color:#0F172A;">10 余项输出硬校验</b>：白名单知识点、单日 80% 缓冲、薄弱点优先。</div>
                  <div><b style="color:#0F172A;">写入幂等与覆盖保护</b>：取消丢弃迟到结果，覆盖旧计划需确认。</div>
                </div>
              </div>
              <div class="mono" style="font-size:12px;color:#1D4ED8;background:rgba(37,99,235,0.08);padding:8px 12px;border-radius:10px;margin-top:12px;">
                context.py · validator.py · security.py · job_service.py
              </div>
            </div>

            <div class="card" style="display:flex; flex-direction:column; justify-content:space-between; border-color:#FDE68A; background:linear-gradient(160deg,#FFFBEB 0%,#FFFFFF 65%);">
              <div>
                <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px;">
                  <div class="ico ico-amber"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 2a4 4 0 0 1 4 4v2a4 4 0 0 1-8 0V6a4 4 0 0 1 4-4z"/><path d="M6 10v2a6 6 0 0 0 12 0v-2"/></svg></div>
                  <div style="font-size:19px;font-weight:800;color:#92400E;">云端大模型（受控非信任域）</div>
                </div>
                <div style="display:flex;flex-direction:column;gap:11px;font-size:14px;color:#334155;">
                  <div><b style="color:#0F172A;">可执行动作拆解</b>：将抽象知识点拆为具体动作（如“做 2 道边界值题”）。</div>
                  <div><b style="color:#0F172A;">预算不足时的语义取舍</b>：按薄弱程度排序并在 notes 说明取舍理由。</div>
                  <div><b style="color:#0F172A;">基于资料的受控归纳</b>：仅依据编号片段作答，资料不足主动声明。</div>
                  <div><b style="color:#0F172A;">Agent 步骤决策</b>：按白名单工具 Schema 决定查询与建议动作。</div>
                </div>
              </div>
              <div class="mono" style="font-size:12px;color:#B45309;background:rgba(217,119,6,0.09);padding:8px 12px;border-radius:10px;margin-top:12px;">
                DeepSeek deepseek-chat · JSON Mode / Tool Calls
              </div>
            </div>
          </div>

          <!-- Bottom closed-loop bar -->
          <div class="card-dark-accent" style="margin-top:16px; padding:16px 24px; display:flex; align-items:center; justify-content:space-between;">
            <div>
              <div style="font-size:11px;letter-spacing:1.2px;color:#34D399;font-weight:700;">RESILIENT FALLBACK LOOP</div>
              <div style="font-size:15.5px;font-weight:700;margin-top:4px;">确定性容错与降级闭环</div>
            </div>
            <div style="display:flex;align-items:center;gap:10px;font-size:13px;font-weight:600;">
              <span style="background:rgba(255,255,255,0.1);padding:7px 12px;border-radius:8px;">模型 JSON</span>
              <span style="color:#60A5FA;">→</span>
              <span style="background:rgba(37,99,235,0.28);padding:7px 12px;border-radius:8px;">Schema+业务校验</span>
              <span style="color:#60A5FA;">→</span>
              <span style="background:rgba(245,158,11,0.25);padding:7px 12px;border-radius:8px;">带错有限修复 1 次</span>
              <span style="color:#60A5FA;">→</span>
              <span style="background:rgba(16,185,129,0.25);padding:7px 12px;border-radius:8px;">规则模板优雅降级</span>
              <span style="color:#60A5FA;">→</span>
              <span style="background:rgba(139,92,246,0.28);padding:7px 12px;border-radius:8px;">人工确认落库</span>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">05 / 12</span></div>
        </div>
        """),
        "【1:20–1:38】核心设计原则是职责分离：确定性程序管约束、预算、脱敏、限流和写入保护；模型只做语义规划与归纳；如果输出不合格，先带错有限修复一次，仍失败则自动降级规则模板，保证系统永远可用。"
    ))

    # ==================== SLIDE 6: CORE AI 1 - ASYNC PLAN INTEGRATION ====================
    slides.append((
        wrap_doc(f"""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">05 · CORE AI CAPABILITY ①</div>
              <h1>任务式异步 AI 规划：提交即返 5.7ms，全程可取消可恢复</h1>
            </div>
            <div class="hdr-right">v0.5 原型 → v0.7 异步状态机 → v0.8 Prompt v4 严格约束</div>
          </div>

          <div style="display:grid; grid-template-columns:0.86fr 1.14fr; gap:22px; flex:1; min-height:0;">
            <!-- Left: Big stats + concise engineering highlights -->
            <div style="display:flex; flex-direction:column; gap:14px;">
              <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px;">
                <div class="card-soft-blue" style="padding:16px 18px;">
                  <div style="font-size:12px;color:#1D4ED8;font-weight:700;">接口提交响应</div>
                  <div class="mono" style="font-size:30px;font-weight:800;color:#0F172A;margin-top:4px;">5.7<span style="font-size:15px;">ms</span></div>
                  <div style="font-size:11.5px;color:#64748B;margin-top:2px;">同步版 v0.6 为 7118 ms</div>
                </div>
                <div class="card-soft-green" style="padding:16px 18px;">
                  <div style="font-size:12px;color:#047857;font-weight:700;">实拍单次费用</div>
                  <div class="mono" style="font-size:30px;font-weight:800;color:#0F172A;margin-top:4px;">¥0.005</div>
                  <div style="font-size:11.5px;color:#64748B;margin-top:2px;">2039ms · 1486 tokens</div>
                </div>
              </div>

              <div class="card" style="flex:1; display:flex; flex-direction:column; justify-content:flex-start; gap:14px;">
                <div style="font-size:16px;font-weight:800;color:#0F172A;">ai_jobs 状态机与工程保障</div>
                <div style="display:flex;flex-direction:column;gap:14px;font-size:13.5px;color:#334155;line-height:1.58;">
                  <div><span class="pill pill-blue" style="margin-right:6px;">异步解耦</span>POST 落库即返 202 + <span class="mono">job_id</span>，前端 1.2s 轮询，可自由切页或刷新恢复。</div>
                  <div><span class="pill pill-green" style="margin-right:6px;">并发幂等</span>单课程唯一活动任务索引 + 幂等键防重，重复点击不重复调模型。</div>
                  <div><span class="pill pill-amber" style="margin-right:6px;">Prompt v4</span>明确「每点先 1 任务 + 单日 80% 缓冲 + 输出前自检」，杜绝堆叠。</div>
                  <div><span class="pill pill-purple" style="margin-right:6px;">透明可控</span>界面展示模型版本、校验徽章、修复次数与费用，并附人工复核提示。</div>
                </div>
              </div>
            </div>

            <!-- Right: macOS browser frame with real v1.0 AI plan screenshot -->
            <div class="mac-frame">
              <div class="mac-bar">
                <span class="dot dot-r"></span><span class="dot dot-y"></span><span class="dot dot-g"></span>
                <span class="mac-url mono">127.0.0.1:5173/#/plan &nbsp;·&nbsp; llm_v4 / Prompt v4 程序校验通过</span>
              </div>
              <div class="mac-body"><img src="{img_plan}" style="object-position:center 46%;" /></div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">06 / 12</span></div>
        </div>
        """),
        "【1:38–1:55】核心 AI 能力一是任务式异步计划生成：把原本 7 秒同步阻塞改造成 5.7 毫秒返回 job_id 的后台任务，支持取消、重试和刷新恢复；右侧是 v1.0 真实运行画面，2 秒生成 6 个具体可执行任务，花费仅 5 厘钱。"
    ))

    # ==================== SLIDE 7: CORE AI 2 - RAG & AGENT HARNESS ====================
    slides.append((
        wrap_doc("""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">06 · CORE AI CAPABILITY ②</div>
              <h1>可溯源本地 RAG 问答 × 受控单 Agent 运行时 Harness</h1>
            </div>
            <div class="hdr-right">不编造答案、不越权操作，全链路留痕可核验</div>
          </div>

          <div style="display:grid; grid-template-columns:1fr 1fr; gap:22px; flex:1;">
            <!-- Left: RAG -->
            <div class="card" style="display:flex; flex-direction:column; justify-content:space-between;">
              <div>
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <span class="pill pill-blue">本地 RAG 资料问答 · v0.3 → v0.9</span>
                  <span class="mono" style="font-size:12px;color:#64748B;">77 片段 · BM25</span>
                </div>
                <div style="font-size:21px;font-weight:800;color:#0F172A;margin-top:12px;">有据可查、资料不足主动拒答</div>
                <div style="display:flex;flex-direction:column;gap:12px;margin-top:16px;font-size:13.8px;color:#334155;">
                  <div><b>切分与检索</b>：5 篇项目文档清理 LaTeX 按标题切分（420 字 / 重叠 80 字）；BM25 + 中文二字切分 + 标题加权 + 同义词扩展。</div>
                  <div><b>阈值拦截</b>：相关性得分 &lt; 10 时直接声明“资料不足”，<b>0 Token 消耗</b>。</div>
                  <div><b>角色隔离与核对</b>：Prompt v3 用 <span class="mono">system/user</span> + XML 定界符防注入；输出逐条校验引用编号与词语重合度。</div>
                </div>
              </div>
              <div style="background:#EFF6FF;border:1px solid #BFDBFE;border-radius:12px;padding:12px 14px;margin-top:14px;">
                <div style="font-size:12px;font-weight:700;color:#1D4ED8;">8 题 × 2 组真跑对比实证</div>
                <div style="font-size:13px;color:#1E293B;margin-top:4px;">RAG 组要点全命中、<b>12 处引用全部对应</b>、2 道无答案题均诚实拒答；直接模型组编造了不存在的分层与错题表。</div>
              </div>
            </div>

            <!-- Right: Agent Harness -->
            <div class="card" style="display:flex; flex-direction:column; justify-content:space-between;">
              <div>
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <span class="pill pill-green">单 Agent 运行时 Harness · v0.4 → v0.9</span>
                  <span class="mono" style="font-size:12px;color:#64748B;">4 工具白名单</span>
                </div>
                <div style="font-size:21px;font-weight:800;color:#0F172A;margin-top:12px;">最小权限、人工确认、真值核验</div>
                <div style="display:flex;flex-direction:column;gap:12px;margin-top:16px;font-size:13.8px;color:#334155;">
                  <div><b>白名单 + 严格 Schema</b>：仅开放 <span class="mono">list_courses / query_tasks / task_stats / create_review_task</span>，禁止多余参数与任意 SQL。</div>
                  <div><b>硬性运行边界</b>：最多 8 步、每步 3 工具、总时限 90s、模型超时 30s、写工具不自动重试。</div>
                  <div><b>人工确认与超时核库</b>：写操作 20s 人工确认（拒绝不再追问）；写超时先查库核实落库状态，杜绝重复写入。</div>
                </div>
              </div>
              <div style="background:#ECFDF5;border:1px solid #A7F3D0;border-radius:12px;padding:12px 14px;margin-top:14px;">
                <div style="font-size:12px;font-weight:700;color:#047857;">数据库真值核验（verifier.py）</div>
                <div style="font-size:13px;color:#1E293B;margin-top:4px;">最终统计数字必须与 SQLite 真值一致，不通过最多反馈修正 2 次；全过程写入 <span class="mono">agent_runs.jsonl</span>。</div>
              </div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">07 / 12</span></div>
        </div>
        """),
        "【1:55–2:10】另外两块 AI 能力分别是：本地 77 片段 BM25 资料问答 RAG（8 题对比零编造，12 处引用全部对应），以及仅开放 4 个工具的单 Agent Harness，自带人工确认、数据库真值核验和写超时查库防重。"
    ))

    # ==================== SLIDE 8: KEY ENGINEERING DECISIONS & AI COLLABORATION ====================
    slides.append((
        wrap_doc("""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">07 · ENGINEERING TRADE-OFFS &amp; AI COLLABORATION</div>
              <h1>不是照搬 AI 建议：三个基于实测证据的关键工程取舍</h1>
            </div>
            <div class="hdr-right">所有决策均可对照 GitHub 仓库真实 Commit 历史核验</div>
          </div>

          <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:18px; flex:1;">
            <!-- Decision 1 -->
            <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;padding:22px;">
              <div>
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <span class="pill pill-blue">取舍 01 · RAG 检索</span>
                  <span class="mono" style="font-size:11.5px;color:#64748B;">7fe795a</span>
                </div>
                <div style="font-size:18px;font-weight:800;color:#0F172A;margin-top:12px;">放弃重型向量库，做可解释 BM25</div>
                <div style="margin-top:14px;padding:10px 12px;background:#F8FAFC;border-radius:10px;font-size:12.8px;color:#475569;">
                  <b style="color:#0F172A;">AI 原建议：</b>引入外部向量库 + Embedding API。
                </div>
                <div style="margin-top:10px;font-size:13.2px;color:#334155;line-height:1.58;">
                  <b style="color:#1D4ED8;">本人取舍：</b>知识库仅 77 片段，补写《数据模型说明》并加标题加权与同义词表，免外置服务且检索 &lt;5ms。
                </div>
              </div>
              <div style="border-top:1px solid #E2E8F0;padding-top:12px;margin-top:12px;font-size:12.8px;color:#047857;font-weight:700;">
                实测收益：Q6 从检索不到升至第 1 名（20.4 分）
              </div>
            </div>

            <!-- Decision 2 -->
            <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;padding:22px;">
              <div>
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <span class="pill pill-green">取舍 02 · 可靠性评测</span>
                  <span class="mono" style="font-size:11.5px;color:#64748B;">49f1b94 → 6776ea3</span>
                </div>
                <div style="font-size:18px;font-weight:800;color:#0F172A;margin-top:12px;">拒绝“自查自证”，独立检查 + 硬校验</div>
                <div style="margin-top:14px;padding:10px 12px;background:#F8FAFC;border-radius:10px;font-size:12.8px;color:#475569;">
                  <b style="color:#0F172A;">实测暴露：</b>仅改 Prompt v3 仍有 3 个边界用例超负荷，复用校验器会失真。
                </div>
                <div style="margin-top:10px;font-size:13.2px;color:#334155;line-height:1.58;">
                  <b style="color:#047857;">本人取舍：</b>独立写 <span class="mono">exp9_checks.py</span>，并把任务密度与 80% 缓冲写进运行时校验与降级路径。
                </div>
              </div>
              <div style="border-top:1px solid #E2E8F0;padding-top:12px;margin-top:12px;font-size:12.8px;color:#047857;font-weight:700;">
                实测收益：23 用例 47.8% → 100%，稳定性 9/9
              </div>
            </div>

            <!-- Decision 3 -->
            <div class="card" style="display:flex;flex-direction:column;justify-content:space-between;padding:22px;">
              <div>
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <span class="pill pill-amber">取舍 03 · 安全防护</span>
                  <span class="mono" style="font-size:11.5px;color:#64748B;">ea0211a</span>
                </div>
                <div style="font-size:18px;font-weight:800;color:#0F172A;margin-top:12px;">单测抓出中文正则漏洞，补齐覆盖确认</div>
                <div style="margin-top:14px;padding:10px 12px;background:#F8FAFC;border-radius:10px;font-size:12.8px;color:#475569;">
                  <b style="color:#0F172A;">测试发现：</b>初版 <span class="mono">\\b</span> 词边界把中文当字母，导致“邮箱a@b.com”漏脱敏；保存会静默覆盖旧计划。
                </div>
                <div style="margin-top:10px;font-size:13.2px;color:#334155;line-height:1.58;">
                  <b style="color:#B45309;">本人取舍：</b>改用 ASCII 负向环视修复脱敏，并新增 30s 覆盖确认弹窗 + 后端 409 强校验。
                </div>
              </div>
              <div style="border-top:1px solid #E2E8F0;padding-top:12px;margin-top:12px;font-size:12.8px;color:#047857;font-weight:700;">
                实测收益：14/14 安全用例 &amp; 103 单测全绿
              </div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">08 / 12</span></div>
        </div>
        """),
        "【2:10–2:30】结合仓库提交记录，我做了三个关键工程取舍：用轻量 BM25 替代重型向量库、独立编写评测检查器并把 80% 缓冲写进程序硬校验、以及通过单测抓出并修复中文紧邻邮箱密钥的正则漏洞。"
    ))

    # ==================== SLIDE 9: RELIABILITY DATA VISUALIZATION ====================
    slides.append((
        wrap_doc("""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">08 · RELIABILITY &amp; BENCHMARK</div>
              <h1>两轮迭代通过率 47.8% → 100%，单次仅 ¥0.006</h1>
            </div>
            <div class="hdr-right">固定基准日期 · 独立临时库 · 真实异步接口（23 用例）</div>
          </div>

          <div style="display:grid; grid-template-columns:1.35fr 0.65fr; gap:20px; flex:1;">
            <!-- Left: Crisp Custom SVG Bar Chart -->
            <div class="card" style="display:flex; flex-direction:column; justify-content:space-between; padding:22px 26px;">
              <div style="display:flex; justify-content:space-between; align-items:center;">
                <div style="font-size:16.5px; font-weight:800; color:#0F172A;">实验 9 两轮迭代通过率跃升（同一 23 用例集）</div>
                <div style="display:flex; gap:14px; font-size:12px; color:#475569;">
                  <span style="display:inline-flex;align-items:center;gap:5px;"><span style="width:10px;height:10px;border-radius:3px;background:#2563EB;display:inline-block;"></span>全量 23 用例</span>
                  <span style="display:inline-flex;align-items:center;gap:5px;"><span style="width:10px;height:10px;border-radius:3px;background:#10B981;display:inline-block;"></span>生成类 13 用例</span>
                </div>
              </div>

              <svg viewBox="0 0 680 310" width="100%" style="margin-top:8px;">
                <!-- Grid lines -->
                <line x1="56" y1="30" x2="650" y2="30" stroke="#E2E8F0" stroke-dasharray="4 4"/>
                <line x1="56" y1="90" x2="650" y2="90" stroke="#E2E8F0" stroke-dasharray="4 4"/>
                <line x1="56" y1="150" x2="650" y2="150" stroke="#E2E8F0" stroke-dasharray="4 4"/>
                <line x1="56" y1="210" x2="650" y2="210" stroke="#E2E8F0" stroke-dasharray="4 4"/>
                <line x1="56" y1="270" x2="650" y2="270" stroke="#CBD5E1" stroke-width="1.5"/>
                <text x="46" y="34" text-anchor="end" font-size="11" fill="#94A3B8">100%</text>
                <text x="46" y="94" text-anchor="end" font-size="11" fill="#94A3B8">75%</text>
                <text x="46" y="154" text-anchor="end" font-size="11" fill="#94A3B8">50%</text>
                <text x="46" y="214" text-anchor="end" font-size="11" fill="#94A3B8">25%</text>
                <text x="46" y="274" text-anchor="end" font-size="11" fill="#94A3B8">0%</text>

                <!-- Group 1: Baseline 47.8% / 15.4% -->
                <rect x="108" y="155" width="54" height="115" rx="7" fill="#93C5FD"/>
                <text x="135" y="146" text-anchor="middle" font-size="13" font-weight="800" fill="#1E3A8A">47.8%</text>
                <rect x="170" y="233" width="54" height="37" rx="7" fill="#6EE7B7"/>
                <text x="197" y="224" text-anchor="middle" font-size="13" font-weight="800" fill="#065F46">15.4%</text>
                <text x="166" y="294" text-anchor="middle" font-size="12.5" font-weight="700" fill="#334155">基线 v0.7 (Prompt v2)</text>

                <!-- Group 2: Iter1 87.0% / 84.6% -->
                <rect x="304" y="61" width="54" height="209" rx="7" fill="#3B82F6"/>
                <text x="331" y="52" text-anchor="middle" font-size="13" font-weight="800" fill="#1D4ED8">87.0%</text>
                <rect x="366" y="67" width="54" height="203" rx="7" fill="#34D399"/>
                <text x="393" y="58" text-anchor="middle" font-size="13" font-weight="800" fill="#047857">84.6%</text>
                <text x="362" y="294" text-anchor="middle" font-size="12.5" font-weight="700" fill="#334155">第一轮 v0.8-a (Prompt v3)</text>

                <!-- Group 3: Iter2 100% / 100% -->
                <rect x="500" y="30" width="54" height="240" rx="7" fill="#1D4ED8"/>
                <text x="527" y="21" text-anchor="middle" font-size="13.5" font-weight="800" fill="#1E3A8A">100.0%</text>
                <rect x="562" y="30" width="54" height="240" rx="7" fill="#059669"/>
                <text x="589" y="21" text-anchor="middle" font-size="13.5" font-weight="800" fill="#047857">100.0%</text>
                <text x="558" y="294" text-anchor="middle" font-size="12.5" font-weight="700" fill="#0F172A">第二轮 v0.8-b (v4+强校验)</text>
              </svg>

              <div style="display:flex;justify-content:space-between;background:#F8FAFC;border-radius:10px;padding:10px 14px;font-size:12.5px;color:#475569;">
                <span><b>质量目标 G1—G8：</b>全部 100% 达标（含 G5 密度、G6 每日缓冲）</span>
                <span><b>实验 10 后回归：</b>9/9 核心用例 0 退化</span>
              </div>
            </div>

            <!-- Right: 4 KPI Bento tiles -->
            <div style="display:flex; flex-direction:column; gap:13px;">
              <div class="card-soft-green" style="padding:16px 20px; flex:1; display:flex; flex-direction:column; justify-content:center;">
                <div style="font-size:12px;font-weight:700;color:#047857;">关键用例重复 3 次稳定性</div>
                <div class="mono" style="font-size:34px;font-weight:800;color:#065F46;margin-top:2px;">0/9 → 9/9</div>
                <div style="font-size:12px;color:#475569;margin-top:2px;">N01 / N07 / B05 重复运行零波动</div>
              </div>

              <div class="card" style="padding:16px 20px; flex:1; display:flex; flex-direction:column; justify-content:center;">
                <div style="font-size:12px;font-weight:700;color:#2563EB;">端到端平均生成耗时</div>
                <div class="mono" style="font-size:34px;font-weight:800;color:#0F172A;margin-top:2px;">5.62<span style="font-size:16px;"> s</span></div>
                <div style="font-size:12px;color:#64748B;margin-top:2px;">基线 6.41s → 最终 5.62s（13 题均值）</div>
              </div>

              <div class="card" style="padding:16px 20px; flex:1; display:flex; flex-direction:column; justify-content:center;">
                <div style="font-size:12px;font-weight:700;color:#D97706;">全量 23 用例模型成本</div>
                <div class="mono" style="font-size:34px;font-weight:800;color:#0F172A;margin-top:2px;">¥0.124</div>
                <div style="font-size:12px;color:#64748B;margin-top:2px;">21 次调用 · 35,893 tokens · 均 ¥0.0059/次</div>
              </div>

              <div class="card" style="padding:16px 20px; flex:1; display:flex; flex-direction:column; justify-content:center;">
                <div style="font-size:12px;font-weight:700;color:#7C3AED;">离线自动化单元测试</div>
                <div class="mono" style="font-size:34px;font-weight:800;color:#0F172A;margin-top:2px;">103 / 103</div>
                <div style="font-size:12px;color:#64748B;margin-top:2px;">5.5 秒全量跑通（业务+AI+安全）</div>
              </div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">09 / 12</span></div>
        </div>
        """),
        "【2:30–2:48】这是实测数据：同一 23 个用例下，两轮迭代将通过率从 47.8% 提升到 100%，关键用例重复三次稳定性从 0/9 提升到 9/9，平均生成耗时 5.6 秒，单次费用不到 6 厘钱，离线 103 个单测全通过。"
    ))

    # ==================== SLIDE 10: SECURITY DEFENSE BENTO ====================
    slides.append((
        wrap_doc(f"""
        <div class="slide-light">
          <div class="hdr">
            <div class="hdr-left">
              <div class="kicker">09 · SECURITY &amp; PRIVACY</div>
              <h1>4 道信任边界 × 6 项可验证安全防护（14/14 真跑通过）</h1>
            </div>
            <div class="hdr-right">覆盖提示、数据、工具、输出、依赖与密钥，全仓扫描 0 泄露</div>
          </div>

          <div style="display:grid; grid-template-columns:1.02fr 0.98fr; gap:20px; flex:1; min-height:0;">
            <!-- Left: 6 security cards in compact 2x3 grid -->
            <div style="display:grid; grid-template-columns:1fr 1fr; gap:12px;">
              <div class="card" style="padding:14px 16px;">
                <span class="pill pill-blue" style="font-size:11px;">P1 · S01–S03</span>
                <div style="font-size:15px;font-weight:800;margin-top:8px;">PII 与日志自动脱敏</div>
                <div style="font-size:12px;color:#64748B;margin-top:5px;line-height:1.5;">学号/手机/邮箱/身份证/密钥离机与入日志前全替换为占位符。</div>
              </div>
              <div class="card" style="padding:14px 16px;">
                <span class="pill pill-rose" style="font-size:11px;">P2 · S04–S06</span>
                <div style="font-size:15px;font-weight:800;margin-top:8px;">直接与间接防注入</div>
                <div style="font-size:12px;color:#64748B;margin-top:5px;line-height:1.5;">system/user 隔离 + XML 定界；入口拦直接注入，清洗外部恶意句段。</div>
              </div>
              <div class="card" style="padding:14px 16px;">
                <span class="pill pill-amber" style="font-size:11px;">P3 · S13</span>
                <div style="font-size:15px;font-weight:800;margin-top:8px;">滑动窗口速率限制</div>
                <div style="font-size:12px;color:#64748B;margin-top:5px;line-height:1.5;">高频调用 AI 接口返 429 与剩余等待秒数，防额度刷爆。</div>
              </div>
              <div class="card" style="padding:14px 16px;">
                <span class="pill pill-green" style="font-size:11px;">P4 · S07–S08</span>
                <div style="font-size:15px;font-weight:800;margin-top:8px;">计划覆盖二次确认</div>
                <div style="font-size:12px;color:#64748B;margin-top:5px;line-height:1.5;">弹窗预览原任务 + 30s 超时自动取消，后端未确认强返 409。</div>
              </div>
              <div class="card" style="padding:14px 16px;">
                <span class="pill pill-purple" style="font-size:11px;">P5 · S09–S11</span>
                <div style="font-size:15px;font-weight:800;margin-top:8px;">Agent 写超时先核库</div>
                <div style="font-size:12px;color:#64748B;margin-top:5px;line-height:1.5;">4 工具白名单 + 20s 确认；写超时先查库核实，禁盲目重试。</div>
              </div>
              <div class="card-soft-green" style="padding:14px 16px;">
                <span class="pill pill-green" style="font-size:11px;">P6 · S12 &amp; S14</span>
                <div style="font-size:15px;font-weight:800;margin-top:8px;">输出阻断与密钥扫描</div>
                <div style="font-size:12px;color:#475569;margin-top:5px;line-height:1.5;">缺字段/非法值阻断保存；扫 186 文件含 dist 与 28 提交 <b>0 泄露</b>。</div>
              </div>
            </div>

            <!-- Right: Dual macOS security UI proofs -->
            <div style="display:flex; flex-direction:column; gap:14px; min-height:0;">
              <div class="mac-frame" style="flex:1;">
                <div class="mac-bar">
                  <span class="dot dot-r"></span><span class="dot dot-y"></span><span class="dot dot-g"></span>
                  <span class="mac-url mono">实拍：学号 / 手机 / 邮箱脱敏后再外发模型</span>
                </div>
                <div class="mac-body"><img src="{img_pii}" style="object-position:center 28%;" /></div>
              </div>
              <div class="mac-frame" style="flex:1;">
                <div class="mac-bar">
                  <span class="dot dot-r"></span><span class="dot dot-y"></span><span class="dot dot-g"></span>
                  <span class="mac-url mono">实拍：覆盖已有正式计划前 30 秒二次确认面板</span>
                </div>
                <div class="mac-body"><img src="{img_ow}" style="object-position:center 86%;" /></div>
              </div>
            </div>
          </div>

          <div class="ftr"><span>StudyPilot v1.0 · 罗心月 (24111302025)</span><span class="mono">10 / 12</span></div>
        </div>
        """),
        "【2:48–3:05】安全方面落实并验证了 6 项防护，14 个安全用例全部真跑通过：包括右侧展示的 PII 自动脱敏外发、覆盖已有计划前的 30 秒二次确认，以及防注入、限流、写超时核库和全仓零密钥泄露。"
    ))

    # ==================== SLIDE 11: LIVE DEMO INTERLUDE (DARK) ====================
    slides.append((
        wrap_doc("""
        <div class="slide-dark">
          <div class="grid-overlay"></div>
          <div style="position:relative;z-index:2;">
            <span class="pill pill-dark mono">LIVE DEMO · ~2 MINUTES</span>
            <h1 style="font-size:40px;font-weight:800;margin-top:14px;letter-spacing:-0.8px;">
              下面切换浏览器，现场演示完整运行链路
            </h1>
            <div style="font-size:15px;color:#94A3B8;margin-top:8px;">
              使用本地测试样例数据（<span class="mono" style="color:#7DD3FC;">http://127.0.0.1:5173</span>），实时触发云端 DeepSeek 模型
            </div>
          </div>

          <div style="position:relative;z-index:2;display:grid;grid-template-columns:repeat(4,1fr);gap:18px;margin-top:44px;flex:1;align-content:center;">
            <div class="glass" style="padding:24px 22px;display:flex;flex-direction:column;justify-content:space-between;min-height:290px;">
              <div>
                <div class="mono" style="font-size:32px;font-weight:800;color:#60A5FA;">01</div>
                <div style="font-size:19px;font-weight:700;margin-top:12px;">首页课程目标</div>
                <div style="font-size:13.5px;color:#CBD5E1;margin-top:10px;line-height:1.6;">展示《软件工程》课程、考试目标（85 分 / 每日 120 分钟）与今日待办。</div>
              </div>
              <div class="mono" style="font-size:11.5px;color:#7DD3FC;">#/ HomeView</div>
            </div>

            <div class="glass" style="padding:24px 22px;display:flex;flex-direction:column;justify-content:space-between;min-height:290px;border-color:rgba(52,211,153,0.4);">
              <div>
                <div class="mono" style="font-size:32px;font-weight:800;color:#34D399;">02</div>
                <div style="font-size:19px;font-weight:700;margin-top:12px;">AI 排期与覆盖确认</div>
                <div style="font-size:13.5px;color:#CBD5E1;margin-top:10px;line-height:1.6;">触发异步 AI 生成 → 查看校验通过与费用 → 保存并演示覆盖二次确认与取消保护。</div>
              </div>
              <div class="mono" style="font-size:11.5px;color:#6EE7B7;">#/plan PlanView</div>
            </div>

            <div class="glass" style="padding:24px 22px;display:flex;flex-direction:column;justify-content:space-between;min-height:290px;">
              <div>
                <div class="mono" style="font-size:32px;font-weight:800;color:#FBBF24;">03</div>
                <div style="font-size:19px;font-weight:700;margin-top:12px;">打卡更新掌握度</div>
                <div style="font-size:13.5px;color:#CBD5E1;margin-top:10px;line-height:1.6;">对首条任务填写完成情况，按建议掌握度提交，进度条即时增长。</div>
              </div>
              <div class="mono" style="font-size:11.5px;color:#FCD34D;">#/progress ProgressView</div>
            </div>

            <div class="glass" style="padding:24px 22px;display:flex;flex-direction:column;justify-content:space-between;min-height:290px;">
              <div>
                <div class="mono" style="font-size:32px;font-weight:800;color:#C084FC;">04</div>
                <div style="font-size:19px;font-weight:700;margin-top:12px;">问答脱敏与防注入</div>
                <div style="font-size:13.5px;color:#CBD5E1;margin-top:10px;line-height:1.6;">① 含学号/手机号提问演示自动脱敏与带出处回答；② 注入语句演示入口拦截。</div>
              </div>
              <div class="mono" style="font-size:11.5px;color:#DDD6FE;">#/ask AskView</div>
            </div>
          </div>

          <div class="ftr-dark"><span>StudyPilot v1.0 · Live Demonstration</span><span class="mono">11 / 12</span></div>
        </div>
        """),
        "【3:05 切浏览器实操】接下来我切到 Chrome 浏览器，用测试样例数据按这 4 步实操演示：首页目标、AI 异步生成计划与覆盖确认、进度打卡更新掌握度、以及资料问答的脱敏与注入拦截。"
    ))

    # ==================== SLIDE 12: SUMMARY, LIMITS & CLOSING (DARK BENTO) ====================
    slides.append((
        wrap_doc("""
        <div class="slide-dark">
          <div class="grid-overlay"></div>
          <div style="position:relative;z-index:2;display:flex;justify-content:space-between;align-items:flex-end;">
            <div>
              <span class="pill pill-dark mono">10 · SUMMARY &amp; NEXT STEPS</span>
              <h1 style="font-size:36px;font-weight:800;margin-top:12px;">总结、适用边界与下一步演进</h1>
            </div>
            <div class="mono" style="font-size:13px;color:#94A3B8;">Release v1.0 · 2026</div>
          </div>

          <div style="position:relative;z-index:2;display:grid;grid-template-columns:1fr 1fr;gap:22px;margin-top:28px;flex:1;">
            <div class="glass" style="padding:26px 28px;border-color:rgba(52,211,153,0.35);display:flex;flex-direction:column;justify-content:space-between;">
              <div>
                <div style="font-size:13px;font-weight:700;color:#34D399;letter-spacing:1px;">DELIVERED &amp; VERIFIED</div>
                <div style="font-size:22px;font-weight:800;margin-top:6px;">已完成交付与适用范围</div>
                <div style="display:flex;flex-direction:column;gap:14px;margin-top:18px;font-size:14.5px;color:#E2E8F0;line-height:1.6;">
                  <div><b style="color:#6EE7B7;">全链路可运行：</b>基础学习闭环 + 异步 AI 规划 + 本地 RAG + 单 Agent Harness + 6 项安全防护。</div>
                  <div><b style="color:#6EE7B7;">全维度可验证：</b>103 单测、23 例 AI 评测、14 例安全测试、9 例回归全部 100% 通过。</div>
                  <div><b style="color:#6EE7B7;">明确适用边界：</b>单人本机备考；单门课 ≤20 知识点、计划窗口 ≤14 天、每日 30–600 分钟。</div>
                </div>
              </div>
              <div class="mono" style="font-size:12px;color:#6EE7B7;margin-top:16px;">GitHub Tags: v0.1 → v0.9 → v1.0 (公开可查验)</div>
            </div>

            <div class="glass" style="padding:26px 28px;border-color:rgba(251,191,36,0.35);display:flex;flex-direction:column;justify-content:space-between;">
              <div>
                <div style="font-size:13px;font-weight:700;color:#FBBF24;letter-spacing:1px;">LIMITATIONS &amp; ROADMAP</div>
                <div style="font-size:22px;font-weight:800;margin-top:6px;">当前限制与下一步改进</div>
                <div style="display:flex;flex-direction:column;gap:14px;margin-top:18px;font-size:14.5px;color:#E2E8F0;line-height:1.6;">
                  <div><b style="color:#FCD34D;">单机无登录与库加密：</b>目前绑定 127.0.0.1；公网/多用户部署前补齐账号鉴权、HTTPS 与库加密。</div>
                  <div><b style="color:#FCD34D;">规则检测的泛化边界：</b>正则对隐性隐私与变形注入存在漏检可能，后续引入轻量安全分类器。</div>
                  <div><b style="color:#FCD34D;">费用硬熔断与历史回滚：</b>增加跨重启每日费用预算上限，以及覆盖正式计划后的历史版本一键恢复。</div>
                </div>
              </div>
              <div class="mono" style="font-size:12px;color:#FCD34D;margin-top:16px;">Next Milestone: v2.0 Multi-User &amp; Budget Guard</div>
            </div>
          </div>

          <div class="glass" style="position:relative;z-index:2;margin-top:22px;padding:16px 26px;display:flex;justify-content:space-between;align-items:center;">
            <div style="font-size:17px;font-weight:700;color:#FFFFFF;">感谢各位老师聆听！欢迎提问与指导</div>
            <div class="mono" style="font-size:13.5px;color:#7DD3FC;">https://github.com/luohao711/StudyPilot</div>
          </div>
        </div>
        """),
        "【4:15–4:35 总结收尾】总结一下，StudyPilot 已完整跑通全部基础与 AI 安全闭环，适用于单人本机备考。我也明确记录了单机无登录、规则检测泛化与费用硬熔断三项限制作为后续演进方向。谢谢老师！"
    ))

    return slides


def main() -> None:
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    slides = build_slides()

    img_paths: list[Path] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1280, "height": 720}, device_scale_factor=2)
        for idx, (html_doc, _) in enumerate(slides, start=1):
            html_file = SRC_DIR / f"slide_{idx:02d}.html"
            html_file.write_text(html_doc, encoding="utf-8")
            page.set_content(html_doc, wait_until="load")
            page.wait_for_timeout(150)
            out_img = RENDER_DIR / f"slide_{idx:02d}.jpg"
            page.screenshot(path=str(out_img), type="jpeg", quality=92)
            img_paths.append(out_img)
            print(f"rendered slide_{idx:02d}.jpg ({out_img.stat().st_size / 1024:.0f} KB)")
        browser.close()

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for idx, (img_path, (_, notes)) in enumerate(zip(img_paths, slides), start=1):
        slide = prs.slides.add_slide(blank)
        slide.shapes.add_picture(str(img_path), Inches(0), Inches(0), width=prs.slide_width, height=prs.slide_height)
        slide.notes_slide.notes_text_frame.text = notes

    prs.save(str(OUT_PPT))
    print(f"\nSaved High-End PPTX: {OUT_PPT} ({OUT_PPT.stat().st_size / 1024:.1f} KB, {len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
