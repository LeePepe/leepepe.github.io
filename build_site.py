#!/usr/bin/env python3
"""
Unified static site builder for LeePepe/leepepe.github.io.
Strictly follows the approved prototype in /Volumes/SSD/Development/handoff/blog-design/:
- Single asset source of truth: /assets/{colors.css, strata-theme.css, blog.css, theme.js}
- Zero YAML frontmatter on any generated .html file (line 1 is always <!doctype html>)
- 100% unified floating capsule header (header.site-header.shell > div.site-header__bar)
  with 首页(/) · 求知(/learn/) · 思考(/thoughts/) · 素材库(/vault/) · Demos(/demos/) · 归档(/archive/) · 标签(/tags/) · 关于(/about/)
- Demos catalog auto-discovers immediate demos/*/index.html galleries and reads notes only in the browser
  and Light / Dark / System theme toggle
- Learn publishing overlays learn/articles-manifest.json onto the 23 base articles by slug;
  reserve concept cards are never bulk-discovered. Lists and standalone post navigation are newest first.
- Quiet editorial list layout (section.page-intro + .layout > .card.card--flush > ol.post-list + aside.aside)
- Quiet editorial article layout (.post-layout > article.card.article > .prose + aside.toc)
  with zero Emoji noise and zero nested box-in-box cards.
"""

from __future__ import annotations

import html
import json
import re
from copy import deepcopy
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
SERIES_DIR = REPO_ROOT / "series"
LEARN_DIR = REPO_ROOT / "learn"
THOUGHTS_DIR = REPO_ROOT / "thoughts"


def resolve_vault_dir(personal_dir: Path | None = None) -> Path:
    """Prefer knowledge-vault, falling back to knowledge; resolve directory aliases."""
    personal_dir = personal_dir if personal_dir is not None else Path.home() / "Development" / "Personal"
    candidates = [personal_dir / name for name in ("knowledge-vault", "knowledge")]
    return next((path for path in candidates if path.is_dir()), candidates[0]).resolve()


VAULT_DIR = resolve_vault_dir()
VAULT_THOUGHTS_DIR = VAULT_DIR / "thoughts"
NASM_SYLLABUS_PATH = VAULT_DIR / "nasm-24-syllabus.json"
SITE_URL = "https://leepepe.github.io"

NAV_ITEMS = [
    ("series", "Series", "/series/"),
    ("learn", "Learn", "/learn/"),
    ("thoughts", "Thoughts", "/thoughts/"),
    ("vault", "Vault", "/vault/"),
    ("demos", "Demos", "/demos/"),
    ("archive", "Archive", "/archive/"),
    ("activity", "Activity ↗", "https://leepepe.github.io/LeePepe/"),
    ("github", "GitHub ↗", "https://github.com/LeePepe"),
]

LINK_MAP = {
    "wwdc27-liquid-glass-and-motion-map.md": "/learn/wwdc27-glass-motion/",
    "concepts/wwdc27-liquid-glass-and-motion-map.md": "/learn/wwdc27-glass-motion/",
    "../concepts/wwdc27-liquid-glass-and-motion-map.md": "/learn/wwdc27-glass-motion/",
    "liquid-glass-optics-and-swiftui-26-27.md": "/learn/liquid-glass-optics/",
    "concepts/liquid-glass-optics-and-swiftui-26-27.md": "/learn/liquid-glass-optics/",
    "../concepts/liquid-glass-optics-and-swiftui-26-27.md": "/learn/liquid-glass-optics/",
    "swiftui-27-shader-and-motion-pipeline.md": "/learn/swiftui-shader-pipeline/",
    "concepts/swiftui-27-shader-and-motion-pipeline.md": "/learn/swiftui-shader-pipeline/",
    "../concepts/swiftui-27-shader-and-motion-pipeline.md": "/learn/swiftui-shader-pipeline/",
    "swiftui-27-scrolling-and-drag-drop-motion.md": "/learn/swiftui-scroll-drag/",
    "concepts/swiftui-27-scrolling-and-drag-drop-motion.md": "/learn/swiftui-scroll-drag/",
    "../concepts/swiftui-27-scrolling-and-drag-drop-motion.md": "/learn/swiftui-scroll-drag/",
    "appkit-uikit-27-modernization.md": "/learn/appkit-uikit-27/",
    "concepts/appkit-uikit-27-modernization.md": "/learn/appkit-uikit-27/",
    "../concepts/appkit-uikit-27-modernization.md": "/learn/appkit-uikit-27/",
    "wwdc-pipeline-and-optical-metaphor-craft.md": "/learn/wwdc-storytelling-craft/",
    "craft/wwdc-pipeline-and-optical-metaphor-craft.md": "/learn/wwdc-storytelling-craft/",
    "../craft/wwdc-pipeline-and-optical-metaphor-craft.md": "/learn/wwdc-storytelling-craft/",
    "wifi-invisible-light.md": "/learn/wifi-invisible-light/",
    "concepts/wifi-invisible-light.md": "/learn/wifi-invisible-light/",
    "../concepts/wifi-invisible-light.md": "/learn/wifi-invisible-light/",
    "science-video-invisible-to-visible.md": "/learn/wifi-invisible-light/#sec-8",
    "craft/science-video-invisible-to-visible.md": "/learn/wifi-invisible-light/#sec-8",
    "../craft/science-video-invisible-to-visible.md": "/learn/wifi-invisible-light/#sec-8",
    "bama-budget-aware-multi-agent.md": "/learn/bama-budget-aware-multi-agent/",
    "concepts/bama-budget-aware-multi-agent.md": "/learn/bama-budget-aware-multi-agent/",
    "../concepts/bama-budget-aware-multi-agent.md": "/learn/bama-budget-aware-multi-agent/",
    "genjutsu-styled-image-generation.md": "/learn/genjutsu-styled-image-generation/",
    "concepts/genjutsu-styled-image-generation.md": "/learn/genjutsu-styled-image-generation/",
    "../concepts/genjutsu-styled-image-generation.md": "/learn/genjutsu-styled-image-generation/",
    "swiftui-26-tabview-sidebar-splitview.md": "/learn/swiftui-26-tabview-sidebar-splitview/",
    "concepts/swiftui-26-tabview-sidebar-splitview.md": "/learn/swiftui-26-tabview-sidebar-splitview/",
    "../concepts/swiftui-26-tabview-sidebar-splitview.md": "/learn/swiftui-26-tabview-sidebar-splitview/",
    "css-content-visibility-virtualization-contract.md": "/learn/css-content-visibility-virtualization-contract/",
    "concepts/css-content-visibility-virtualization-contract.md": "/learn/css-content-visibility-virtualization-contract/",
    "../concepts/css-content-visibility-virtualization-contract.md": "/learn/css-content-visibility-virtualization-contract/",
    "session-rpe-training-load-contract.md": "/learn/session-rpe-training-load-contract/",
    "concepts/session-rpe-training-load-contract.md": "/learn/session-rpe-training-load-contract/",
    "../concepts/session-rpe-training-load-contract.md": "/learn/session-rpe-training-load-contract/",
    "swiftui-sensory-feedback-state-contract.md": "/learn/swiftui-sensory-feedback-state-contract/",
    "concepts/swiftui-sensory-feedback-state-contract.md": "/learn/swiftui-sensory-feedback-state-contract/",
    "../concepts/swiftui-sensory-feedback-state-contract.md": "/learn/swiftui-sensory-feedback-state-contract/",
}

LEARN_ARTICLES: list[dict[str, Any]] = [
    {
        "num": "01",
        "slug": "wwdc27-glass-motion",
        "aliases": [],
        "category": "WWDC 25/26 · Liquid Glass 与动效",
        "title": "WWDC25/26 (OS 26 → OS 27) Liquid Glass 与动效 8 节课全景导读地图",
        "short_title": "WWDC 8 节课全景导读地图",
        "reading_time": "阅读约 8 分钟",
        "updated": "2026-11-09",
        "teaser": "把 UI 拆成「浮在上面的液态光学控制层（Liquid Glass）」与「沉在底下的全画幅内容流（Pipeline）」——8 节课寻宝图、OS 26→27 进化矩阵与按研发场景 10 分钟精准切入指南。",
        "sources": ["concepts/wwdc27-liquid-glass-and-motion-map.md"],
        "tags": ["SwiftUI", "Liquid Glass", "WWDC26"],
    },
    {
        "num": "02",
        "slug": "liquid-glass-optics",
        "aliases": ["swiftui-liquid-glass-wwdc25"],
        "category": "WWDC 25/26 · Liquid Glass 与动效",
        "title": "Liquid Glass 光学第一性原理与 SwiftUI 26→27 实战破案",
        "short_title": "Liquid Glass 光学与 SwiftUI 实战",
        "reading_time": "阅读约 10 分钟",
        "updated": "2026-11-09",
        "teaser": "为什么 Liquid Glass 是实时弯折光线的「液态凸透镜」而非磨砂毛玻璃？为什么严禁玻璃叠玻璃？详解 GlassEffectContainer 共享采样区、有色玻璃映射、Toolbar 防挤爆与 @State Macro。",
        "sources": ["concepts/liquid-glass-optics-and-swiftui-26-27.md"],
        "tags": ["Liquid Glass", "SwiftUI", "光学设计"],
    },
    {
        "num": "03",
        "slug": "swiftui-shader-pipeline",
        "aliases": [],
        "category": "WWDC 25/26 · Liquid Glass 与动效",
        "title": "SwiftUI 27 高级图形与动效管线：Metal Shader 扭曲、时间流与图钉对齐",
        "short_title": "SwiftUI 27 Metal Shader 与动效管线",
        "reading_time": "阅读约 9 分钟",
        "updated": "2026-11-09",
        "teaser": "拆解 Apple Music 级流体封面与实时歌词：三大 Shader 修饰符选型、Domain Warping 二次噪声采样、TimelineView 无状态时间注入，以及 alignmentGuide 图钉孔位反转法。",
        "sources": ["concepts/swiftui-27-shader-and-motion-pipeline.md"],
        "tags": ["SwiftUI", "Metal Shader", "动效管线"],
    },
    {
        "num": "04",
        "slug": "swiftui-scroll-drag",
        "aliases": [],
        "category": "WWDC 25/26 · Liquid Glass 与动效",
        "title": "SwiftUI 27 高性能滚动与多元素拖拽：LazyStack 帧预取与纸牌级重排",
        "short_title": "LazyStack 帧预取与纸牌级拖拽重排",
        "reading_time": "阅读约 11 分钟",
        "updated": "2026-11-09",
        "teaser": "揪出 LazyVStack 子视图 if 过滤导致内存暴涨、onAppear 废掉帧间预取（Prefetching）三大掉帧元凶；用 .reorderContainer + .dragContainer 解锁纸牌接龙级成叠拖拽与非法弹回。",
        "sources": ["concepts/swiftui-27-scrolling-and-drag-drop-motion.md"],
        "tags": ["SwiftUI", "ScrollView", "性能优化"],
    },
    {
        "num": "05",
        "slug": "appkit-uikit-27",
        "aliases": [],
        "category": "WWDC 25/26 · Liquid Glass 与动效",
        "title": "macOS 27 AppKit 与 iOS 27 UIKit 现代化：自由缩放窗口、同心圆角与手势革命",
        "short_title": "AppKit 与 UIKit 27 窗口与手势现代化",
        "reading_time": "阅读约 10 分钟",
        "updated": "2026-11-09",
        "teaser": "iOS 27 让 iPhone 窗口在 Mac 镜像与 iPad 上任意拉伸（UIScreen.main、idiom 与 orientation 彻底失效）；macOS 27 AppKit 告别 mouseDown 阻塞循环，拥抱 NSControl.Events 与容器同心圆角。",
        "sources": ["concepts/appkit-uikit-27-modernization.md"],
        "tags": ["AppKit", "UIKit", "窗口适配"],
    },
    {
        "num": "06",
        "slug": "wwdc-storytelling-craft",
        "aliases": [],
        "category": "叙事与表达技法",
        "title": "WWDC 视觉化与架构讲法拆解：水管数据流、图钉几何与贴纸叙事法",
        "short_title": "WWDC 视觉化与架构讲法拆解",
        "reading_time": "阅读约 8 分钟",
        "updated": "2026-11-09",
        "teaser": "提炼 6 节高分 WWDC 视觉动效课的 8 步剧本骨架：先亮出贴纸/折纸/纸牌玩具靶子，用水管/图钉/透镜替掉公式，故意展示直觉写法翻车，再用 2 行代码完成画面质变。",
        "sources": ["craft/wwdc-pipeline-and-optical-metaphor-craft.md"],
        "tags": ["技术叙事", "WWDC26", "视觉隐喻"],
    },
    {
        "num": "07",
        "slug": "wifi-invisible-light",
        "aliases": [],
        "category": "物理与硬件可视化",
        "title": "如果能看见 WiFi：看不见的光、室内信号破案与科普脚本技法",
        "short_title": "如果能看见 WiFi（概念破案 + 脚本技法）",
        "reading_time": "阅读约 10 分钟",
        "updated": "2026-11-09",
        "teaser": "把可见光波长放大 25 万倍，穿过客厅只需 30 多纳秒——用冰箱反射、鱼缸吸收、微波炉 1 万倍同频轰炸破案室内断网，并附上「把不可见变成可见」的九步科普脚本拆解。",
        "sources": [
            "concepts/wifi-invisible-light.md",
            "craft/science-video-invisible-to-visible.md",
        ],
        "tags": ["WiFi", "物理可视化", "技术叙事"],
    },
    {
        "num": "08",
        "slug": "bama-budget-aware-multi-agent",
        "aliases": ["bama-agent-cli-story-verification"],
        "category": "工程与设计",
        "title": "BAMA：预算感知多智能体路由、Agent CLI 与免 GUI 故事验收架构",
        "short_title": "BAMA 多智能体路由与 Agent CLI",
        "reading_time": "阅读约 8 分钟",
        "updated": "2026-11-15",
        "teaser": "BAMA 不是让大模型盲猜整个 macOS 工程，而是用「按需技能路由（0 上下文闲置开销）+ 应用内建 Socket CLI + 1 Story = 1 Commit 快照门禁」把 GUI 开发拆成确定性流水线 —— 21 个分阶段微技能与 --help 即时发现机制让日常上下文 Token 预算降低 80% 以上，并通过单写者 Socket 保证 CLI 与窗口 100% 状态同步。",
        "sources": ["concepts/bama-budget-aware-multi-agent.md"],
        "tags": ["BAMA", "多智能体路由", "架构分层"],
    },
    {
        "num": "09",
        "slug": "genjutsu-styled-image-generation",
        "aliases": ["genjutsu-three-tier-choreography-gate"],
        "category": "工程与设计",
        "title": "Genjutsu：三尺度视觉编排（cast/paint/bunshin）、风格化视觉生成控制与跨平台契约门禁",
        "short_title": "Genjutsu 三尺度视觉编排与门禁",
        "reading_time": "阅读约 8 分钟",
        "updated": "2026-11-15",
        "teaser": "Genjutsu 管住 AI 视觉与动效不翻车的核心，不是写更长的形容词 Prompt，而是按「单交互（cast）→ 整套风格（paint）→ 整站多代理（bunshin）」三级尺度锁定审批粒度，并用字节级共享块校验 + 真实渲染截图回执（shoot.mjs）替代「只读代码不看画面」的盲审。",
        "sources": ["concepts/genjutsu-styled-image-generation.md"],
        "tags": ["Genjutsu", "视觉编排", "评测门禁"],
    },
    {
        "num": "10",
        "slug": "swiftui-26-tabview-sidebar-splitview",
        "aliases": ["swiftui-26-api-migration-scan-manifest"],
        "category": "WWDC 25/26 · Liquid Glass 与动效",
        "title": "SwiftUI 26+ 导航与 API 演进：TabView / Sidebar / SplitView 液态玻璃自适应架构与确定性迁移扫描",
        "short_title": "SwiftUI 26+ 液态玻璃导航与迁移",
        "reading_time": "阅读约 9 分钟",
        "updated": "2026-11-15",
        "teaser": "iOS 26 / macOS 26 的导航架构升级，本质是把 TabView、Sidebar 与 NavigationSplitView 统一为「悬浮在全画幅内容流之上的自适应液态玻璃胶囊（.sidebarAdaptable + GlassEffectContainer）」，同时配合 scan-manifest 确定性扫描清单淘汰布尔弹窗与旧导航状态。",
        "sources": ["concepts/swiftui-26-tabview-sidebar-splitview.md"],
        "tags": ["SwiftUI", "Liquid Glass", "TabView"],
    },
    {
        "num": "11",
        "slug": "all-weather-gold-real-rate-decoupling",
        "aliases": [],
        "category": "理财与宏观",
        "title": "为什么美债实际利率飙升，黄金却创历史新高？全天候组合里的黄金定价新锚点",
        "short_title": "全天候组合里的黄金定价新锚点",
        "reading_time": "阅读约 6 分钟",
        "updated": "2026-11-21",
        "teaser": "黄金的定价锚已从过去的「10 年期 TIPS 美债实际利率倒数」切换为「全球央行年均 1,000+ 吨去美元化储备 + 主权债务久期对冲」——详解边际买家转移、全天候四象限零信用风险压舱石机制，以及 ETF 与联接 A/C 的费率临界点与 ±5% 再平衡纪律。",
        "sources": ["concepts/all-weather-gold-real-rate-decoupling.md"],
        "tags": ["黄金", "全天候组合", "资产配置"],
    },
    {
        "num": "12",
        "slug": "zone2-cardiac-drift-and-mitochondrial-base",
        "aliases": [],
        "category": "运动与生理科学",
        "title": "二区有氧（Zone 2）的真正标尺：不是看心率区间，而是看「心率漂移率 ＜ 5%」",
        "short_title": "二区有氧的真正标尺：心率漂移率 ＜ 5%",
        "reading_time": "阅读约 6 分钟",
        "updated": "2026-11-21",
        "teaser": "判断一次长跑是不是真正的二区有氧，不能只看年龄公式算出的固定心率区间，而要看 45～60 分钟稳态跑前后半程的「配速-心率解耦率（Pa:Hr）」是否控制在 5% 以内——详解慢肌线粒体 MCT1 乳酸穿梭、LT1 第一乳酸阈值与 1% 脱水率的心血管漂移机制。",
        "sources": ["concepts/zone2-cardiac-drift-and-mitochondrial-base.md"],
        "tags": ["二区有氧", "心率漂移", "跑步科学"],
    },
    {
        "num": "13",
        "slug": "costco-treasure-hunt-and-loss-leader-psychology",
        "aliases": [],
        "category": "商业与行为心理",
        "title": "为什么去 Costco 只想买只烤鸡，出来却花了 1000 块？拆解「寻宝动线」与 14% 毛利上限的反直觉零售哲学",
        "short_title": "Costco 寻宝动线与 14% 毛利上限哲学",
        "reading_time": "阅读约 6 分钟",
        "updated": "2026-11-21",
        "teaser": "Costco 不是靠卖货赚差价的超市，而是用「14% 硬性毛利封顶 + 3,800 个严选 SKU」消除比价防御与选择悖论，再通过年亏数千万的 4.99 美元最深处烤鸡、299 元年费沉没成本心理账户与无路牌可变奖赏寻宝货架，赚走 90%+ 续费率的会员费纯利。",
        "sources": ["concepts/costco-treasure-hunt-and-loss-leader-psychology.md"],
        "tags": ["Costco", "商业模式", "行为经济学"],
    },
    {
        "num": "14",
        "slug": "nasm-ep01-kinetic-chain-three-systems",
        "aliases": [],
        "category": "NASM 运动科学连载",
        "title": "NASM 运动科学连载 Ep.01：动力链三系统总览——骨骼、关节、肌肉与神经如何协同发力",
        "short_title": "NASM Ep.01：动力链三系统协同发力",
        "reading_time": "阅读约 7 分钟",
        "updated": "2026-11-22",
        "teaser": "人体的任何动作都不是单一肌肉孤立收缩的结果，而是由骨骼关节（刚性杠杆与铰链）、肌肉筋膜（主动拉力致动器）与神经系统（30 毫秒闭环控制器）构成的「动力链（Kinetic Chain）」协同输出；详解杠杆换向、30ms 感觉-整合-运动反馈回路与下交叉代偿链。",
        "sources": ["concepts/nasm-ep01-kinetic-chain-three-systems.md"],
        "tags": ["NASM", "动力链", "运动解剖"],
    },
    {
        "num": "15",
        "slug": "rebalancing-bands-and-transaction-drag",
        "aliases": [],
        "category": "理财与宏观",
        "title": "为什么再平衡不是越勤越好：阈值、交易摩擦与波动收割的数学边界",
        "short_title": "再平衡阈值与交易摩擦",
        "reading_time": "阅读约 7 分钟",
        "updated": "2026-11-22",
        "teaser": "再平衡赚的不是“每次卖高买低”的免费收益，而是用可控的漂移换取交易成本、税费与错过趋势之间的折中；当组合偏离还没有跨过成本阈值时，最优动作往往是“不动”。 以 60/40 组合为例，月度强制归位会把每一次小波动都变成交易，而 200/175bp 阈值策略可以把平均交易成本压低到日历策略的约三分之一至四分之一。",
        "sources": ["concepts/rebalancing-bands-and-transaction-drag.md"],
        "tags": ["再平衡", "资产配置", "交易成本"],
    },
    {
        "num": "16",
        "slug": "sleep-debt-and-circadian-recovery",
        "aliases": [],
        "category": "身体与运动科学",
        "title": "睡眠债不是存钱罐：为什么补觉能消除困意，却不能立刻恢复注意力",
        "short_title": "睡眠债与昼夜节律恢复",
        "reading_time": "阅读约 7 分钟",
        "updated": "2026-11-22",
        "teaser": "困意、昼夜节律和注意力损伤不是同一只水池；连续短睡后，一晚补觉可以让人感觉清醒，却不保证持续注意力已经回到基线。",
        "sources": ["concepts/sleep-debt-and-circadian-recovery.md"],
        "tags": ["睡眠", "昼夜节律", "恢复"],
    },
    {
        "num": "17",
        "slug": "heat-pump-cop-temperature-lift",
        "aliases": [],
        "category": "物理与工程",
        "title": "热泵为什么能用 1 度电搬来 3 度热：COP、温差与低温衰减",
        "short_title": "热泵 COP 与温差",
        "reading_time": "阅读约 7 分钟",
        "updated": "2026-11-22",
        "teaser": "热泵不是制造三份热，而是用一份电把两份环境热搬进室内；COP、Carnot 上限和供水温度解释了为什么低温与高温末端会同时抬高电费。",
        "sources": ["concepts/heat-pump-cop-temperature-lift.md"],
        "tags": ["热泵", "COP", "能量守恒"],
    },
    {
        "num": "18",
        "slug": "bond-duration-convexity-total-return",
        "aliases": [],
        "category": "理财与宏观",
        "title": "债券久期不是到期时间：利率冲击下的总回报与凸性",
        "short_title": "债券久期、凸性与总回报",
        "reading_time": "阅读约 8 分钟",
        "updated": "2026-11-22",
        "teaser": "久期不是“还有几年到期”，而是债券全部未来现金流的现值重心；利率上升 1 个百分点时，修正久期约 7 年的组合先损失约 7%，票息与凸性再把这张账单部分拉回。",
        "sources": ["concepts/bond-duration-convexity-total-return.md"],
        "tags": ["债券", "久期", "凸性"],
    },
    {
        "num": "19",
        "slug": "sleep-regularity-and-recovery",
        "aliases": [],
        "category": "科学健康与生活",
        "title": "睡眠规律性不是作息洁癖：同样睡八小时，时钟漂移也会改变恢复",
        "short_title": "睡眠规律性与恢复",
        "reading_time": "阅读约 8 分钟",
        "updated": "2026-11-22",
        "teaser": "睡够时长不等于给生物钟稳定输入；像每天把闹钟拨动一小时，睡眠总量可以相同，昼夜节律却一直在追赶。",
        "sources": ["concepts/sleep-regularity-and-recovery.md"],
        "tags": ["睡眠", "昼夜节律", "恢复"],
    },
    {
        "num": "20",
        "slug": "jevons-paradox-energy-rebound",
        "aliases": [],
        "category": "物理与工程",
        "title": "省下来的能源去哪了：Jevons 悖论与效率反弹的三层机制",
        "short_title": "效率反弹与 Jevons 悖论",
        "reading_time": "阅读约 8 分钟",
        "updated": "2026-11-22",
        "teaser": "效率把完成一次服务的资源成本压低后，需求不一定停在原来的数量；如果新增使用超过节省量，就会出现反弹，极端时总消耗反而上升。",
        "sources": ["concepts/jevons-paradox-energy-rebound.md"],
        "tags": ["Jevons悖论", "能源效率", "反弹效应"],
    },
    {
        "num": "21",
        "slug": "css-content-visibility-virtualization-contract",
        "aliases": [],
        "category": "工程与设计",
        "title": "CSS content-visibility：用渲染跳过给长页面做渐进式虚拟化",
        "short_title": "CSS content-visibility 渐进式虚拟化",
        "reading_time": "阅读约 5 分钟",
        "updated": "2026-11-29",
        "teaser": "长页面不一定要先做 JavaScript 虚拟列表：content-visibility: auto 会让浏览器跳过视口外内容的 layout/paint，但仍把内容留在 DOM 与无障碍树里；搭配 contain-intrinsic-size: auto 500px 可用一个约 500px 的占位高度降低首屏与滚动时的布局成本。",
        "sources": ["concepts/css-content-visibility-virtualization-contract.md"],
        "tags": ["CSS", "渲染性能", "无障碍"],
    },
    {
        "num": "22",
        "slug": "session-rpe-training-load-contract",
        "aliases": [],
        "category": "科学健康与生活",
        "title": "Session-RPE 训练负荷：用一次主观评分捕捉非稳态运动的内部成本",
        "short_title": "Session-RPE 主观训练负荷模型",
        "reading_time": "阅读约 5 分钟",
        "updated": "2026-11-29",
        "teaser": "训练负荷不必先拥有心率带：Foster 的 session-RPE 方法用训练结束约 30 分钟后的全局用力评分乘以训练分钟数，得到可比较的内部负荷；一节 60 分钟、RPE 5 的训练就是 5 × 60 = 300 AU，但 AU 是追踪用单位，不是生理真值。",
        "sources": ["concepts/session-rpe-training-load-contract.md"],
        "tags": ["训练负荷", "session-RPE", "运动建模"],
    },
    {
        "num": "23",
        "slug": "swiftui-sensory-feedback-state-contract",
        "aliases": [],
        "category": "专项编程与评测",
        "title": "SwiftUI sensoryFeedback：让触觉成为状态迁移的副作用，而不是按钮噪声",
        "short_title": "SwiftUI sensoryFeedback 状态迁移触觉",
        "reading_time": "阅读约 5 分钟",
        "updated": "2026-11-29",
        "teaser": ".sensoryFeedback 不是“点击按钮就震一下”的命令，而是监听一个 Equatable trigger 的变化并在 SwiftUI 更新后播放反馈；把 trigger 绑到业务状态迁移，才能避免重绘、重复赋值或异步回调造成重复触觉。",
        "sources": ["concepts/swiftui-sensory-feedback-state-contract.md"],
        "tags": ["SwiftUI", "触觉反馈", "状态机"],
    },
]


def load_learn_articles(manifest_path: Path | None = None) -> list[dict[str, Any]]:
    """Overlay the explicit publish manifest by slug, never discover reserve concept cards.

    learn/articles-manifest.json is a JSON array of article metadata. Existing slugs
    accept partial updates; new slugs need the same required fields as the base list.
    Omitted base articles remain published, and neither input is mutated.
    """
    articles = deepcopy(LEARN_ARTICLES)
    manifest_path = manifest_path if manifest_path is not None else REPO_ROOT / "learn" / "articles-manifest.json"
    if not manifest_path.exists():
        return articles
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(entries, list):
        raise ValueError(f"{manifest_path}: expected an array of article metadata")
    by_slug = {art["slug"]: art for art in articles}
    required = {"num", "slug", "category", "title", "short_title", "reading_time", "updated", "teaser", "sources", "tags"}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("slug"), str) or not entry["slug"]:
            raise ValueError(f"{manifest_path}: each article needs a nonempty slug")
        slug = entry["slug"]
        article = {**by_slug.get(slug, {}), **entry}
        missing = required - article.keys()
        if missing:
            raise ValueError(f"{manifest_path}: {slug} is missing {', '.join(sorted(missing))}")
        if slug in by_slug:
            by_slug[slug].update(entry)
        else:
            articles.append(article)
            by_slug[slug] = article
    return articles


DEFAULT_NASM_SYLLABUS: dict[str, Any] = {
    "series_id": "nasm-fitness-health-24",
    "title": "NASM 运动科学、纠正训练与营养恢复全景体系（7 大模块 · 24 讲）",
    "gating_policy": "one_active_issue_at_a_time: only generate and publish Ep.(N+1) on the next daily tick after Owner marks Ep.N's independent Multica issue as 'done'.",
    "episodes": [
        {
            "ep": 1,
            "ep_code": "Ep.01",
            "module_num": 1,
            "module_title": "模块一：运动解剖与神经控制基础",
            "slug": "nasm-ep01-kinetic-chain-three-systems",
            "title": "动力链三系统总览：骨骼、关节、肌肉与神经如何协同发力",
            "core_mechanisms": "人体运动系统（HMS / Kinetic Chain）三大子系统（神经系统指挥官、骨骼关节杠杆、肌肉发动机）的闭环耦合；运动感觉输入→中枢整合→运动输出的毫秒级反馈回路；为什么任何一个环节卡壳都会引发代偿性损伤。",
            "status": "in_progress",
        },
        {
            "ep": 2,
            "ep_code": "Ep.02",
            "module_num": 1,
            "module_title": "模块一：运动解剖与神经控制基础",
            "slug": "nasm-ep02-motor-unit-spindles-and-gto",
            "title": "神经控制与本体感觉：运动单位募集「大小原则」、肌梭与高尔基腱器（GTO）",
            "core_mechanisms": "运动单位（Motor Unit）与全或无定律；Henneman 大小原则（低阈值慢肌到高阈值快肌的顺序募集）；肌梭（监测长度与速度→触发牵张反射防拉伤）与高尔基腱器 GTO（监测张力→按压 30 秒触发自源性抑制防断裂）的拮抗保护机制。",
            "status": "pending",
        },
        {
            "ep": 3,
            "ep_code": "Ep.03",
            "module_num": 1,
            "module_title": "模块一：运动解剖与神经控制基础",
            "slug": "nasm-ep03-sliding-filament-and-muscle-fiber-types",
            "title": "肌肉微观构造与收缩力学：肌丝滑行学说、快慢肌纤维与三类收缩模式",
            "core_mechanisms": "肌束→肌纤维→肌原纤维→肌节（Sarcomere）层级；肌球蛋白横桥与肌动蛋白结合的钙离子（Ca2+）与 ATP 驱动机制；I 型慢肌 vs IIa/IIx 快肌的线粒体/毛细血管/疲劳速率对比；向心、等长、离心收缩的力输出排序。",
            "status": "pending",
        },
        {
            "ep": 4,
            "ep_code": "Ep.04",
            "module_num": 1,
            "module_title": "模块一：运动解剖与神经控制基础",
            "slug": "nasm-ep04-arthrokinematics-and-joint-centration",
            "title": "关节分类与关节运动学：滑膜关节、滚动/滑动/旋转与关节共轴性",
            "core_mechanisms": "骨运动学 vs 关节运动学（Arthrokinematics）；滑膜关节的三大运动（滚动 Roll、滑动 Slide、旋转 Spin）与凹凸定律；为什么没有“滑动”只有“滚动”会导致肩峰撞击或膝关节软骨磨损；关节共轴性（Joint Centration）。",
            "status": "pending",
        },
        {
            "ep": 5,
            "ep_code": "Ep.05",
            "module_num": 2,
            "module_title": "模块二：能量代谢、心肺生理与内分泌",
            "slug": "nasm-ep05-three-bioenergetic-pathways",
            "title": "三大能量系统与底物切换：ATP-PCr、无氧糖酵解与有氧氧化的无缝交接",
            "core_mechanisms": "ATP 肌细胞内仅够维持 2~3 秒的存量限制；磷酸原系统（0~15 秒极限力量，3~5 分钟组间恢复）、无氧糖酵解（15~120 秒肌肥大主供能与氢离子 H+ 酸痛真相）、有氧氧化系统的功率-容量权衡与混合供能曲线。",
            "status": "pending",
        },
        {
            "ep": 6,
            "ep_code": "Ep.06",
            "module_num": 2,
            "module_title": "模块二：能量代谢、心肺生理与内分泌",
            "slug": "nasm-ep06-cardiorespiratory-vt1-vt2-and-epoc",
            "title": "心肺气体交换与双阈值模型：VT1/VT2 通气阈值、VO2max 与 EPOC",
            "core_mechanisms": "Fick 公式（VO2 = 心输出量 Q × 动静脉氧差 a-vO2 diff）；第一通气阈值（VT1，有氧底线/说话测试临界点）与第二通气阈值（VT2，无氧阈值/乳酸急剧堆积点）；运动后过量氧耗（EPOC）的真实量级与生理修复成本。",
            "status": "pending",
        },
        {
            "ep": 7,
            "ep_code": "Ep.07",
            "module_num": 2,
            "module_title": "模块二：能量代谢、心肺生理与内分泌",
            "slug": "nasm-ep07-exercise-endocrinology-hormones",
            "title": "运动内分泌学：睾酮、生长激素、皮质醇与胰岛素在训练中的合成与分解博弈",
            "core_mechanisms": "合成代谢激素（睾酮、IGF-1、生长激素 GH、胰岛素）vs 分解代谢激素（皮质醇 Cortisol、肾上腺素/去甲肾上腺素）；大肌群复合动作与短间歇如何触发急性激素响应；为什么单次训练超过 75~90 分钟会导致皮质醇反超并分解肌肉。",
            "status": "pending",
        },
        {
            "ep": 8,
            "ep_code": "Ep.08",
            "module_num": 3,
            "module_title": "模块三：运动生物力学",
            "slug": "nasm-ep08-anatomical-planes-and-levers",
            "title": "三大解剖平面与人体杠杆：矢状面、额状面、水平面与力矩（Torque）设计",
            "core_mechanisms": "矢状面（屈伸）、额状面（外展内收/侧屈）、水平面（旋转）与对应运动轴；人体第一、二、三类杠杆（为什么人体绝大多数关节是“费力但赚速度”的第三类杠杆）；力矩 = 力 × 力臂（如何通过微调哑铃距离改变动作难度）。",
            "status": "pending",
        },
        {
            "ep": 9,
            "ep_code": "Ep.09",
            "module_num": 3,
            "module_title": "模块三：运动生物力学",
            "slug": "nasm-ep09-length-tension-and-force-couples",
            "title": "长度-张力关系与力偶（Force-Couple）：为什么肌肉太紧或太松都发不出最大力",
            "core_mechanisms": "肌节最佳静息长度（横桥重叠数量最大化）与长度-张力钟形曲线；原动肌/协同肌/稳定肌/拮抗肌的动态分工；力偶关系（前锯肌+上下斜方肌协同驱动肩胛骨上回旋，腹肌+臀肌协同控制骨盆后倾）。",
            "status": "pending",
        },
        {
            "ep": 10,
            "ep_code": "Ep.10",
            "module_num": 3,
            "module_title": "模块三：运动生物力学",
            "slug": "nasm-ep10-altered-reciprocal-inhibition-and-synergistic-dominance",
            "title": "神经肌肉失衡机制：改变的交互抑制与协同肌主导代偿",
            "core_mechanisms": "Sherrington 交互抑制定律；改变的交互抑制（久坐导致髂腰肌过紧，通过神经反射强行关停拮抗肌臀大肌）；协同肌主导（Synergistic Dominance：臀大肌罢工后，膕绳肌与竖脊肌被迫越俎代庖，引发大腿后侧拉伤与下背痛）；关节运动学改变与累积损伤周期（Cumulative Injury Cycle）。",
            "status": "pending",
        },
        {
            "ep": 11,
            "ep_code": "Ep.11",
            "module_num": 4,
            "module_title": "模块四：体态评估与 CES 纠正性训练体系",
            "slug": "nasm-ep11-static-posture-three-distortion-syndromes",
            "title": "静态体态与三大失衡模式：上交叉、下交叉与旋前变形综合征",
            "core_mechanisms": "动力链五大观测检查点（足踝、膝、LPHC 腰盆髋复合体、肩、头颈）；Janda 上交叉综合征（胸大肌/胸小肌/上斜方肌过紧 vs 深层颈屈肌/中下斜方肌过弱）、下交叉综合征（髋屈肌/竖脊肌过紧 vs 腹肌/臀大肌过弱）、旋前变形综合征（腓肠肌/比目鱼肌/内收肌过紧 vs 胫骨前肌/胫骨后肌/臀中肌过弱）。",
            "status": "pending",
        },
        {
            "ep": 12,
            "ep_code": "Ep.12",
            "module_num": 4,
            "module_title": "模块四：体态评估与 CES 纠正性训练体系",
            "slug": "nasm-ep12-dynamic-movement-assessments-ohsa",
            "title": "动态动作筛查（OHSA 过顶深蹲 & 单腿蹲）：从代偿动作直接反推紧绷与薄弱肌群",
            "core_mechanisms": "为什么静态站姿正常的人一动就暴露代偿；过顶深蹲评估（OHSA）正面观（脚尖外展、膝内扣）与侧面观（躯干过度前倾、腰椎过度反弓、手臂前掉）的完整生物力学破案矩阵；单腿深蹲与推/拉评估补充。",
            "status": "pending",
        },
        {
            "ep": 13,
            "ep_code": "Ep.13",
            "module_num": 4,
            "module_title": "模块四：体态评估与 CES 纠正性训练体系",
            "slug": "nasm-ep13-ces-corrective-exercise-continuum",
            "title": "NASM-CES 纠正训练连续体四步法：抑制 → 拉长 → 激活 → 整合",
            "core_mechanisms": "为什么直接练弱肌没用（拮抗肌还在持续释放抑制信号）；第一步抑制（SMR 泡沫轴降低过活跃肌张力）→ 第二步拉长（静态/神经肌肉拉伸恢复延展性）→ 第三步激活（位置等长收缩与慢速离心孤立唤醒弱肌）→ 第四步整合（多平面功能性协同发力）的严格顺序。",
            "status": "pending",
        },
        {
            "ep": 14,
            "ep_code": "Ep.14",
            "module_num": 5,
            "module_title": "模块五：六大专项训练技术模块",
            "slug": "nasm-ep14-flexibility-training-continuum",
            "title": "柔韧性训练科学：筋膜网络、自源性抑制与三级柔韧连续体",
            "core_mechanisms": "Davis 定律与软组织粘连重塑；纠正性柔韧（SMR + 静态拉伸 30 秒，依赖自源性抑制）、主动柔韧（主动孤立拉伸 AIS 保持 1~2 秒重复 5~10 次，依赖交互抑制）、功能性柔韧（动态拉伸，神经预热）的适用阶段与禁忌。",
            "status": "pending",
        },
        {
            "ep": 15,
            "ep_code": "Ep.15",
            "module_num": 5,
            "module_title": "模块五：六大专项训练技术模块",
            "slug": "nasm-ep15-core-and-balance-stabilization",
            "title": "核心与平衡训练科学：深层局部稳定系统、腹内压（IAP）与本体感觉进阶",
            "core_mechanisms": "局部稳定系统（腹横肌、多裂肌、内斜肌、盆底肌、膈肌——富含 I 型肌纤维，在四肢移动前提前收缩稳住椎间）vs 整体稳定/运动系统（腹直肌、竖脊肌、背阔肌）；Drawing-in（吸腹激活腹横肌）vs Bracing（腹部绷紧建立 360 度腹内压刚性气缸）；平衡训练三级进阶。",
            "status": "pending",
        },
        {
            "ep": 16,
            "ep_code": "Ep.16",
            "module_num": 5,
            "module_title": "模块五：六大专项训练技术模块",
            "slug": "nasm-ep16-plyometric-stretch-shortening-cycle",
            "title": "超等长（Plyometric）与反应力量：牵张-缩短周期（SSC）与摊销期弹簧机制",
            "core_mechanisms": "串联弹性成分（SEC 肌腱储能）与牵张反射的叠加效应；SSC 三阶段：离心加载期（预拉伸储能）→ 摊销期（Amortization Phase，过渡时间必须极短，过长则弹性势能化为热能散失）→ 向心释放期；落地缓冲稳定→超等长力量→超等长爆发力三级进阶。",
            "status": "pending",
        },
        {
            "ep": 17,
            "ep_code": "Ep.17",
            "module_num": 5,
            "module_title": "模块五：六大专项训练技术模块",
            "slug": "nasm-ep17-saq-and-three-stage-cardio",
            "title": "SAQ（速度/敏捷/快速反应）与基于 VT1/VT2 的三阶段心肺编程",
            "core_mechanisms": "速度（直线最大位移率与前侧力学 Frontside Mechanics：踝背屈、屈膝屈髋三关节同步）、敏捷（减速与变向离心制动能力）、快速反应（视觉/听觉信号下的神经反应时）；NASM Stage 1（低于 VT1 稳态恢复）、Stage 2（VT1~VT2 有氧耐力间歇）、Stage 3（高于 VT2 无氧爆发间歇）的工作/休息比设计。",
            "status": "pending",
        },
        {
            "ep": 18,
            "ep_code": "Ep.18",
            "module_num": 6,
            "module_title": "模块六：OPT 模型五阶段与周期化编程",
            "slug": "nasm-ep18-opt-model-and-phase1-stabilization",
            "title": "OPT 模型总览与 Phase 1（稳定耐力）：4-2-1 慢离心节拍如何重塑结缔组织",
            "core_mechanisms": "NASM OPT 模型三大层级（稳定层、力量层、爆发层）与五个阶段的递进逻辑；Phase 1 急性变量（12~20 次、50%~70% 1RM、4-2-1 节拍：4 秒离心下落、2 秒底端等长保持、1 秒向心起身）；为什么慢离心与等长停顿是强化肌腱/韧带胶原纤维排列与校准动作模式的必经底座。",
            "status": "pending",
        },
        {
            "ep": 19,
            "ep_code": "Ep.19",
            "module_num": 6,
            "module_title": "模块六：OPT 模型五阶段与周期化编程",
            "slug": "nasm-ep19-opt-phase2-strength-endurance-and-phase3-hypertrophy",
            "title": "OPT Phase 2（力量耐力）与 Phase 3（肌肥大）：稳定超级组与肌肥大三大机制",
            "core_mechanisms": "Phase 2 核心设计：生物力学同源超级组（1 个大重量主肌群动作 8~12 次 + 立即无间歇接 1 个稳定挑战动作 8~12 次，如杠铃卧推接瑞士球俯卧撑）；Phase 3（肌肥大）三大生理驱动力：机械张力（75%~85% 1RM）、代谢压力（6~12 次、2-0-2 节拍、60 秒短间歇）与肌纤维重塑。",
            "status": "pending",
        },
        {
            "ep": 20,
            "ep_code": "Ep.20",
            "module_num": 6,
            "module_title": "模块六：OPT 模型五阶段与周期化编程",
            "slug": "nasm-ep20-opt-phase4-max-strength-and-phase5-power",
            "title": "OPT Phase 4（最大力量）与 Phase 5（爆发力）：高阈值神经募集与力-速度曲线",
            "core_mechanisms": "Phase 4（最大力量）：85%~100% 1RM、1~5 次、3~5 分钟长间歇（完全恢复 ATP-PCr），依靠运动单位同步募集、放电频率（Rate Coding）与降低高尔基腱器抑制提升绝对力量；Phase 5（爆发力）：力（Force）× 速度（Velocity）复合超级组（1 个 85%+ 1RM 大重量动作激活高阈值神经 + 立即接 1 个 30%~45% 1RM 或自重爆发动作全速释放，利用激活后增强效应 PAP）。",
            "status": "pending",
        },
        {
            "ep": 21,
            "ep_code": "Ep.21",
            "module_num": 6,
            "module_title": "模块六：OPT 模型五阶段与周期化编程",
            "slug": "nasm-ep21-periodization-gas-and-deload",
            "title": "训练周期化（Periodization）与疲劳管理：一般适应综合征（GAS）与减载周设计",
            "core_mechanisms": "Hans Selye 一般适应综合征三阶段：警觉反应期（Alarm Reaction，DOMS 延迟性酸痛与短暂能力下降）→ 抵抗发展期（Resistance Development，超量恢复 Supercompensation）→ 衰竭期（Exhaustion，过度训练综合征 OTS）；宏周期（年）、中周期（月，Phase 1/2/3 轮转）、微周期（周）与线性 vs 每日波动周期化（DUP）编排。",
            "status": "pending",
        },
        {
            "ep": 22,
            "ep_code": "Ep.22",
            "module_num": 7,
            "module_title": "模块七：运动营养（NASM-CNC）与睡眠/HRV 恢复科学",
            "slug": "nasm-ep22-energy-balance-neat-and-body-recomposition",
            "title": "能量平衡、NEAT 与身体成分重塑：为什么节食加上过量有氧反而掉肌肉降代谢",
            "core_mechanisms": "每日总能量消耗（TDEE）四部分占比：基础代谢 BMR（~60%~70%）、非运动性日常活动消耗 NEAT（~15%~30%，个体差异最大）、食物热效应 TEF（~10%，蛋白质高达 20%~30%）、运动消耗 EAT（~5%~10%）；大幅热量缺口触发的代谢适应（下调 NEAT 与甲状腺素 T3）；减脂不掉肌的黄金赤字（300~500 kcal/d）与力量训练保肌信号。",
            "status": "pending",
        },
        {
            "ep": 23,
            "ep_code": "Ep.23",
            "module_num": 7,
            "module_title": "模块七：运动营养（NASM-CNC）与睡眠/HRV 恢复科学",
            "slug": "nasm-ep23-macronutrients-leucine-threshold-and-supplements",
            "title": "宏量营养素与循证补剂机制：蛋白质「亮氨酸阈值」、糖原窗口与肌酸/咖啡因原理",
            "core_mechanisms": "肌蛋白合成（MPS）的 mTOR 开关与「亮氨酸阈值（单餐需含 2.5~3g 亮氨酸，约合 25~40g 优质蛋白）」；每日 1.6~2.2g/kg 蛋白质均匀分布在 3~4 餐的合成效率对比；碳水化合物与肌糖原/肝糖原恢复速率；ISSN/NASM A 级循证补剂底层机制：一水肌酸（扩充 PCr 磷酸肌酸池与细胞水合）与咖啡因（拮抗腺苷受体降低 RPE 主观疲劳度）。",
            "status": "pending",
        },
        {
            "ep": 24,
            "ep_code": "Ep.24",
            "module_num": 7,
            "module_title": "模块七：运动营养（NASM-CNC）与睡眠/HRV 恢复科学",
            "slug": "nasm-ep24-sleep-architecture-hrv-and-autonomic-recovery",
            "title": "睡眠结构、HRV 与自主神经恢复闭环：如何用晨间生理数据动态导航训练强度",
            "core_mechanisms": "睡眠 90 分钟周期中慢波深睡（SWS，释放全天 70%+ 生长激素脉冲修复肌肉与结缔组织）与快速眼动期（REM，巩固神经肌肉运动技能记忆）的分工；心率变异性（HRV / RMSSD）反映迷走神经（副交感）张力的原理；基于 7 日晨间 HRV 基线走廊与静息心率（RHR）的自动调节训练（Autoregulation）决策矩阵。",
            "status": "pending",
        },
    ],
}

WWDC_SERIES_EPISODES: list[dict[str, Any]] = [
    {
        "ep": 1,
        "ep_code": "Ep.01",
        "module_num": 1,
        "module_title": "模块一：液态玻璃光学与自适应导航架构",
        "slug": "wwdc27-glass-motion",
        "title": "WWDC25/26 (OS 26 → OS 27) Liquid Glass 与动效 8 节课全景导读地图",
        "core_mechanisms": "把 UI 拆成「浮在上面的液态光学控制层（Liquid Glass）」与「沉在底下的全画幅内容流（Pipeline）」——8 节课寻宝图、OS 26→27 进化矩阵与按研发场景 10 分钟精准切入指南。",
    },
    {
        "ep": 2,
        "ep_code": "Ep.02",
        "module_num": 1,
        "module_title": "模块一：液态玻璃光学与自适应导航架构",
        "slug": "liquid-glass-optics",
        "title": "Liquid Glass 光学第一性原理与 SwiftUI 26→27 实战破案",
        "core_mechanisms": "为什么 Liquid Glass 是实时弯折光线的「液态凸透镜」而非磨砂毛玻璃？为什么严禁玻璃叠玻璃？详解 GlassEffectContainer 共享采样区、有色玻璃映射、Toolbar 防挤爆与 @State Macro。",
    },
    {
        "ep": 3,
        "ep_code": "Ep.03",
        "module_num": 1,
        "module_title": "模块一：液态玻璃光学与自适应导航架构",
        "slug": "swiftui-26-tabview-sidebar-splitview",
        "title": "SwiftUI 26+ 导航与 API 演进：TabView / Sidebar / SplitView 液态玻璃自适应架构与确定性迁移扫描",
        "core_mechanisms": "iOS 26 / macOS 26 的导航架构升级，本质是把 TabView、Sidebar 与 NavigationSplitView 统一为「悬浮在全画幅内容流之上的自适应液态玻璃胶囊（.sidebarAdaptable + GlassEffectContainer）」，同时配合 scan-manifest 确定性扫描清单淘汰布尔弹窗与旧导航状态。",
    },
    {
        "ep": 4,
        "ep_code": "Ep.04",
        "module_num": 2,
        "module_title": "模块二：Metal 渲染管线、高性能滚动与跨端窗口现代化",
        "slug": "swiftui-shader-pipeline",
        "title": "SwiftUI 27 高级图形与动效管线：Metal Shader 扭曲、时间流与图钉对齐",
        "core_mechanisms": "拆解 Apple Music 级流体封面与实时歌词：三大 Shader 修饰符选型、Domain Warping 二次噪声采样、TimelineView 无状态时间注入，以及 alignmentGuide 图钉孔位反转法。",
    },
    {
        "ep": 5,
        "ep_code": "Ep.05",
        "module_num": 2,
        "module_title": "模块二：Metal 渲染管线、高性能滚动与跨端窗口现代化",
        "slug": "swiftui-scroll-drag",
        "title": "SwiftUI 27 高性能滚动与多元素拖拽：LazyStack 帧预取与纸牌级重排",
        "core_mechanisms": "揪出 LazyVStack 子视图 if 过滤导致内存暴涨、onAppear 废掉帧间预取（Prefetching）三大掉帧元凶；用 .reorderContainer + .dragContainer 解锁纸牌接龙级成叠拖拽与非法弹回。",
    },
    {
        "ep": 6,
        "ep_code": "Ep.06",
        "module_num": 2,
        "module_title": "模块二：Metal 渲染管线、高性能滚动与跨端窗口现代化",
        "slug": "appkit-uikit-27",
        "title": "macOS 27 AppKit 与 iOS 27 UIKit 现代化：自由缩放窗口、同心圆角与手势革命",
        "core_mechanisms": "iOS 27 让 iPhone 窗口在 Mac 镜像与 iPad 上任意拉伸（UIScreen.main、idiom 与 orientation 彻底失效）；macOS 27 AppKit 告别 mouseDown 阻塞循环，拥抱 NSControl.Events 与容器同心圆角。",
    },
]


_EMOJI_STRIP_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]+"
)


def strip_emoji(text: str) -> str:
    return re.sub(r"\s+", " ", _EMOJI_STRIP_RE.sub("", text)).strip()


def load_nasm_syllabus() -> dict[str, Any]:
    if NASM_SYLLABUS_PATH.exists():
        try:
            data = json.loads(NASM_SYLLABUS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("episodes"), list) and data["episodes"]:
                return data
        except (OSError, ValueError, TypeError):
            pass
    return DEFAULT_NASM_SYLLABUS


def build_structured_series() -> list[dict[str, Any]]:
    """Build STRUCTURED_SERIES dynamically from nasm-24-syllabus.json and WWDC 25/26 series metadata."""
    nasm_raw = load_nasm_syllabus()
    nasm_episodes: list[dict[str, Any]] = []
    for raw_ep in nasm_raw.get("episodes", []):
        slug = str(raw_ep.get("slug", "")).strip()
        md_exists = bool(slug) and (VAULT_DIR / "concepts" / f"{slug}.md").exists()
        ep_num = int(raw_ep.get("ep", len(nasm_episodes) + 1))
        ep_code = str(raw_ep.get("ep_code") or f"Ep.{ep_num:02d}")
        nasm_episodes.append(
            {
                "ep": ep_num,
                "ep_code": ep_code,
                "module_num": int(raw_ep.get("module_num", 1)),
                "module_title": strip_emoji(str(raw_ep.get("module_title", ""))),
                "slug": slug,
                "title": strip_emoji(str(raw_ep.get("title", ""))),
                "core_mechanisms": strip_emoji(str(raw_ep.get("core_mechanisms", ""))),
                "published": md_exists,
                "url": f"/learn/{slug}/" if md_exists else None,
                "status_label": "已发布 · 可阅读" if md_exists else "待解锁",
            }
        )

    wwdc_episodes: list[dict[str, Any]] = []
    for raw_ep in WWDC_SERIES_EPISODES:
        slug = str(raw_ep["slug"]).strip()
        wwdc_episodes.append(
            {
                "ep": int(raw_ep["ep"]),
                "ep_code": str(raw_ep["ep_code"]),
                "module_num": int(raw_ep["module_num"]),
                "module_title": strip_emoji(str(raw_ep["module_title"])),
                "slug": slug,
                "title": strip_emoji(str(raw_ep["title"])),
                "core_mechanisms": strip_emoji(str(raw_ep["core_mechanisms"])),
                "published": True,
                "url": f"/learn/{slug}/",
                "status_label": "已发布 · 可阅读",
            }
        )

    def group_modules(episodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        modules: list[dict[str, Any]] = []
        by_num: dict[int, dict[str, Any]] = {}
        for ep in episodes:
            m_num = ep["module_num"]
            if m_num not in by_num:
                mod = {
                    "module_num": m_num,
                    "module_title": ep["module_title"],
                    "episodes": [],
                    "published_count": 0,
                }
                by_num[m_num] = mod
                modules.append(mod)
            by_num[m_num]["episodes"].append(ep)
            if ep["published"]:
                by_num[m_num]["published_count"] += 1
        return modules

    nasm_modules = group_modules(nasm_episodes)
    nasm_pub_count = sum(1 for e in nasm_episodes if e["published"])
    wwdc_modules = group_modules(wwdc_episodes)
    wwdc_pub_count = sum(1 for e in wwdc_episodes if e["published"])

    return [
        {
            "series_id": "nasm-fitness-health-24",
            "url": "/series/nasm-fitness-health-24/",
            "badge": "体系连载 · 7 大模块 · 24 讲",
            "title": "NASM 运动科学、纠正训练与营养恢复全景体系",
            "short_title": "NASM 运动科学 24 讲",
            "subtitle": "从动力链三系统（神经、骨骼关节、肌肉）出发，贯通能量代谢、运动生物力学、CES 四步纠正训练、OPT 五阶段周期化编程与运动营养睡眠恢复——按 7 大模块、24 讲递进拆解，读完一讲标 Done 解锁下一讲。",
            "reading_gate": "读完标 Done 解锁下一讲",
            "total_count": len(nasm_episodes),
            "published_count": nasm_pub_count,
            "module_count": len(nasm_modules),
            "episodes": nasm_episodes,
            "modules": nasm_modules,
            "tags": ["NASM", "动力链", "运动解剖", "纠正训练", "运动营养"],
        },
        {
            "series_id": "wwdc-liquid-glass-motion",
            "url": "/series/wwdc-liquid-glass-motion/",
            "badge": "体系专栏 · 2 大模块 · 6 讲 · 已完结",
            "title": "WWDC 25/26 (OS 26 → OS 27) Liquid Glass 与动效体系",
            "short_title": "WWDC Liquid Glass 与动效体系",
            "subtitle": "把 Apple OS 26 → OS 27 的视觉与交互升级拆成「浮在上面的液态光学控制层（Liquid Glass）」与「沉在底下的全画幅内容动效管线（Shader / Scroll / Window）」两大模块，6 讲全部完结。",
            "reading_gate": "2 大模块 · 6 讲 · 已完结",
            "total_count": len(wwdc_episodes),
            "published_count": wwdc_pub_count,
            "module_count": len(wwdc_modules),
            "episodes": wwdc_episodes,
            "modules": wwdc_modules,
            "tags": ["SwiftUI", "Liquid Glass", "WWDC26", "Metal Shader", "AppKit"],
        },
    ]


STRUCTURED_SERIES: list[dict[str, Any]] = build_structured_series()


def format_cn_date(iso_date: str) -> str:
    parts = iso_date.split("-")
    if len(parts) == 3:
        return f"{int(parts[0])} 年 {int(parts[1])} 月 {int(parts[2])} 日"
    return iso_date


def strip_frontmatter_and_h1(md_text: str) -> str:
    text = md_text.strip()
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            text = parts[2].strip()
    lines = text.splitlines()
    out_lines = []
    skipped_h1 = False
    for line in lines:
        if not skipped_h1 and line.startswith("# "):
            skipped_h1 = True
            continue
        out_lines.append(line)
    return "\n".join(out_lines).strip()


def strip_html_tags(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


_SYNTAX_KEYWORDS = {
    "swift", "func", "let", "var", "struct", "enum", "class", "protocol", "extension",
    "if", "else", "for", "in", "while", "switch", "case", "default", "return", "break",
    "continue", "guard", "where", "import", "private", "public", "internal", "fileprivate",
    "open", "static", "mutating", "async", "await", "throws", "try", "catch", "some", "any",
    "self", "Self", "super", "init", "deinit", "true", "false", "nil", "inout", "override",
    "final", "lazy", "weak", "unowned", "as", "is",
    "kernel", "vertex", "fragment", "constant", "device", "threadgroup", "thread",
    "float", "float2", "float3", "float4", "half", "half2", "half3", "half4", "int",
    "uint", "uint2", "bool", "void", "include", "using", "namespace", "metal", "const",
    "def", "from", "lambda", "with", "yield", "None", "True", "False", "and", "or", "not",
    "export", "function", "local", "echo", "fi", "then", "do", "done",
}

_TOKEN_RE = re.compile(
    r"(?P<cmt>//[^\n]*|/\*[\s\S]*?\*/|#(?![include\w])[^\n]*)"
    r"|(?P<str>\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*')"
    r"|(?P<attr>@[A-Za-z_][A-Za-z0-9_]*|\[\[[A-Za-z0-9_:]+\]\])"
    r"|(?P<num>\b\d+(?:\.\d+)?(?:f|h|u|L|ms|s|px|rem|em|deg|%)?\b)"
    r"|(?P<ident>\b[A-Za-z_][A-Za-z0-9_]*\b)"
)


def highlight_code(code_str: str) -> str:
    """Syntax highlighter producing prototype Rouge classes (.c1, .s, .kd, .kt, .nf, .mi)."""
    out: list[str] = []
    last = 0
    for m in _TOKEN_RE.finditer(code_str):
        if m.start() > last:
            out.append(html.escape(code_str[last:m.start()]))
        tok = m.group(0)
        escaped = html.escape(tok)
        if m.group("cmt"):
            out.append(f'<span class="c1">{escaped}</span>')
        elif m.group("str"):
            out.append(f'<span class="s">{escaped}</span>')
        elif m.group("attr"):
            out.append(f'<span class="kd">{escaped}</span>')
        elif m.group("num"):
            out.append(f'<span class="mi">{escaped}</span>')
        elif m.group("ident"):
            after = code_str[m.end():m.end() + 1]
            before = code_str[max(0, m.start() - 1):m.start()]
            if tok in _SYNTAX_KEYWORDS:
                out.append(f'<span class="kd">{escaped}</span>')
            elif tok[0].isupper():
                out.append(f'<span class="kt">{escaped}</span>')
            elif after == "(" or before == ".":
                out.append(f'<span class="nf">{escaped}</span>')
            else:
                out.append(escaped)
        else:
            out.append(escaped)
        last = m.end()
    if last < len(code_str):
        out.append(html.escape(code_str[last:]))
    return "".join(out)


def format_inline(text: str) -> str:
    code_spans: list[str] = []

    def save_code(match: re.Match[str]) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{html.escape(match.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    text = re.sub(r"`([^`]+)`", save_code, text)
    text = html.escape(strip_emoji(text))

    def replace_math(match: re.Match[str]) -> str:
        expr = match.group(1)
        expr = re.sub(r"\^\{([^}]+)\}", r"<sup>\1</sup>", expr)
        expr = re.sub(r"\^(\d+)", r"<sup>\1</sup>", expr)
        return expr

    text = re.sub(r"\$([^$]+)\$", replace_math, text)

    def replace_link(match: re.Match[str]) -> str:
        label_raw = match.group(1)
        url_raw = html.unescape(match.group(2)).strip()
        mapped_url = LINK_MAP.get(url_raw, url_raw)
        label_html = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", label_raw)
        return f'<a href="{html.escape(mapped_url, quote=True)}">{label_html}</a>'

    text = re.sub(r"\[([^\]]+)\]\(((?:[^()\s]|\([^()\s]*\))+)\)", replace_link, text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", text)

    for idx, span in enumerate(code_spans):
        text = text.replace(f"\x00CODE{idx}\x00", span)

    return text


def normalize_h2_title(raw_h2: str, is_companion: bool = False) -> str:
    t = strip_emoji(raw_h2)
    t_no_paren = re.sub(r"（[^）]*）|\([^)]*\)", "", t).strip()
    if "一句话本质" in t or "一句话公式" in t:
        return "附篇一句话结论" if is_companion else "一句话结论"
    if "核心痛点直答" in t:
        return "核心痛点问答"
    if "立即可用清单" in t:
        return "立即可用清单"
    if "叙事" in t or "制作技巧" in t or "视觉化技巧" in t or "迁移套用" in t:
        if "九步" in t or "八步" in t:
            return "叙事与制作拆解"
        return t_no_paren or t
    return t_no_paren or t


def normalize_h3_title(raw_h3: str) -> str:
    t = strip_emoji(raw_h3)
    m = re.match(r"^Q(\d+)[：:.．\s]+(.*)$", t)
    if m:
        return f"Q{m.group(1)}. {m.group(2).strip()}"
    return t


def render_blocks(
    lines: list[str],
    *,
    force_ul_top: bool = False,
    toc_accumulator: list[dict[str, str]] | None = None,
    h3_prefix: str = "sub",
) -> str:
    out: list[str] = []
    i = 0
    n = len(lines)
    h3_counter = 0

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        # Code block -> prototype Rouge structure (or native SVG diagram when lang is svg[:caption])
        if stripped.startswith("```"):
            lang = stripped[3:].strip()
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            raw_code = "\n".join(code_lines)
            lang_head, _, caption_raw = lang.partition(":")
            lang_norm = (lang_head or "text").strip().lower()
            if lang_norm in {"svg", "diagram"} and "<svg" in raw_code:
                cap_html = (
                    f'<figcaption style="margin-top:10px;font-size:0.875rem;color:var(--strata-text-secondary);text-align:center">{format_inline(caption_raw.strip())}</figcaption>'
                    if caption_raw.strip()
                    else ""
                )
                out.append(
                    f'<figure class="prose-diagram" style="margin:24px 0;padding:20px;background:var(--strata-surface-card);border:1px solid var(--strata-border);border-radius:14px;overflow-x:auto">'
                    f"{raw_code.strip()}{cap_html}</figure>"
                )
                continue
            lang_badge = html.escape(lang_norm.upper() if lang else "CODE")
            code_highlighted = highlight_code(raw_code)
            out.append(
                f'<div class="language-{html.escape(lang_norm)} highlighter-rouge">'
                f'<span class="code-label" aria-hidden="true">{lang_badge}</span>'
                f'<div class="highlight"><pre class="highlight"><code>{code_highlighted}</code></pre></div>'
                f"</div>"
            )
            continue

        # Standalone Markdown image -> <figure class="prose-diagram"><img ...><figcaption>...</figcaption></figure>
        img_match = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if img_match:
            alt_text = img_match.group(1).strip()
            src_url = img_match.group(2).strip()
            cap_html = (
                f'<figcaption style="margin-top:10px;font-size:0.875rem;color:var(--strata-text-secondary);text-align:center">{format_inline(alt_text)}</figcaption>'
                if alt_text
                else ""
            )
            out.append(
                f'<figure class="prose-diagram" style="margin:24px 0;padding:16px;background:var(--strata-surface-card);border:1px solid var(--strata-border);border-radius:14px">'
                f'<img src="{html.escape(src_url, quote=True)}" alt="{html.escape(strip_emoji(alt_text), quote=True)}" loading="lazy" style="display:block;width:100%;height:auto;border-radius:10px">'
                f"{cap_html}</figure>"
            )
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            bq_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                bq_lines.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            out.append(f"<blockquote><p>{format_inline(' '.join(bq_lines))}</p></blockquote>")
            continue

        # Table -> direct <table> inside .prose (matching prototype post.html)
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|\s*[-:]+", lines[i + 1].strip()):
            header_cells = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < n and lines[i].strip().startswith("|"):
                row_cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row_cells)
                i += 1
            th_html = "".join(f"<th>{format_inline(c)}</th>" for c in header_cells)
            trs_html = [
                f'<tr>{"".join(f"<td>{format_inline(c)}</td>" for c in row)}</tr>'
                for row in rows
            ]
            out.append(
                f'<table><thead><tr>{th_html}</tr></thead>'
                f'<tbody>{"".join(trs_html)}</tbody></table>'
            )
            continue

        # Heading h3
        if stripped.startswith("### "):
            h3_counter += 1
            raw_h3 = stripped[4:].strip()
            clean_h3 = normalize_h3_title(raw_h3)
            h3_id = f"{h3_prefix}-{h3_counter}"
            h3_inline = format_inline(clean_h3)
            out.append(
                f'<h3 id="{h3_id}">{h3_inline}'
                f'<a class="anchor" href="#{h3_id}" aria-label="本节链接">#</a></h3>'
            )
            if toc_accumulator is not None:
                short_toc = strip_html_tags(h3_inline)
                if len(short_toc) > 26:
                    short_toc = short_toc[:25] + "…"
                toc_accumulator.append({"id": h3_id, "level": "l3", "title": short_toc})
            i += 1
            continue

        # Unordered or Ordered List
        ul_match = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        ol_match = re.match(r"^(\s*)(\d+)\.\s+(.*)$", line)
        if ul_match or ol_match:
            is_ol = bool(ol_match)
            tag = "ul" if force_ul_top else ("ol" if is_ol else "ul")
            items_html: list[str] = []

            while i < n:
                cur = lines[i]
                cur_strip = cur.strip()
                if not cur_strip:
                    i += 1
                    continue
                m_ul = re.match(r"^(\s*)[-*]\s+(.*)$", cur)
                m_ol = re.match(r"^(\s*)(\d+)\.\s+(.*)$", cur)
                if is_ol and m_ol and len(m_ol.group(1)) == 0:
                    item_body = format_inline(m_ol.group(3))
                    i += 1
                    sub_lines: list[str] = []
                    while i < n and (lines[i].startswith("  ") or lines[i].startswith("\t") or not lines[i].strip()):
                        if not lines[i].strip():
                            j = i + 1
                            while j < n and not lines[j].strip():
                                j += 1
                            if j < n and (lines[j].startswith("  ") or lines[j].startswith("\t")):
                                sub_lines.append("")
                                i += 1
                                continue
                            break
                        sub_lines.append(re.sub(r"^(?: {1,4}|\t)", "", lines[i]))
                        i += 1
                    sub_html = render_blocks(sub_lines) if sub_lines else ""
                    items_html.append(f"<li>{item_body}{sub_html}</li>")
                elif (not is_ol) and m_ul and len(m_ul.group(1)) == 0:
                    raw_text = m_ul.group(2)
                    i += 1
                    sub_lines = []
                    while i < n and (lines[i].startswith("  ") or lines[i].startswith("\t") or not lines[i].strip()):
                        if not lines[i].strip():
                            j = i + 1
                            while j < n and not lines[j].strip():
                                j += 1
                            if j < n and (lines[j].startswith("  ") or lines[j].startswith("\t")):
                                sub_lines.append("")
                                i += 1
                                continue
                            break
                        sub_lines.append(re.sub(r"^(?: {1,2}|\t)", "", lines[i]))
                        i += 1
                    sub_html = render_blocks(sub_lines) if sub_lines else ""
                    items_html.append(f"<li>{format_inline(raw_text)}{sub_html}</li>")
                else:
                    break

            if items_html:
                out.append(f"<{tag}>{''.join(items_html)}</{tag}>")
            continue

        # Regular paragraph
        para_lines: list[str] = [stripped]
        i += 1
        while i < n:
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt == "---"
                or nxt.startswith("#")
                or nxt.startswith("```")
                or nxt.startswith(">")
                or nxt.startswith("|")
                or re.match(r"^[-*]\s+", nxt)
                or re.match(r"^\d+\.\s+", nxt)
            ):
                break
            para_lines.append(nxt)
            i += 1
        out.append(f"<p>{format_inline(' '.join(para_lines))}</p>")

    return "\n".join(out)


def parse_learn_article(art: dict[str, Any]) -> tuple[list[dict[str, str]], str, int]:
    """Parse a /learn/ article into quiet editorial prose (blockquote TL;DR + h2/h3 Q&A + ul checklist + h2/table)."""
    toc_items: list[dict[str, str]] = []
    prose_parts: list[str] = []
    sec_counter = 0
    total_chars = 0

    for src_idx, rel_path in enumerate(art["sources"]):
        full_path = VAULT_DIR / rel_path
        raw_md = full_path.read_text(encoding="utf-8")
        body_md = strip_frontmatter_and_h1(raw_md)
        total_chars += len(re.sub(r"\s+", "", body_md))

        lines = body_md.splitlines()
        cur_h2: str | None = None
        cur_lines: list[str] = []

        def flush_sec() -> None:
            nonlocal sec_counter
            if cur_h2 is None:
                return
            clean_h2 = normalize_h2_title(cur_h2, is_companion=(src_idx > 0))

            # 1. TL;DR -> quiet blockquote at the top of the article (or companion section)
            if clean_h2 == "一句话结论":
                bq_text_lines: list[str] = []
                for ln in cur_lines:
                    s = ln.strip()
                    if s and s != "---":
                        bq_text_lines.append(re.sub(r"^>\s?", "", s))
                joined = format_inline(" ".join(bq_text_lines))
                prose_parts.append(
                    f"<blockquote><p><strong>一句话结论</strong>：{joined}</p></blockquote>"
                )
                return

            if clean_h2 == "附篇一句话结论":
                sec_counter += 1
                sec_id = f"sec-{sec_counter}"
                toc_items.append({"id": sec_id, "level": "l2", "title": "叙事与制作拆解"})
                bq_text_lines = []
                for ln in cur_lines:
                    s = ln.strip()
                    if s and s != "---":
                        bq_text_lines.append(re.sub(r"^>\s?", "", s))
                joined = format_inline(" ".join(bq_text_lines))
                prose_parts.append(
                    f'<h2 id="{sec_id}">叙事与制作拆解<a class="anchor" href="#{sec_id}" aria-label="本节链接">#</a></h2>\n'
                    f"<blockquote><p><strong>一句话结论</strong>：{joined}</p></blockquote>"
                )
                return

            sec_counter += 1
            sec_id = f"sec-{sec_counter}"
            toc_items.append({"id": sec_id, "level": "l2", "title": strip_html_tags(format_inline(clean_h2))})
            heading_html = (
                f'<h2 id="{sec_id}">{format_inline(clean_h2)}'
                f'<a class="anchor" href="#{sec_id}" aria-label="本节链接">#</a></h2>'
            )
            is_checklist = clean_h2 == "立即可用清单"
            body_html = render_blocks(
                cur_lines,
                force_ul_top=is_checklist,
                toc_accumulator=toc_items,
                h3_prefix=sec_id,
            )
            prose_parts.append(f"{heading_html}\n{body_html}")

        for line in lines:
            if line.startswith("## "):
                flush_sec()
                cur_h2 = line[3:].strip()
                cur_lines = []
            else:
                cur_lines.append(line)
        flush_sec()

    approx_words = max(800, round(total_chars / 100) * 100)
    return toc_items, "\n".join(prose_parts), approx_words


def unquote_yaml(val: str) -> str:
    v = val.strip()
    if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
        return v[1:-1]
    return v


def parse_thought_markdown(path: Path) -> dict[str, Any]:
    raw_text = path.read_text(encoding="utf-8").strip()
    meta: dict[str, Any] = {
        "title": path.stem,
        "subtitle": "",
        "slug": path.stem,
        "date": "2026-11-09",
        "category": "思考与感悟",
        "reading_time": "阅读约 3 分钟",
        "tags": [],
        "insight": "",
    }
    body = raw_text
    if raw_text.startswith("---"):
        parts = raw_text.split("---", 2)
        if len(parts) == 3:
            fm_lines = parts[1].splitlines()
            body = parts[2].strip()
            current_list_key: str | None = None
            for raw_line in fm_lines:
                line = raw_line.rstrip()
                if not line.strip() or line.strip().startswith("#"):
                    continue
                m_item = re.match(r"^\s*-\s+(.*)$", line)
                if m_item and current_list_key:
                    meta.setdefault(current_list_key, []).append(unquote_yaml(m_item.group(1)))
                    continue
                m_kv = re.match(r"^([A-Za-z0-9_]+)\s*:\s*(.*)$", line)
                if m_kv:
                    key = m_kv.group(1).strip()
                    val = m_kv.group(2).strip()
                    if not val:
                        current_list_key = key
                        meta[key] = []
                    elif val.startswith("[") and val.endswith("]"):
                        current_list_key = None
                        inner = val[1:-1].strip()
                        meta[key] = [unquote_yaml(x) for x in inner.split(",") if x.strip()] if inner else []
                    else:
                        current_list_key = None
                        meta[key] = unquote_yaml(val)

    out_lines: list[str] = []
    skipped_h1 = False
    for line in body.splitlines():
        if not skipped_h1 and line.startswith("# "):
            if meta["title"] == path.stem:
                meta["title"] = line[2:].strip()
            skipped_h1 = True
            continue
        out_lines.append(line)

    clean_body = "\n".join(out_lines).strip()
    total_chars = len(re.sub(r"\s+", "", clean_body))
    approx_words = max(500, round(total_chars / 100) * 100)

    toc_items: list[dict[str, str]] = []
    prose_parts: list[str] = []

    if meta.get("insight"):
        prose_parts.append(
            f"<blockquote><p><strong>一句话结论</strong>：{format_inline(str(meta['insight']))}</p></blockquote>"
        )

    intro_lines: list[str] = []
    cur_h2: str | None = None
    cur_lines: list[str] = []
    sec_idx = 0

    def flush_sec() -> None:
        nonlocal sec_idx
        if cur_h2 is None:
            return
        sec_idx += 1
        sec_id = f"sec-{sec_idx}"
        clean_title = strip_emoji(cur_h2)
        toc_items.append({"id": sec_id, "level": "l2", "title": strip_html_tags(format_inline(clean_title))})
        heading_html = (
            f'<h2 id="{sec_id}">{format_inline(clean_title)}'
            f'<a class="anchor" href="#{sec_id}" aria-label="本节链接">#</a></h2>'
        )
        body_html = render_blocks(cur_lines, toc_accumulator=toc_items, h3_prefix=sec_id)
        prose_parts.append(f"{heading_html}\n{body_html}")

    for line in clean_body.splitlines():
        if line.startswith("## "):
            if cur_h2 is None and intro_lines:
                prose_parts.append(render_blocks(intro_lines))
                intro_lines = []
            else:
                flush_sec()
            cur_h2 = line[3:].strip()
            cur_lines = []
        else:
            if cur_h2 is None:
                intro_lines.append(line)
            else:
                cur_lines.append(line)

    if cur_h2 is None and intro_lines:
        prose_parts.append(render_blocks(intro_lines))
    else:
        flush_sec()

    rt = str(meta.get("reading_time") or "约 3 分钟")
    if not rt.startswith("阅读"):
        rt = f"阅读{rt}"

    return {
        "series": "thoughts",
        "series_label": "思考",
        "slug": str(meta["slug"]),
        "aliases": [],
        "url": f"/thoughts/{meta['slug']}/",
        "title": strip_emoji(str(meta["title"])),
        "short_title": strip_emoji(str(meta["title"])),
        "lede": strip_emoji(str(meta.get("subtitle") or meta.get("insight") or "")),
        "teaser": strip_emoji(str(meta.get("insight") or meta.get("subtitle") or "")),
        "date": str(meta.get("date") or "2026-11-09"),
        "reading_time": rt,
        "category": strip_emoji(str(meta.get("category") or "思考与感悟")),
        "tags": [strip_emoji(t) for t in (meta.get("tags") or [])],
        "toc": toc_items,
        "prose_html": "\n".join(prose_parts),
        "words": approx_words,
    }


def render_shell_page(*, title: str, description: str, active_nav: str, main_html: str) -> str:
    """Render LeePepe Engineering Notebook HTML shell (strictly starting with <!doctype html>, zero YAML frontmatter)."""
    nav_links: list[str] = []
    for key, label, href in NAV_ITEMS:
        curr = ' aria-current="page"' if key == active_nav else ""
        if label.endswith(" ↗"):
            base_label = html.escape(label[:-2])
            nav_links.append(
                f'<a href="{href}"{curr}>{base_label} <span aria-hidden="true">↗</span></a>'
            )
        else:
            nav_links.append(f'<a href="{href}"{curr}>{html.escape(label)}</a>')

    full_title = title if "LeePepe" in title or "Lee Pepe" in title else f"{title} — LeePepe"

    return f"""<!doctype html>
<html lang="zh-CN" data-lp-theme="light" data-strata-brand="green" data-strata-material="solid">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<link rel="icon" href="data:,">
<title>{html.escape(full_title)}</title>
<meta name="description" content="{html.escape(description, quote=True)}">
<link rel="alternate" type="application/atom+xml" title="LeePepe · RSS 订阅" href="/feed.xml">
<script src="/assets/theme.js"></script>
<link rel="stylesheet" href="/assets/colors.css">
<link rel="stylesheet" href="/assets/strata-theme.css">
<link rel="stylesheet" href="/assets/blog.css">
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>
<div class="shell">
  <header class="site-header">
    <a class="wordmark" href="/" aria-label="LeePepe home">lp<span>.</span></a>
    <span class="header-note">An engineering notebook</span>
    <nav aria-label="Main navigation">{"".join(nav_links)}</nav>
    <label class="theme-label"><span class="sr-only">Color theme</span><select id="theme"><option value="system">◐ System</option><option value="light">☀ Light</option><option value="dark">☾ Dark</option></select></label>
  </header>
  <main id="main">
{main_html}
  </main>
  <footer class="site-footer">
    <a class="wordmark" href="#main" aria-label="Back to top">lp<span>.</span></a>
    <p>Built with care. Shared in public.</p>
    <div>
      <a href="/about/">About</a>
      <a href="/tags/">Tags</a>
      <a href="/feed.xml">RSS</a>
      <a href="https://leepepe.github.io/LeePepe/">Activity ↗</a>
      <a href="https://github.com/LeePepe">GitHub ↗</a>
    </div>
  </footer>
</div>
</body>
</html>
"""


def render_post_list_items(items: list[dict[str, Any]], tag_id_map: dict[str, str]) -> str:
    lis: list[str] = []
    for item in items:
        cn_date = format_cn_date(item["date"])
        tags_li = "".join(
            f'<li><a class="tag" href="/tags/#{tag_id_map[t]}">{html.escape(t)}</a></li>'
            for t in item["tags"][:3]
            if t in tag_id_map
        )
        lis.append(
            f'<li class="post-item">\n'
            f'  <div class="post-meta"><time datetime="{html.escape(item["date"])}">{html.escape(cn_date)}</time>'
            f'<span class="dot" aria-hidden="true">·</span><span>{html.escape(item["series_label"])}</span>'
            f'<span class="dot" aria-hidden="true">·</span><span>{html.escape(item["reading_time"])}</span></div>\n'
            f'  <h2><a href="{html.escape(item["url"])}">{html.escape(item["title"])}</a></h2>\n'
            f'  <p>{html.escape(item["teaser"])}</p>\n'
            f'  <ul class="tags" aria-label="标签">{tags_li}</ul>\n'
            f"</li>"
        )
    return "\n".join(lis)


def render_top_tags_ul(
    sorted_tags: list[tuple[str, list[dict[str, Any]]]],
    tag_id_map: dict[str, str],
    limit: int | None = 8,
) -> str:
    slice_tags = sorted_tags[:limit] if limit is not None else sorted_tags
    lis = [
        f'<li><a class="tag" href="/tags/#{tag_id_map[t]}">{html.escape(t)} <span class="count">{len(arts)}</span></a></li>'
        for t, arts in slice_tags
    ]
    return f'<ul class="tags">{"".join(lis)}</ul>'


SERIES_CSS = """<style>
.series-stack { display: grid; gap: 24px; }
.series-card { padding: 28px 32px; }
.series-card__top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.series-badge { display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 6px; background: var(--accent-soft); color: var(--accent); border: 1px solid var(--line); font: 600 11px/1.4 var(--strata-font-mono); letter-spacing: 0.4px; }
.series-gate { font: 11px/1.4 var(--strata-font-mono); color: var(--secondary); padding: 4px 10px; border-radius: 6px; background: var(--inset); border: 1px solid var(--line); }
.series-card h2 { font-family: Georgia, "Times New Roman", serif; font-weight: 400; font-size: clamp(24px, 3vw, 30px); line-height: 1.28; letter-spacing: -0.4px; margin: 4px 0 10px; }
.series-card h2 a { color: var(--text); text-decoration: none; }
.series-card h2 a:hover { color: var(--accent); }
.series-card__desc { margin: 0 0 18px; color: var(--secondary); font-size: 14.5px; line-height: 1.7; }
.series-progress { margin: 0 0 22px; padding: 14px 16px; border-radius: 8px; background: var(--inset); border: 1px solid var(--line); }
.series-progress__head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; font: 12px/1.4 var(--strata-font-mono); color: var(--text); margin-bottom: 8px; font-variant-numeric: tabular-nums; }
.series-progress__bar { height: 7px; border-radius: 999px; background: var(--line); overflow: hidden; }
.series-progress__fill { height: 100%; border-radius: 999px; background: var(--accent); }
.series-modules-preview { display: grid; gap: 14px; margin: 0 0 22px; }
.series-mod-preview { padding: 14px 16px; border-radius: 8px; border: 1px solid var(--line); background: var(--paper); }
.series-mod-preview h3 { font-size: 14px; font-weight: 600; margin: 0 0 10px; color: var(--text); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
.series-mod-preview h3 span { font: 11px/1.4 var(--strata-font-mono); color: var(--secondary); font-weight: 400; }
.series-ep-mini { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.series-ep-mini li { display: grid; grid-template-columns: 54px minmax(0, 1fr) auto; gap: 10px; align-items: baseline; font-size: 13.5px; line-height: 1.5; padding-top: 8px; border-top: 1px dashed var(--line); }
.series-ep-mini li:first-child { padding-top: 0; border-top: 0; }
.ep-code { font: 600 11.5px/1.4 var(--strata-font-mono); color: var(--accent); font-variant-numeric: tabular-nums; }
.ep-locked .ep-code { color: var(--secondary); }
.ep-locked .ep-title { color: var(--secondary); }
.ep-title a { color: var(--text); font-weight: 600; text-decoration: underline; text-underline-offset: 3px; }
.ep-title a:hover { color: var(--accent); }
.ep-status { font: 11px/1.3 var(--strata-font-mono); padding: 2px 8px; border-radius: 4px; white-space: nowrap; }
.ep-status--pub { background: var(--accent-soft); color: var(--accent); border: 1px solid var(--accent); font-weight: 600; }
.ep-status--lock { background: var(--inset); color: var(--secondary); border: 1px solid var(--line); }
.syllabus-module { padding: 24px 28px; }
.syllabus-module__head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 12px; padding-bottom: 14px; margin-bottom: 16px; border-bottom: 1px solid var(--line); }
.syllabus-module__head h2 { font-family: Georgia, "Times New Roman", serif; font-weight: 400; font-size: 22px; margin: 0; color: var(--text); }
.syllabus-module__count { font: 11.5px/1.4 var(--strata-font-mono); color: var(--secondary); }
.syllabus-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 14px; }
.syllabus-item { padding: 16px 18px; border-radius: 8px; border: 1px solid var(--line); background: var(--paper); }
.syllabus-item--pub { border-color: var(--accent); background: var(--surface); }
.syllabus-item__top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 6px; }
.syllabus-item h3 { font-size: 16px; line-height: 1.45; margin: 0 0 8px; font-weight: 600; }
.syllabus-item h3 a { color: var(--text); text-decoration: underline; text-underline-offset: 3px; }
.syllabus-item h3 a:hover { color: var(--accent); }
.syllabus-item--lock h3 { color: var(--secondary); font-weight: 500; }
.syllabus-item p { margin: 0; font-size: 13.5px; line-height: 1.65; color: var(--secondary); }
.series-callout { margin: 0 0 24px; padding: 14px 18px; border-radius: 8px; background: var(--inset); border: 1px solid var(--line); border-left: 3px solid var(--accent); font-size: 13.5px; line-height: 1.6; color: var(--secondary); }
.series-callout strong { color: var(--text); }
.series-callout a { color: var(--accent); font-weight: 600; text-decoration: underline; text-underline-offset: 3px; }
.post-nav__locked { display: block; padding: 16px; border-radius: 8px; background: var(--inset); border: 1px dashed var(--line); color: var(--secondary); text-align: right; }
.post-nav__locked .dir { display: block; font: 11px/1.5 var(--strata-font-mono); color: var(--secondary); margin-bottom: 4px; }
.post-nav__locked .t { display: block; font-weight: 600; line-height: 1.45; font-size: 14px; color: var(--text); margin-bottom: 4px; }
.post-nav__locked .sub { display: block; font-size: 12px; line-height: 1.5; color: var(--secondary); }
.toc-series { margin-top: 28px; padding-top: 20px; border-top: 1px solid var(--line); }
.toc-series .section-label a { color: var(--text); text-decoration: none; }
.toc-series .section-label a:hover { color: var(--accent); }
.toc-series__locked { display: block; padding: 5px 12px; color: var(--secondary); font-size: 12px; line-height: 1.45; opacity: 0.78; }
</style>"""


def build_home_page(
    all_items: list[dict[str, Any]],
    learn_items: list[dict[str, Any]],
    thought_items: list[dict[str, Any]],
    sorted_tags: list[tuple[str, list[dict[str, Any]]]],
    tag_id_map: dict[str, str],
    series_catalog: list[dict[str, Any]] | None = None,
) -> None:
    series_list = series_catalog if series_catalog is not None else STRUCTURED_SERIES
    list_html = render_post_list_items(all_items, tag_id_map)
    top_tags_html = render_top_tags_ul(sorted_tags, tag_id_map, limit=8)

    main_html = f"""  <section class="page-intro page-intro--hero">
    <div>
      <p class="eyebrow"><span class="status-dot" aria-hidden="true"></span> LEEPEPE · ENGINEERING NOTEBOOK</p>
      <h1>写代码，<br><em>也写生活.</em></h1>
    </div>
    <div class="page-intro__aside">
      <p>记录苹果生态开发、AI 多智能体工程、体系化长连载与日常思考。</p>
      <p class="secondary">First principles, useful tools, and the quiet notes behind them.</p>
    </div>
    <div class="notebook-stack">
      <span class="mono">NOTEBOOK SECTIONS</span>
      <p><a href="/series/">Series · 体系专栏 ({len(series_list)})</a> <span>·</span> <a href="/learn/">Learn · 求知单篇 ({len(learn_items)})</a> <span>·</span> <a href="/thoughts/">Thoughts ({len(thought_items)})</a> <span>·</span> <a href="/vault/">Vault (40+ cards)</a> <span>·</span> <a href="/demos/">Demos</a> <span>·</span> <a href="/archive/">Archive</a></p>
    </div>
  </section>
  <div class="layout">
    <section class="card card--flush" aria-labelledby="latest">
      <h2 id="latest" class="visually-hidden">最新文章</h2>
      <ol class="post-list">
{list_html}
      </ol>
    </section>
    <aside class="aside" aria-label="侧栏">
      <section class="card">
        <div class="profile"><span class="avatar" aria-hidden="true">lp.</span><div><h2>LeePepe</h2><div class="post-meta">iOS · AI Tools · Running</div></div></div>
        <p>做过 iOS、自然语言和前端。从 210 斤减到 150 斤，喜欢健身、跑步和篮球。</p>
        <div class="links">
          <a class="btn btn--secondary" href="/about/">关于我</a>
          <a class="btn btn--secondary" href="https://leepepe.github.io/LeePepe/">Activity ↗</a>
        </div>
      </section>
      <section class="card">
        <h2>专栏</h2>
        <p>「体系专栏」按学科模块递进连载长课（{len(series_list)} 个体系）；「求知单篇」用生活教具拆穿独立技术与科学原理（{len(learn_items)} 篇）；「思考」记录日常工具与生活随笔（{len(thought_items)} 篇）；「素材库」汇总 40 张设计卡、8 组色彩样板与 17 个交互舞台。</p>
        <div class="links">
          <a class="btn btn--secondary" href="/series/">体系专栏 ({len(series_list)})</a>
          <a class="btn btn--secondary" href="/learn/">求知单篇 ({len(learn_items)})</a>
          <a class="btn btn--secondary" href="/thoughts/">思考与感悟 ({len(thought_items)})</a>
          <a class="btn btn--secondary" href="/vault/">素材库 (40+)</a>
          <a class="btn btn--secondary" href="/demos/">Demos</a>
        </div>
      </section>
      <section class="card">
        <h2>热门标签</h2>
        {top_tags_html}
        <p style="margin-top:16px;margin-bottom:0"><a href="/tags/">查看全部标签 →</a></p>
      </section>
    </aside>
  </div>"""

    html_out = render_shell_page(
        title="首页 · Lee Pepe",
        description="Lee Pepe 的个人博客：记录苹果生态开发、AI 多智能体工程、体系专栏、求知单篇与日常思考。",
        active_nav="home",
        main_html=main_html,
    )
    (REPO_ROOT / "index.html").write_text(html_out, encoding="utf-8")


def build_series_index_page(
    series_catalog: list[dict[str, Any]],
    standalone_learn_count: int,
    tag_id_map: dict[str, str],
) -> None:
    cards_html: list[str] = []
    for s in series_catalog:
        pct = max(4, round((s["published_count"] / max(1, s["total_count"])) * 100))
        mod_blocks: list[str] = []
        for mod in s["modules"]:
            ep_lis: list[str] = []
            for ep in mod["episodes"]:
                if ep["published"] and ep["url"]:
                    ep_lis.append(
                        f'<li><span class="ep-code">{html.escape(ep["ep_code"])}</span>'
                        f'<span class="ep-title"><a href="{html.escape(ep["url"])}">{html.escape(ep["title"])}</a></span>'
                        f'<span class="ep-status ep-status--pub">已发布 · 可阅读</span></li>'
                    )
                else:
                    ep_lis.append(
                        f'<li class="ep-locked"><span class="ep-code">{html.escape(ep["ep_code"])}</span>'
                        f'<span class="ep-title">{html.escape(ep["title"])}</span>'
                        f'<span class="ep-status ep-status--lock">待解锁</span></li>'
                    )
            mod_blocks.append(
                f'<section class="series-mod-preview">'
                f'<h3>{html.escape(mod["module_title"])}<span>已更新 {mod["published_count"]} / {len(mod["episodes"])} 讲</span></h3>'
                f'<ol class="series-ep-mini">{"".join(ep_lis)}</ol>'
                f"</section>"
            )

        tags_li = "".join(
            f'<li><a class="tag" href="/tags/#{tag_id_map[t]}">{html.escape(t)}</a></li>'
            for t in s.get("tags", [])
            if t in tag_id_map
        )
        first_pub = next((ep for ep in s["episodes"] if ep["published"] and ep["url"]), None)
        start_btn = (
            f'<a class="btn btn--secondary" href="{html.escape(first_pub["url"])}">从 {html.escape(first_pub["ep_code"])} 开始阅读</a>'
            if first_pub
            else ""
        )

        cards_html.append(
            f'<article class="card series-card" id="{html.escape(s["series_id"])}">\n'
            f'  <div class="series-card__top">'
            f'<span class="series-badge">{html.escape(s["badge"])}</span>'
            f'<span class="series-gate">{html.escape(s["reading_gate"])}</span></div>\n'
            f'  <h2><a href="{html.escape(s["url"])}">{html.escape(s["title"])}</a></h2>\n'
            f'  <p class="series-card__desc">{html.escape(s["subtitle"])}</p>\n'
            f'  <div class="series-progress" aria-label="连载进度">'
            f'<div class="series-progress__head"><span>连载进度：已更新 {s["published_count"]} / {s["total_count"]} 讲</span><span>{s["module_count"]} 大模块 · {pct}%</span></div>'
            f'<div class="series-progress__bar"><div class="series-progress__fill" style="width:{pct}%"></div></div></div>\n'
            f'  <div class="series-modules-preview">{"".join(mod_blocks)}</div>\n'
            f'  <div class="links" style="margin-bottom:14px">'
            f'<a class="btn btn--primary" href="{html.escape(s["url"])}">查看完整课程大纲与各讲机制 →</a>'
            f'{start_btn}</div>\n'
            f'  <ul class="tags" aria-label="标签">{tags_li}</ul>\n'
            f"</article>"
        )

    series_nav_lis = "".join(
        f'<li><a href="{html.escape(s["url"])}"><strong>{html.escape(s["short_title"])}</strong></a>'
        f' <span class="mono">({s["published_count"]}/{s["total_count"]})</span></li>'
        for s in series_catalog
    )

    main_html = f"""{SERIES_CSS}
  <section class="page-intro">
    <h1>体系专栏</h1>
    <p>按完整学科骨架与模块递进的长连载课程——每读完一讲解锁下一讲，把零散知识串成体系。</p>
  </section>
  <div class="layout">
    <div class="series-stack" aria-label="体系专栏列表">
{chr(10).join(cards_html)}
    </div>
    <aside class="aside" aria-label="侧栏">
      <section class="card">
        <h2>关于体系专栏</h2>
        <p>「体系专栏（/series/）」专门承载多模块、强先后依赖的系统长课；读完当前讲并在看板标 Done 后，下一讲才会生成解锁。</p>
        <p>独立成篇的日常硬核科普与技术拆解已归入「求知单篇（/learn/，共 {standalone_learn_count} 篇）」，互不混排。</p>
        <div class="links">
          <a class="btn btn--secondary" href="/learn/">去求知单篇 ({standalone_learn_count})</a>
          <a class="btn btn--ghost" href="/">回首页</a>
        </div>
      </section>
      <section class="card">
        <h2>专栏目录</h2>
        <ul style="padding-left:18px;margin:0;display:grid;gap:8px;font-size:13.5px">{series_nav_lis}</ul>
      </section>
      <section class="card">
        <h2>订阅</h2>
        <p>新解锁的连载章节通过 RSS 同步推送。</p>
        <a class="btn btn--primary" href="/feed.xml">订阅 RSS</a>
      </section>
    </aside>
  </div>"""

    html_out = render_shell_page(
        title="体系专栏 · Lee Pepe",
        description="按完整学科骨架与模块递进的长连载课程——每读完一讲解锁下一讲，把零散知识串成体系。",
        active_nav="series",
        main_html=main_html,
    )
    SERIES_DIR.mkdir(parents=True, exist_ok=True)
    (SERIES_DIR / "index.html").write_text(html_out, encoding="utf-8")


def build_series_detail_pages(series_catalog: list[dict[str, Any]]) -> None:
    for s in series_catalog:
        pct = max(4, round((s["published_count"] / max(1, s["total_count"])) * 100))
        module_cards: list[str] = []
        module_toc_lis: list[str] = []

        for mod in s["modules"]:
            mod_id = f"module-{mod['module_num']}"
            module_toc_lis.append(
                f'<li><a href="#{mod_id}">{html.escape(mod["module_title"])} '
                f'<span class="mono">({mod["published_count"]}/{len(mod["episodes"])})</span></a></li>'
            )
            ep_items: list[str] = []
            for ep in mod["episodes"]:
                ep_anchor = f"ep-{ep['ep']:02d}"
                if ep["published"] and ep["url"]:
                    title_html = f'<a href="{html.escape(ep["url"])}">{html.escape(ep["title"])}</a>'
                    item_cls = "syllabus-item syllabus-item--pub"
                    badge_cls = "ep-status ep-status--pub"
                else:
                    title_html = html.escape(ep["title"])
                    item_cls = "syllabus-item syllabus-item--lock"
                    badge_cls = "ep-status ep-status--lock"
                ep_items.append(
                    f'<li class="{item_cls}" id="{ep_anchor}">\n'
                    f'  <div class="syllabus-item__top">'
                    f'<span class="ep-code">{html.escape(ep["ep_code"])}</span>'
                    f'<span class="{badge_cls}">{html.escape(ep["status_label"])}</span></div>\n'
                    f'  <h3>{title_html}</h3>\n'
                    f'  <p>{html.escape(ep["core_mechanisms"])}</p>\n'
                    f"</li>"
                )
            module_cards.append(
                f'<section class="card syllabus-module" id="{mod_id}" aria-labelledby="h-{mod_id}">\n'
                f'  <div class="syllabus-module__head">'
                f'<h2 id="h-{mod_id}">{html.escape(mod["module_title"])}</h2>'
                f'<span class="syllabus-module__count">已更新 {mod["published_count"]} / {len(mod["episodes"])} 讲</span></div>\n'
                f'  <ol class="syllabus-list">\n{chr(10).join(ep_items)}\n  </ol>\n'
                f"</section>"
            )

        main_html = f"""{SERIES_CSS}
  <section class="page-intro">
    <p class="eyebrow"><a href="/series/">SERIES · 体系专栏</a> <span>/</span> {html.escape(s["badge"])}</p>
    <h1>{html.escape(s["title"])}</h1>
    <p>{html.escape(s["subtitle"])}</p>
    <div class="series-progress" style="max-width:680px;margin-top:20px;margin-bottom:0" aria-label="连载进度">
      <div class="series-progress__head"><span>已更新 {s["published_count"]} / {s["total_count"]} 讲</span><span>{html.escape(s["reading_gate"])} · {pct}%</span></div>
      <div class="series-progress__bar"><div class="series-progress__fill" style="width:{pct}%"></div></div>
    </div>
  </section>
  <div class="layout">
    <div class="series-stack" aria-label="分模块课程大纲">
{chr(10).join(module_cards)}
    </div>
    <aside class="aside" aria-label="侧栏">
      <section class="card">
        <h2>模块导航</h2>
        <ol style="padding-left:18px;margin:0;display:grid;gap:8px;font-size:13px">{"".join(module_toc_lis)}</ol>
      </section>
      <section class="card">
        <h2>连载解锁机制</h2>
        <p>{html.escape(s["reading_gate"])}。已发布章节可直接点击精读，待解锁章节提前展示核心机制大纲，方便对照全局骨架。</p>
        <div class="links">
          <a class="btn btn--secondary" href="/series/">返回体系专栏总览</a>
          <a class="btn btn--ghost" href="/learn/">求知单篇</a>
        </div>
      </section>
    </aside>
  </div>"""

        out_dir = SERIES_DIR / s["series_id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        html_out = render_shell_page(
            title=f"{s['title']} · 体系专栏 · Lee Pepe",
            description=s["subtitle"],
            active_nav="series",
            main_html=main_html,
        )
        (out_dir / "index.html").write_text(html_out, encoding="utf-8")


def build_series_list_page(
    *,
    out_path: Path,
    active_nav: str,
    title: str,
    intro: str,
    items: list[dict[str, Any]],
    aside_title: str,
    aside_desc: str,
    tag_id_map: dict[str, str],
) -> None:
    list_html = render_post_list_items(items, tag_id_map)

    series_tags: dict[str, int] = {}
    for it in items:
        for t in it["tags"]:
            series_tags[t] = series_tags.get(t, 0) + 1
    series_tag_lis = "".join(
        f'<li><a class="tag" href="/tags/#{tag_id_map[t]}">{html.escape(t)} <span class="count">{cnt}</span></a></li>'
        for t, cnt in series_tags.items()
        if t in tag_id_map
    )

    main_html = f"""  <section class="page-intro">
    <h1>{html.escape(title)}</h1>
    <p>{html.escape(intro)}</p>
  </section>
  <div class="layout">
    <section class="card card--flush" aria-labelledby="series-list-heading">
      <h2 id="series-list-heading" class="visually-hidden">{html.escape(title)}文章列表</h2>
      <ol class="post-list">
{list_html}
      </ol>
    </section>
    <aside class="aside" aria-label="侧栏">
      <section class="card">
        <h2>{html.escape(aside_title)}</h2>
        <p>{html.escape(aside_desc)}</p>
        <div class="links">
          <a class="btn btn--secondary" href="/series/">体系专栏 (长连载)</a>
          <a class="btn btn--secondary" href="/archive/">查看全站归档</a>
          <a class="btn btn--ghost" href="/">回首页</a>
        </div>
      </section>
      <section class="card">
        <h2>本栏标签</h2>
        <ul class="tags">{series_tag_lis}</ul>
        <p style="margin-top:16px;margin-bottom:0"><a href="/tags/">查看全部标签 →</a></p>
      </section>
      <section class="card">
        <h2>订阅</h2>
        <p>新文章通过 RSS 推送，没有邮件、没有追踪。</p>
        <a class="btn btn--primary" href="/feed.xml">订阅 RSS</a>
      </section>
    </aside>
  </div>"""

    html_out = render_shell_page(
        title=f"{title} · Lee Pepe",
        description=intro,
        active_nav=active_nav,
        main_html=main_html,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html_out, encoding="utf-8")


def build_post_pages(
    items: list[dict[str, Any]],
    *,
    active_nav: str,
    back_href: str,
    back_label: str,
    base_dir: Path,
    tag_id_map: dict[str, str],
    series_by_id: dict[str, dict[str, Any]] | None = None,
) -> None:
    standalone_items = sorted(
        (it for it in items if not it.get("series_id")),
        key=lambda it: (it["date"], int(it.get("num", 0))),
        reverse=True,
    )
    standalone_idx_map = {it["slug"]: i for i, it in enumerate(standalone_items)}

    for item in items:
        series_id = item.get("series_id")
        series_obj = (series_by_id or {}).get(series_id) if series_id else None

        item_active_nav = "series" if series_obj else active_nav
        item_back_href = f"/series/{series_id}/" if series_obj else back_href
        item_back_label = f"返回专栏：{series_obj['short_title']}" if series_obj else back_label

        tags_li = "".join(
            f'<li><a class="tag" href="/tags/#{tag_id_map[t]}">{html.escape(t)}</a></li>'
            for t in item["tags"]
            if t in tag_id_map
        )
        cn_date = format_cn_date(item["date"])
        words_str = f"约 {item['words']:,} 字"

        toc_lis: list[str] = []
        for t_idx, toc_entry in enumerate(item["toc"]):
            curr_attr = ' aria-current="true"' if t_idx == 0 else ""
            toc_lis.append(
                f'<li class="{toc_entry["level"]}"><a href="#{toc_entry["id"]}"{curr_attr}>{html.escape(toc_entry["title"])}</a></li>'
            )

        nav_cards: list[str] = []
        series_callout_html = ""
        toc_series_html = ""

        if series_obj:
            eps = series_obj["episodes"]
            ep_idx = next((i for i, e in enumerate(eps) if e["slug"] == item["slug"]), 0)
            cur_ep = eps[ep_idx]
            prev_ep = eps[ep_idx - 1] if ep_idx > 0 else None
            next_ep = eps[ep_idx + 1] if ep_idx + 1 < len(eps) else None

            series_callout_html = (
                f'<div class="series-callout">'
                f'<strong>所属体系专栏</strong>：<a href="{html.escape(series_obj["url"])}">{html.escape(series_obj["title"])}</a>'
                f' · {html.escape(cur_ep["module_title"])}'
                f' · 第 {cur_ep["ep"]} / {series_obj["total_count"]} 讲（已更新 {series_obj["published_count"]}/{series_obj["total_count"]}）'
                f"</div>\n"
            )

            if prev_ep and prev_ep.get("published") and prev_ep.get("url"):
                nav_cards.append(
                    f'<a class="prev" href="{html.escape(prev_ep["url"])}">'
                    f'<span class="dir">← 上一讲 · {html.escape(prev_ep["ep_code"])}</span>'
                    f'<span class="t">{html.escape(prev_ep["title"])}</span></a>'
                )
            if next_ep:
                if next_ep.get("published") and next_ep.get("url"):
                    nav_cards.append(
                        f'<a class="next" href="{html.escape(next_ep["url"])}">'
                        f'<span class="dir">下一讲 · {html.escape(next_ep["ep_code"])} →</span>'
                        f'<span class="t">{html.escape(next_ep["title"])}</span></a>'
                    )
                else:
                    nav_cards.append(
                        f'<div class="next post-nav__locked" aria-disabled="true">'
                        f'<span class="dir">下一讲预告（待读完本讲标 Done 后解锁）：{html.escape(next_ep["ep_code"])}</span>'
                        f'<span class="t">{html.escape(next_ep["ep_code"])} · {html.escape(next_ep["title"])}</span>'
                        f'<span class="sub">{html.escape(next_ep["core_mechanisms"])}</span></div>'
                    )

            nearby_eps = (
                eps
                if len(eps) <= 8
                else [
                    e
                    for e in eps
                    if e["module_num"] == cur_ep["module_num"]
                    or abs(e["ep"] - cur_ep["ep"]) <= 2
                    or e.get("published")
                ]
            )
            series_toc_lis: list[str] = []
            for e in nearby_eps:
                short_t = e["title"]
                if len(short_t) > 22:
                    short_t = short_t[:21] + "…"
                if e.get("published") and e.get("url"):
                    is_curr = ' aria-current="true"' if e["slug"] == item["slug"] else ""
                    series_toc_lis.append(
                        f'<li><a href="{html.escape(e["url"])}"{is_curr}>{html.escape(e["ep_code"])} · {html.escape(short_t)}</a></li>'
                    )
                else:
                    series_toc_lis.append(
                        f'<li><span class="toc-series__locked">{html.escape(e["ep_code"])} · {html.escape(short_t)}（待解锁）</span></li>'
                    )
            series_toc_lis.append(
                f'<li><a href="{html.escape(series_obj["url"])}">查看全部 {series_obj["total_count"]} 讲大纲 →</a></li>'
            )
            toc_series_html = (
                f'\n      <div class="toc-series">'
                f'<p class="section-label"><a href="{html.escape(series_obj["url"])}">本体系目录（{series_obj["published_count"]}/{series_obj["total_count"]}）</a></p>'
                f'<ol>{"".join(series_toc_lis)}</ol></div>'
            )
        else:
            s_idx = standalone_idx_map.get(item["slug"], 0)
            prev_item = standalone_items[s_idx - 1] if s_idx > 0 else None
            next_item = standalone_items[s_idx + 1] if s_idx + 1 < len(standalone_items) else None
            if prev_item:
                nav_cards.append(
                    f'<a class="prev" href="{html.escape(prev_item["url"])}">'
                    f'<span class="dir">← 上一篇 · 更新</span><span class="t">{html.escape(prev_item["title"])}</span></a>'
                )
            if next_item:
                nav_cards.append(
                    f'<a class="next" href="{html.escape(next_item["url"])}">'
                    f'<span class="dir">下一篇 · 更早 →</span><span class="t">{html.escape(next_item["title"])}</span></a>'
                )

        post_nav_html = (
            f'<nav class="post-nav" aria-label="上一篇和下一篇">{"".join(nav_cards)}</nav>'
            if nav_cards
            else ""
        )

        extra_css = f"{SERIES_CSS}\n" if series_obj else ""
        main_html = f"""{extra_css}  <div class="post-layout">
    <div>
      <a class="btn btn--ghost back-link" href="{html.escape(item_back_href)}"><svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3.5 5.5 8l4.5 4.5"/></svg>{html.escape(item_back_label)}</a>
      <article class="card article">
        <header class="article-header">
          <ul class="tags" aria-label="标签">{tags_li}</ul>
          <h1>{html.escape(item["title"])}</h1>
          <p class="lede">{html.escape(item["lede"])}</p>
          <div class="post-meta"><time datetime="{html.escape(item["date"])}">{html.escape(cn_date)}</time><span class="dot" aria-hidden="true">·</span><span>{html.escape(words_str)}</span><span class="dot" aria-hidden="true">·</span><span>{html.escape(item["reading_time"])}</span></div>
        </header>
        {series_callout_html}<div class="prose">
{item["prose_html"]}
        </div>
        {post_nav_html}
        <div class="post-end"><a class="btn btn--secondary" href="{html.escape(item_back_href)}"><svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3.5 5.5 8l4.5 4.5"/></svg>{html.escape(item_back_label)}</a></div>
      </article>
    </div>
    <aside class="toc" aria-label="本文目录">
      <p class="section-label">目录</p>
      <ol>{"".join(toc_lis)}</ol>{toc_series_html}
    </aside>
  </div>"""

        html_out = render_shell_page(
            title=f"{item['title']} · Lee Pepe",
            description=item["teaser"],
            active_nav=item_active_nav,
            main_html=main_html,
        )
        slug_dir = base_dir / item["slug"]
        slug_dir.mkdir(parents=True, exist_ok=True)
        (slug_dir / "index.html").write_text(html_out, encoding="utf-8")

        for alias in item.get("aliases", []):
            alias_dir = base_dir / alias
            alias_dir.mkdir(parents=True, exist_ok=True)
            (alias_dir / "index.html").write_text(html_out, encoding="utf-8")


def build_archive_page(
    all_items: list[dict[str, Any]],
    sorted_tags: list[tuple[str, list[dict[str, Any]]]],
    tag_id_map: dict[str, str],
) -> None:
    by_year: dict[str, list[dict[str, Any]]] = {}
    for item in all_items:
        by_year.setdefault(item["date"][:4], []).append(item)

    year_sections: list[str] = []
    for yr in sorted(by_year.keys(), reverse=True):
        yr_items = by_year[yr]
        lis: list[str] = []
        for it in yr_items:
            mm_dd = it["date"][5:]
            tags_li = "".join(
                f'<li><a class="tag" href="/tags/#{tag_id_map[t]}">{html.escape(t)}</a></li>'
                for t in it["tags"][:2]
                if t in tag_id_map
            )
            lis.append(
                f'<li><time datetime="{html.escape(it["date"])}">{html.escape(mm_dd)}</time>'
                f'<a class="title" href="{html.escape(it["url"])}">{html.escape(it["title"])}</a>'
                f'<ul class="tags" aria-label="标签">{tags_li}</ul></li>'
            )
        year_sections.append(
            f'<section class="year" aria-labelledby="y{yr}">'
            f'<h2 id="y{yr}">{yr}<span class="count">{len(yr_items)} 篇</span></h2>'
            f'<ol class="archive-list">{"".join(lis)}</ol></section>'
        )

    all_tags_html = render_top_tags_ul(sorted_tags, tag_id_map, limit=None)

    main_html = f"""  <section class="page-intro">
    <h1>归档</h1>
    <p>共 {len(all_items)} 篇，按年份倒序排列。</p>
  </section>
  <div class="layout">
    <div class="card archive">{"".join(year_sections)}</div>
    <aside class="aside" aria-label="侧栏">
      <section class="card"><h2>按标签找</h2><p>点标签只看这一类文章。</p>
        {all_tags_html}
      </section>
    </aside>
  </div>"""

    html_out = render_shell_page(
        title="归档 · Lee Pepe",
        description="Lee Pepe 的个人博客文章时间轴归档。",
        active_nav="archive",
        main_html=main_html,
    )
    (REPO_ROOT / "archive" / "index.html").write_text(html_out, encoding="utf-8")


def build_tags_page(
    sorted_tags: list[tuple[str, list[dict[str, Any]]]],
    tag_id_map: dict[str, str],
) -> None:
    filter_lis: list[str] = []
    sections_html: list[str] = []

    for idx, (tag_name, items) in enumerate(sorted_tags):
        tid = tag_id_map[tag_name]
        curr = ' aria-current="true"' if idx == 0 else ""
        filter_lis.append(
            f'<li><a class="tag" href="#{tid}"{curr}>{html.escape(tag_name)} <span class="count">{len(items)}</span></a></li>'
        )

        by_year: dict[str, list[dict[str, Any]]] = {}
        for it in items:
            by_year.setdefault(it["date"][:4], []).append(it)

        year_blocks: list[str] = []
        for yr in sorted(by_year.keys(), reverse=True):
            lis = "".join(
                f'<li><time datetime="{html.escape(it["date"])}">{html.escape(it["date"][5:])}</time>'
                f'<a class="title" href="{html.escape(it["url"])}">{html.escape(it["title"])}</a></li>'
                for it in by_year[yr]
            )
            year_blocks.append(
                f'<h3 class="section-label" style="margin-top:12px">{yr}</h3>'
                f'<ol class="archive-list">{lis}</ol>'
            )

        sections_html.append(
            f'<section class="year tag-section" id="{tid}" aria-labelledby="h{tid}">'
            f'<h2 id="h{tid}">#{html.escape(tag_name)}<span class="count">{len(items)} 篇</span></h2>'
            f'{"".join(year_blocks)}</section>'
        )

    main_html = f"""  <section class="page-intro">
    <h1>标签</h1>
    <p>{len(sorted_tags)} 个标签，每个标签下按年份分组。</p>
  </section>
  <div class="card filter-bar"><p class="section-label">全部标签</p><ul class="tags">{"".join(filter_lis)}</ul></div>
  <div class="card archive">{"".join(sections_html)}</div>"""

    html_out = render_shell_page(
        title="标签 · Lee Pepe",
        description="Lee Pepe 的个人博客标签索引。",
        active_nav="tags",
        main_html=main_html,
    )
    (REPO_ROOT / "tags" / "index.html").write_text(html_out, encoding="utf-8")


def build_about_page(
    learn_count: int,
    thought_count: int,
    series_count: int = 2,
    series_ep_count: int = 7,
) -> None:
    main_html = f"""  <div class="about">
    <article class="card article">
      <div class="about-head">
        <span class="avatar avatar--lg" aria-hidden="true">L</span>
        <div><h1>你好，我是 Lee Pepe</h1><p>iOS 开发者，也写前端和 AI 工作流。</p></div>
      </div>
      <ul class="facts">
        <li><span class="k">减重</span><span class="v">60 斤</span></li>
        <li><span class="k">写博客始于</span><span class="v">2016 年</span></li>
        <li><span class="k">全站专栏文章</span><span class="v">{learn_count + series_ep_count + thought_count} 篇</span></li>
      </ul>
      <div class="prose">
        <p>描述一下我？我也不太知道怎么描述。生活里从 210 斤减到现在的 150 斤，喜欢健身、跑步、篮球，想去试试跑酷。</p>
        <p>毕业后一直在写代码：iOS、自然语言、前端都做过。最近在用多个 AI agent 协作做个人项目，也在学心理学。</p>
        <h2 id="columns">博客专栏</h2>
        <ul>
          <li><strong><a href="/series/">体系专栏（{series_count} 个体系 · 已更新 {series_ep_count} 讲）</a></strong>：按完整学科骨架与模块递进的长连载课程（NASM 运动科学 24 讲、WWDC Liquid Glass 6 讲），每读完一讲标 Done 解锁下一讲。</li>
          <li><strong><a href="/learn/">求知单篇（{learn_count} 篇）</a></strong>：独立成篇的硬核科普与工程拆解，按「一句话结论 → 核心痛点问答 → 立即可用清单 → 叙事与制作拆解」沉淀。</li>
          <li><strong><a href="/thoughts/">思考与感悟（{thought_count} 篇）</a></strong>：记录日常折腾智能家居、减法工具设计与生活习惯时的真实随笔。</li>
        </ul>
        <h2 id="now">现在在做</h2>
        <ul>
          <li><strong>VitalStride</strong>：记录训练和身体数据的 App。</li>
          <li><strong>AIDash</strong>：每天一份 AI 资讯简报。</li>
          <li><strong>Strata</strong>：给这些项目共用的一套设计系统，也是这个博客的样子。</li>
        </ul>
        <h2 id="contact">联系我</h2>
        <p>最快的方式是在 GitHub 上提 issue，或者订阅 RSS 看新文章。</p>
      </div>
      <div class="links">
        <a class="btn btn--primary" href="https://github.com/LeePepe">GitHub @LeePepe</a>
        <a class="btn btn--secondary" href="/feed.xml">订阅 RSS</a>
      </div>
    </article>
  </div>"""

    html_out = render_shell_page(
        title="关于 · Lee Pepe",
        description="关于 Lee Pepe：从 210 斤到 150 斤，写代码也写生活。",
        active_nav="about",
        main_html=main_html,
    )
    (REPO_ROOT / "about" / "index.html").write_text(html_out, encoding="utf-8")


def build_404_page() -> None:
    main_html = """  <section class="card card--flush">
    <div class="empty-state">
      <span class="empty-state__mark" aria-hidden="true">404</span>
      <h1>找不到这一页</h1>
      <p>链接可能写错了，或者文章已经挪走。回首页看看最新的几篇，或者按标签翻。</p>
      <div class="empty-state__actions"><a class="btn btn--primary" href="/">回首页</a><a class="btn btn--secondary" href="/archive/">看归档</a><a class="btn btn--ghost" href="/tags/">按标签找</a></div>
    </div>
  </section>"""

    html_out = render_shell_page(
        title="页面不存在 · Lee Pepe",
        description="页面不存在 — 返回首页、查看归档或按标签浏览。",
        active_nav="",
        main_html=main_html,
    )
    (REPO_ROOT / "404.html").write_text(html_out, encoding="utf-8")


def build_feed_xml(all_items: list[dict[str, Any]]) -> None:
    updated_iso = f"{all_items[0]['date']}T08:00:00+08:00" if all_items else datetime.now(timezone.utc).isoformat()
    entries_xml: list[str] = []
    for item in all_items:
        full_url = f"{SITE_URL}{item['url']}"
        item_iso = f"{item['date']}T08:00:00+08:00"
        cats = "".join(f'<category term="{html.escape(t, quote=True)}"/>' for t in item["tags"])
        entries_xml.append(
            f"""  <entry>
    <title>{html.escape(item["title"])}</title>
    <link href="{html.escape(full_url, quote=True)}" rel="alternate" type="text/html"/>
    <id>{html.escape(full_url)}</id>
    <published>{item_iso}</published>
    <updated>{item_iso}</updated>
    <author><name>Lee Pepe</name></author>
    {cats}
    <summary type="html">{html.escape(item["teaser"])}</summary>
  </entry>"""
        )

    feed_xml = f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Lee Pepe · 写代码，也写生活</title>
  <subtitle>求知笔记（/learn/）与思考与感悟（/thoughts/）</subtitle>
  <link href="{SITE_URL}/feed.xml" rel="self" type="application/atom+xml"/>
  <link href="{SITE_URL}/" rel="alternate" type="text/html"/>
  <id>{SITE_URL}/</id>
  <updated>{updated_iso}</updated>
  <author>
    <name>Lee Pepe</name>
    <email>1105208297@qq.com</email>
  </author>
{chr(10).join(entries_xml)}
</feed>
"""
    (REPO_ROOT / "feed.xml").write_text(feed_xml, encoding="utf-8")


def _vault_text(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(_vault_text(v) for v in value)
    if isinstance(value, dict):
        return "; ".join(f"{k}: {_vault_text(v)}" for k, v in value.items())
    return str(value or "")


class DemoCatalogParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cards: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag not in {"article", "section", "a"}:
            return
        category = values.get("data-category") or values.get("data-group")
        identifier = values.get("data-variant") or values.get("data-id")
        if category and identifier:
            card = {"category": category, "id": identifier}
            if values.get("data-round"):
                card["round"] = values["data-round"]
            if values.get("data-platform"):
                card["platform"] = values["data-platform"]
            self.cards.append(card)


def scan_demo_projects() -> list[dict[str, Any]]:
    """Present gallery entry points are active; helper pages and nested rounds are excluded."""
    projects = []
    for path in sorted((REPO_ROOT / "demos").glob("*/index.html")):
        if path.parent.name.startswith(("_", ".")):
            continue
        source = path.read_text(encoding="utf-8")
        config_match = re.search(r'<script\b[^>]*\bid="gallery-config"[^>]*>(.*?)</script>', source, re.S)
        try:
            config = json.loads(config_match[1]) if config_match else {}
        except (ValueError, TypeError):
            config = {}
        if not isinstance(config, dict):
            config = {}
        if config.get("active") is False:
            continue
        parser = DemoCatalogParser()
        parser.feed(source)
        def normalize(items):
            unique = {}
            for card in items if isinstance(items, list) else []:
                if not isinstance(card, dict) or card.get("reference"):
                    continue
                category = card.get("category") or card.get("group")
                identifier = card.get("id") or card.get("variant")
                round_value = card.get("round")
                if not isinstance(category, str) or not category or not isinstance(identifier, str) or not identifier or identifier == "current":
                    continue
                if round_value is not None and not isinstance(round_value, (int, str)):
                    continue
                unique.setdefault((category, round_value, identifier), {**card, "category": category, "id": identifier})
            return list(unique.values())
        cards = normalize(config.get("cards")) or normalize(parser.cards)
        if not cards:
            continue
        title_match = re.search(r"<title>(.*?)</title>", source, re.S)
        platforms = sorted({c["platform"] for c in cards if c.get("platform")})
        if not platforms and "macOS" in source:
            platforms = ["macos"]
        projects.append({"goal": path.parent.name, "title": html.unescape(title_match[1]) if title_match else path.parent.name,
                         "url": f"/demos/{path.parent.name}/", "cards": cards,
                         "categories": sorted({c["category"] for c in cards}), "platforms": platforms})
    return projects


DEMOS_SCRIPT = r"""(() => {
  function readEntries(project, storage) {
    const entries = new Map(), add = (category, id) => {
      const key = JSON.stringify([category, id]);
      if (!entries.has(key)) entries.set(key, {category, id, selected: false, starred: false, notes: ''});
      return entries.get(key);
    };
    if (!storage) return [];
    try {
      const state = JSON.parse(storage.getItem('design-gallery:' + project.goal) || storage.getItem('design-gallery-' + project.goal) || '{}');
      if (state && typeof state === 'object' && !Array.isArray(state)) {
        for (const value of Object.values(state)) {
          if (!value || typeof value !== 'object' || typeof value.category !== 'string' || typeof value.id !== 'string') continue;
          const entry = add(value.category, (value.round != null ? 'r' + value.round + '/' : '') + value.id);
          entry.selected = value.selected === true;entry.starred = value.starred === true;
          entry.notes = typeof value.notes === 'string' ? value.notes : '';
        }
      }
    } catch (_) {}
    if (project.goal === 'aidash-cards-redesign') {
      try {
        for (let i = 0; i < storage.length; i++) {
          const key = storage.key(i), value = storage.getItem(key);
          const match = /^aidash-cards-r2:(note|star):([^:]+):(.+)$/.exec(key);
          if (match) {
            const entry = add(match[2], match[3]);
            if (match[1] === 'note') entry.notes = value || '';
            else entry.starred = value === '1';
          } else if (key.startsWith('aidash-cards-r2:selection:select-') && value) {
            add(key.slice('aidash-cards-r2:selection:select-'.length), value).selected = true;
          }
        }
      } catch (_) {}
    }
    return [...entries.values()].sort((a,b) => a.category.localeCompare(b.category) || a.id.localeCompare(b.id));
  }
  function summarize(project, entries) {
    const counts = {notes: 0, starred: 0, selected: 0}, lines = ['Goal: ' + project.goal];
    for (const category of new Set([...(project.categories || []), ...entries.map(e => e.category)])) {
      const items = entries.filter(e => e.category === category);
      lines.push('', '分类：' + category, '选择：' + (items.filter(e => e.selected).map(e => e.id).join('、') || '无'),
        '收藏：' + (items.filter(e => e.starred).map(e => e.id).join('、') || '无'));
      for (const item of items) {
        counts.selected += Number(item.selected); counts.starred += Number(item.starred);
        if (item.notes.trim()) {counts.notes++;lines.push(item.id + ' 观察：\n' + item.notes)}
      }
    }
    return {counts, text: lines.join('\n')};
  }
  if (typeof module !== 'undefined') module.exports = {readEntries, summarize};
  if (typeof document === 'undefined') return;
  const projects = JSON.parse(document.getElementById('demo-catalog').textContent), preview = document.querySelector('.summary-preview'), result = document.getElementById('copy-result');
  let scope = null;
  const storage = () => {try{return localStorage}catch(_){return null}};
  function refresh() {
    const summaries = projects.map(p => summarize(p, readEntries(p, storage())));
    projects.forEach((p, i) => {
      const count = summaries[i].counts;
      document.getElementById('stats-' + i).textContent = `💾 已记录 ${count.notes} 条观察 · ★ ${count.starred} 个收藏 · ✓ 已选 ${count.selected} 项`;
    });
    preview.value = summaries.filter((_, i) => scope === null || projects[i].goal === scope).map(s => s.text).join('\n\n──────────\n\n');
    return preview.value;
  }
  document.querySelectorAll('[data-copy-project], [data-copy-all]').forEach(button => button.addEventListener('click', async () => {
    scope = button.dataset.copyProject || null;
    const text = refresh();
    try {await navigator.clipboard.writeText(text);result.textContent = '已复制完整观察与选型摘要'}
    catch (_) {result.textContent = '剪贴板不可用，请从下方完整摘要手动复制';preview.focus();preview.select()}
  }));
  window.addEventListener('storage', refresh);window.addEventListener('focus', refresh);
  document.addEventListener('visibilitychange', () => {if (!document.hidden) refresh()});
  refresh();
})();"""


def adapt_demo_portals() -> None:
    """Reapply the LeePepe Engineering Notebook header shell to active demo portals, preserving upstream candidate markup/config."""
    shell = render_shell_page(title="Demos", description="", active_nav="demos", main_html="")
    header = re.search(r'<header class="site-header">.*?</header>', shell, re.S)[0]
    assets = '\n'.join(f'<link rel="stylesheet" href="/assets/{name}">' for name in ("colors.css", "strata-theme.css", "blog.css", "vault/portals.css")) + '\n<script src="/assets/theme.js"></script>\n'
    for path in sorted((REPO_ROOT / "demos").glob("*/index.html")):
        goal = path.parent.name
        if goal.startswith(("_", ".")):
            continue
        source = path.read_text(encoding="utf-8")
        source = re.sub(r'<html\b[^>]*>', '<html lang="zh-CN" data-lp-theme="light" data-strata-brand="green" data-strata-material="solid">', source, count=1)
        source = re.sub(r'<link[^>]*href="/assets/(?:colors\.css|strata-theme\.css|blog\.css|vault/portals\.css)"[^>]*>\s*', '', source)
        source = re.sub(r'<script[^>]*src="/assets/theme\.js"[^>]*></script>\s*', '', source)
        source = re.sub(r'<div class="shell">\s*<header class="site-header[^"]*">.*?</header>\s*</div>\s*', '', source, flags=re.S)
        source = re.sub(r'<header class="site-header[^"]*">.*?</header>\s*', '', source, flags=re.S)
        source = re.sub(r'<div class="shell">\s*</div>\s*', '', source)
        source = re.sub(r'(<body\b[^>]*>)\s*', lambda m: m[1] + f'<div class="shell">{header}</div>', source, count=1)
        source = source.replace('</head>', assets + '</head>', 1)
        if goal in ("aidash-cards-redesign", "voxpocket-holistic-redesign"):
            source = re.sub(r'html,body\{[^}]*}', '.gallery-page{margin:0;min-height:100%}', source)
            for selector in ("button,textarea", "button", "button:focus-visible,summary:focus-visible,textarea:focus-visible", "p", "summary", "details+details"):
                scoped = ','.join('.gallery ' + part for part in selector.split(','))
                source = re.sub(r'(?<=[}\n])' + re.escape(selector) + r'(?=\{)', scoped, source)
        path.write_text(source, encoding="utf-8")


def build_demos_index_page() -> None:
    adapt_demo_portals()
    projects = scan_demo_projects()
    cards = []
    for index, project in enumerate(projects):
        title, goal, url = (html.escape(project[key], quote=True) for key in ("title", "goal", "url"))
        platforms = html.escape(" · ".join(project["platforms"]) or "Web")
        cards.append(f'''<article class="card demo-project" data-demo-goal="{goal}"><h2><a href="{url}">{title}</a></h2>
<p>{len(project["categories"])} 个分类 · {len(project["cards"])} 套候选 · {platforms}</p>
<p id="stats-{index}" data-goal-telemetry="{goal}" aria-live="polite">正在读取本浏览器观察记录</p>
<a class="btn btn--secondary" href="{url}">打开 Demo →</a>
<button class="btn btn--primary" type="button" data-copy-project="{goal}" data-copy-goal="{goal}">📋 一键复制该项目观察与选型摘要</button></article>''')
    catalog = json.dumps(projects, ensure_ascii=False).replace("<", "\\u003c").replace("&", "\\u0026")
    main_html = f'''<style>.demo-projects{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:24px}}.demo-project{{padding:24px;overflow-wrap:anywhere}}.demo-project h2{{margin:0 0 16px}}.demo-project .btn{{display:inline-flex;white-space:normal;min-height:44px;margin:8px 8px 8px 0}}.demo-summary{{margin-top:32px}}.summary-preview{{width:100%;min-height:280px;padding:16px;font:inherit;resize:vertical;color:var(--strata-text-primary);background:var(--strata-surface-card);border:1px solid var(--strata-border);border-radius:12px}}</style>
<section class="page-intro"><h1>Demos · 设计观察中心</h1><p>自动汇集当前活跃 Goal Demo。选择、收藏和完整观察笔记只读取本浏览器的已有存储，不修改或清空数据。</p>
<button id="copy-all-demos-summary" class="btn btn--primary" type="button" data-copy-all>📋 一键复制全部项目摘要</button></section>
<section class="demo-projects" aria-label="活跃 Demo 项目">{"".join(cards) or '<p>暂无活跃 Demo。</p>'}</section>
<section class="demo-summary"><h2>完整观察与选型摘要</h2><p id="copy-result" role="status">可预览全文或使用上方按钮复制。</p><textarea class="summary-preview" readonly aria-label="完整观察与选型摘要"></textarea></section>
<script id="demo-catalog" type="application/json">{catalog}</script><script>{DEMOS_SCRIPT}</script>'''
    (REPO_ROOT / "demos").mkdir(exist_ok=True)
    (REPO_ROOT / "demos" / "index.html").write_text(render_shell_page(title="Demos · 设计观察中心", description="活跃 Goal Demo 总目录与完整观察选型摘要。", active_nav="demos", main_html=main_html), encoding="utf-8")


from scripts.vault_components import build_live_stage, build_material_preview


CL_SEMANTICS = {
    "CL-001": {"light": {"canvas":"#0B0D10","surface":"#14181F","ink":"#F5F7FA","muted":"#B7C0CC","accent":"#C8FF00","accent-2":"#F59E0B","border":"#46515F","on-accent":"#10150A"}, "dark": {"canvas":"#050607","surface":"#10151B","ink":"#F5F7FA","muted":"#C4CDD8","accent":"#C8FF00","accent-2":"#F59E0B","border":"#526273","on-accent":"#10150A"}},
    "CL-002": {"light": {"canvas":"#FAF7F2","surface":"#FFFFFF","ink":"#121316","muted":"#4B4E55","accent":"#0F5132","accent-2":"#D97706","border":"#C7BFB2","on-accent":"#FFFFFF"}, "dark": {"canvas":"#17150F","surface":"#242018","ink":"#FFF9ED","muted":"#D4C8B5","accent":"#62D39A","accent-2":"#F2B84B","border":"#665A48","on-accent":"#102419"}},
    "CL-003": {"light": {"canvas":"#EEF7FC","surface":"#FFFFFF","ink":"#0E1117","muted":"#415265","accent":"#0879B5","accent-2":"#C91F45","border":"#B8D3E2","on-accent":"#FFFFFF"}, "dark": {"canvas":"#0E1117","surface":"#18232D","ink":"#F3FAFF","muted":"#B9D2E0","accent":"#38BDF8","accent-2":"#FB7185","border":"#3A596A","on-accent":"#071721"}},
    "CL-004": {"light": {"canvas":"#FFFDF9","surface":"#FFFFFF","ink":"#1F2937","muted":"#5A6575","accent":"#C81F3E","accent-2":"#A56C00","border":"#E6D8C7","on-accent":"#FFFFFF"}, "dark": {"canvas":"#211A18","surface":"#302320","ink":"#FFF8F0","muted":"#E4CFC3","accent":"#FF7A7E","accent-2":"#FACC15","border":"#76554B","on-accent":"#321014"}},
    "CL-005": {"light": {"canvas":"#FFF8F0","surface":"#FFFFFF","ink":"#24121B","muted":"#654451","accent":"#B51863","accent-2":"#B35D00","border":"#E6B6C5","on-accent":"#FFFFFF"}, "dark": {"canvas":"#190B17","surface":"#2A1024","ink":"#FFF3FB","muted":"#E5BBD6","accent":"#F04F9D","accent-2":"#FFC26B","border":"#7C3A6B","on-accent":"#300A22"}},
    "CL-006": {"light": {"canvas":"#F5F6F8","surface":"#FFFFFF","ink":"#1D1D1F","muted":"#4D5663","accent":"#2369C7","accent-2":"#23804F","border":"#C7CFDA","on-accent":"#FFFFFF"}, "dark": {"canvas":"#15191E","surface":"#232930","ink":"#F7FAFC","muted":"#C5D0DC","accent":"#76AEFF","accent-2":"#71D99F","border":"#526273","on-accent":"#0B1A2E"}},
    "CL-007": {"light": {"canvas":"#FFF7E7","surface":"#FFFFFF","ink":"#2E1A47","muted":"#684D63","accent":"#C84F28","accent-2":"#A56C00","border":"#E8C6A7","on-accent":"#FFFFFF"}, "dark": {"canvas":"#20172A","surface":"#30213A","ink":"#FFF6ED","muted":"#E3CBE1","accent":"#FF9875","accent-2":"#FFD25C","border":"#76557A","on-accent":"#351A0E"}},
    "CL-008": {"light": {"canvas":"#F8FAFC","surface":"#FFFFFF","ink":"#0E131F","muted":"#4D5A70","accent":"#4B56B5","accent-2":"#18783D","border":"#C6CEDC","on-accent":"#FFFFFF"}, "dark": {"canvas":"#111522","surface":"#1D2536","ink":"#F4F7FF","muted":"#C1CBE0","accent":"#9DA7FF","accent-2":"#66DB8C","border":"#4B5875","on-accent":"#10152D"}}
}
SEMANTIC_ROLES = ("canvas", "surface", "ink", "muted", "accent", "accent-2", "border", "on-accent")


def build_vault_page() -> None:
    manifest_path = REPO_ROOT / "vault" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    from scripts.vault_components import normalize_title
    for collection in ("cards", "patterns"):
        manifest[collection] = [normalize_title(item) for item in manifest[collection]]
    def esc(v: Any) -> str:
        return html.escape(_vault_text(v), quote=True)
    def fields(item: dict[str, Any]) -> str:
        rows = []
        labels = {"id":"编号","name":"名称","category":"分类","platforms":"平台","source_platforms":"来源平台","primary_dimension":"主坐标","secondary_dimensions":"次坐标","sub_category":"子类","canonical_prompt":"完整配方","apple_native_primitives":"原生原语","reference_links":"参考链接","local_path":"本地路径","learning_state":"学习状态","learning_evidence":"状态证据","core_usage":"核心用法","design_integration":"设计路由","form":"形态"}
        hidden = {"source_prompt_zh", "desktop_macos_implementation", "mobile_ios_implementation", "web_implementation", "native_guardrails", "token_guardrails", "platform_variants", "standard_variants", "usage_count", "rating", "last_used_at", "usage_history"}
        for key, value in item.items():
            if key in hidden: continue
            rows.append(f'<dt>{esc(labels.get(key, key))}</dt><dd>{esc(value)}</dd>')
        return "".join(rows)
    def semantic_swatches(item: dict[str, Any]) -> str:
        if item.get("id") in CL_SEMANTICS:
            return ""
        palette = [(str(x.get("hex", "")).upper(), str(x.get("role", "来源色"))) for x in item.get("semantic_palette", []) if isinstance(x, dict)]
        palette = [(color, role) for color, role in palette if re.fullmatch(r"#[0-9A-F]{6}", color)]
        if not palette:
            return ""
        return '<div class="vault-swatches" aria-label="来源色板">' + "".join(f'<button class="vault-swatch" type="button" data-copy="{color} | {esc(role)}" style="--swatch:{color}"><span>{color}</span><small>{esc(role)}</small></button>' for color, role in palette) + '</div>'
    def mini_specimen(item: dict[str, Any]) -> str:
        ident = str(item.get("id", ""))
        if ident not in CL_SEMANTICS: return ""
        light, dark = CL_SEMANTICS[ident]["light"], CL_SEMANTICS[ident]["dark"]
        style = ";".join(f"--spec-{role}:{light[role]}" for role in SEMANTIC_ROLES)
        dark_style = ";".join(f"--spec-{role}:{dark[role]}" for role in SEMANTIC_ROLES)
        swatches = "".join(f'<button class="vault-swatch" type="button" data-role="{role}" data-copy="{light[role]} | {role}" style="--swatch:{light[role]}" title="复制 {light[role]} {role}"><span>{light[role]}</span><small>{role}</small></button>' for role in SEMANTIC_ROLES)
        # Deliberate UI-area allocation: canvas 50%, surface 20%, accents 15%, text/border 15%.
        pct = [50, 20, 3, 3, 10, 5, 7, 2]
        bar = "".join(f'<span data-role="{role}" style="--swatch:{light[role]};--pct:{pct[i]}%" title="{role} · {pct[i]}%"></span>' for i, role in enumerate(SEMANTIC_ROLES))
        return f'''<div class="vault-mini-specimen" data-specimen-id="{esc(ident)}" data-light-style="{html.escape(style, quote=True)}" data-dark-style="{html.escape(dark_style, quote=True)}" style="{style}"><div class="specimen-top"><strong>Pulse workspace</strong><button type="button" data-specimen-theme-toggle aria-pressed="false">☀ 浅色 / ☾ 深色</button></div><div class="specimen-kpis"><span><b>84%</b><small>本周完成</small></span><span><b>12.8k</b><small>活跃分钟</small></span><em>↗ +18%</em></div><div class="specimen-status">● 状态稳定</div><button class="specimen-cta" type="button" data-specimen-cta>查看本周趋势</button><div class="vault-palette-bar" aria-label="语义角色色带">{bar}</div><div class="vault-swatches" aria-label="Hex 与语义 Token">{swatches}</div></div>'''
    stats = [("设计灵感卡", len(manifest["cards"])),
 ("色彩微缩样板", len([c for c in manifest["cards"] if str(c.get("id", "")).startswith("CL-")])), ("交互与动效模式", len(manifest["patterns"])), ("外部工具与参考库", len(manifest.get("sources", []))), ("动效工具链", len(manifest["toolchains"]))]
    stat_html = "".join(f'<li><span>{esc(label)}</span><strong>{count}</strong></li>' for label, count in stats)
    card_html = []
    for card in manifest["cards"]:
        dims = [card.get("primary_dimension", "")] + list(card.get("secondary_dimensions", []))
        dimension_values = dims + [str(card.get("id", "")).split("-", 1)[0]]
        impl = card.get("desktop_macos_implementation") or card.get("web_implementation") or card.get("mobile_implementation")
        variants = card.get("standard_variants", {})
        primitive_text = " · ".join(card.get("apple_native_primitives") or dict.fromkeys(re.findall(r"(?:SwiftUI|UIKit|AppKit|GlassEffectContainer|DragGesture|Canvas|CSS|Web)", _vault_text(card))))
        variant_html = "".join(f'<section class="vault-variant"><strong>{esc(platform)}</strong><p>{esc(v.get("desktop_macos_implementation"))}</p><p>{esc(v.get("mobile_ios_implementation"))}</p><p>{esc(v.get("web_implementation"))}</p><p>{esc(v.get("native_guardrails") or v.get("token_guardrails"))}</p></section>' for platform,v in variants.items())
        card_html.append(f'''<article class="vault-card vault-design" data-type="design" data-platform="{esc(card.get("source_platforms", card.get("platforms", "")))}" data-dimension="{esc(dimension_values)}" data-search="{esc(card)}"><div class="vault-kicker">{esc(card.get("id"))} · {esc(card.get("category"))}</div><h3>{esc(card.get("name"))}</h3><p class="vault-tags">平台：{esc(card.get("source_platforms"))} · 坐标：{esc(dims)}</p><p class="vault-tags">原生原语：{esc(primitive_text or "未在源记录中声明")}</p>{build_material_preview(card)}{mini_specimen(card)}{build_live_stage(card)}{semantic_swatches(card)}<p>{esc(card.get("source_prompt_zh") or card.get("canonical_prompt"))}</p><details><summary>完整配方、实现与防呆护栏</summary><p>{esc(card.get("canonical_prompt"))}</p>{variant_html}<dl class="vault-fields">{fields(card)}</dl></details></article>''')
    pattern_html = []
    for pattern in manifest["patterns"]:
        states = "".join(f'<span>{esc(s.strip())}</span>' for s in str(pattern.get("state_machine", "")).split("->"))
        pattern_html.append(f'''<article class="vault-card vault-pattern" data-type="pattern" data-platform="{esc(pattern.get("platforms", ""))}" data-dimension="{esc([pattern.get("primary_dimension", "")] + pattern.get("secondary_dimensions", []))}" data-search="{esc(pattern)}"><div class="vault-kicker">{esc(pattern.get("id"))} · 动效层级 {esc(pattern.get("motion_tier"))}</div><h3>{esc(pattern.get("name"))}</h3>{build_live_stage(pattern)}<div class="vault-state-machine">{states}</div><p><strong>SwiftUI / Native：</strong> {esc(pattern.get("mobile_implementation"))}</p><p><strong>Web：</strong> {esc(pattern.get("web_implementation"))}</p><p><strong>Guardrails：</strong> {esc(pattern.get("token_guardrails"))}</p><details><summary>完整模式元数据</summary><dl class="vault-fields">{fields(pattern)}</dl></details></article>''')
    source_html = []
    for source in manifest.get("sources", []):
        link = source.get("source_uri") or ""
        links_html=' '.join(f'<a href="{esc(u)}" rel="noreferrer">参考链接 {i}</a>' for i, u in enumerate(source.get('reference_links', []), 1) if u != link)
        usage_label = "待探索问题" if source.get("question") else "对账结论" if source.get("reconciliation") else "核心用法"
        notes_html = ''.join(f'<p><strong>{label}：</strong>{esc(source[key])}</p>' for key, label in (("why_now", "来源定位"), ("usage_notes", "使用方法"), ("usage_state", "使用记录")) if source.get(key))
        source_html.append(f'<article class="vault-card vault-tool" data-type="source" data-search="{esc(source)}"><div class="vault-kicker">来源实体 · {esc(source.get("learning_state"))}</div><h3>{esc(source.get("source_id"))}</h3><p class="vault-tags">{esc(source.get("local_path"))} · {esc(source.get("form"))}</p><p><a href="{esc(link)}" rel="noreferrer">{esc(link) or "本地来源"}</a> {links_html}</p><p><strong>设计路由：</strong>{esc(source.get("design_routing_ref") or source.get("design_integration"))}</p><p><strong>证据：</strong>{esc(source.get("learning_evidence"))}</p><p><strong>{usage_label}：</strong>{esc(source.get("core_usage"))}</p>{notes_html}</article>')
    toolchain_list = manifest.get("toolchains", [])
    toolchain_html = []
    for tool in toolchain_list:
        toolchain_html.append(f'''<article class="vault-card vault-toolchain" data-type="toolchain" data-platform="{esc(tool.get("platforms", ""))}" data-search="{esc(tool)}"><div class="vault-kicker">{esc(tool.get("id"))} · 工具链</div><h3>{esc(tool.get("name"))}</h3><p>{esc(tool.get("token_integration"))}</p><p class="vault-tags">平台：{esc(tool.get("platforms"))} · 动效层级：{esc(tool.get("motion_tier"))}</p><details><summary>完整工具链元数据</summary><dl class="vault-fields">{fields(tool)}</dl></details></article>''')
    toolchain_filter_label = f"工具链 T-001..{len(toolchain_list):03d}" if toolchain_list else "工具链"
    main_html = f'''<link rel="stylesheet" href="/assets/vault/live.css"><section class="page-intro vault-intro"><div class="vault-kicker">Asset & Inspiration Vault</div><h1>素材库</h1><p>把真实截图、设计卡、动效状态机与工具来源放在同一条可检索的证据链上；与求知笔记保持数据边界。</p></section><ul class="vault-stats">{stat_html}</ul><section class="vault-controls card" aria-label="素材筛选"><div class="vault-filter-group"><span class="vault-filter-label">分类</span><div class="vault-tabs" role="tablist"><button class="vault-filter is-active" data-filter="all" type="button">全部素材</button><button class="vault-filter" data-filter="design" type="button">设计卡</button><button class="vault-filter" data-filter="pattern" type="button">MP/IP 模式</button><button class="vault-filter" data-filter="source" type="button">来源实体</button><button class="vault-filter" data-filter="toolchain" type="button">{toolchain_filter_label}</button></div></div><div class="vault-filter-group"><span class="vault-filter-label">平台</span><div class="vault-tabs"><button class="vault-axis is-active" data-platform="all" type="button">全部平台</button><button class="vault-axis" data-platform="desktop-macos" type="button">macOS Desktop</button><button class="vault-axis" data-platform="mobile-ios" type="button">iOS Mobile</button><button class="vault-axis" data-platform="web" type="button">Web</button></div></div><div class="vault-filter-group"><span class="vault-filter-label">8 维坐标</span><div class="vault-tabs">{"".join(f'<button class="vault-axis" data-dimension="{d}" type="button">{d}</button>' for d in ["CL","VS","GM","MI","LN","CP","DV","TC"])}</div></div><label class="vault-search">关键词 / ID / Hex <input id="vault-search" type="search" placeholder="例如 CL-006、#4F97FF、hallmark" autocomplete="off"></label><p class="vault-result" id="vault-result" aria-live="polite"></p></section><section class="vault-section" aria-labelledby="vault-design"><h2 id="vault-design">设计灵感与原子规范（{len(manifest["cards"])} 张）</h2><div class="vault-grid">{"".join(card_html)}</div></section><section class="vault-section" aria-labelledby="vault-patterns"><h2 id="vault-patterns">动效与交互状态机（{len(manifest["patterns"])} 个）</h2><div class="vault-grid">{"".join(pattern_html)}</div></section><section class="vault-section" aria-labelledby="vault-toolchains"><h2 id="vault-toolchains">动效工具链（{len(toolchain_list)} 个）</h2><div class="vault-grid">{"".join(toolchain_html)}</div></section><section class="vault-section" aria-labelledby="vault-sources"><h2 id="vault-sources">Collected Tools 来源实体（{len(manifest.get("sources", []))} 个）</h2><div class="vault-grid">{"".join(source_html)}</div></section><section class="vault-cli card"><h2>多模态一键导入</h2><p>CLI 默认更新 manifest 并重建静态页；测试时可用 <code>--no-vault-write --no-build</code> 隔离外部目录。</p><pre><code>python3 scripts/vault_ingest.py --image ./shot.png --title "新截图" --measure-palette
python3 scripts/vault_ingest.py --url https://github.com/owner/repo --kind tool
python3 scripts/vault_ingest.py --text "一个可撤销的确认动效" --kind pattern</code></pre></section><dialog class="vault-lightbox" id="vault-lightbox"><button type="button" class="vault-lightbox__close" aria-label="关闭">关闭</button><img alt=""></dialog><script src="/assets/vault/live.js" defer></script>'''
    (REPO_ROOT / "vault" / "index.html").write_text(render_shell_page(title="素材库 · Asset & Inspiration Vault", description="真实截图、设计卡、动效模式与工具来源素材库。", active_nav="vault", main_html=main_html), encoding="utf-8")



def main() -> None:
    series_catalog = build_structured_series()
    STRUCTURED_SERIES[:] = series_catalog
    series_by_id = {s["series_id"]: s for s in series_catalog}
    episode_to_series: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for s in series_catalog:
        for ep in s["episodes"]:
            episode_to_series[ep["slug"]] = (s, ep)

    articles_to_build = load_learn_articles()
    known_slugs = {art["slug"] for art in articles_to_build}
    for s in series_catalog:
        for ep in s["episodes"]:
            if ep["published"] and ep["slug"] not in known_slugs:
                articles_to_build.append(
                    {
                        "num": f"{len(articles_to_build) + 1:02d}",
                        "slug": ep["slug"],
                        "aliases": [],
                        "category": s["short_title"],
                        "title": f"{s['short_title']} {ep['ep_code']}：{ep['title']}",
                        "short_title": f"{ep['ep_code']}：{ep['title']}",
                        "reading_time": "阅读约 7 分钟",
                        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                        "teaser": ep["core_mechanisms"],
                        "sources": [f"concepts/{ep['slug']}.md"],
                        "tags": list(s.get("tags", ["NASM"]))[:3],
                    }
                )
                known_slugs.add(ep["slug"])

    all_learn_items: list[dict[str, Any]] = []
    for art in articles_to_build:
        toc, prose_html, words = parse_learn_article(art)
        s_pair = episode_to_series.get(art["slug"])
        if s_pair:
            s_obj, ep_obj = s_pair
            series_key = "series"
            series_label = f"专栏 · {s_obj['short_title']} {ep_obj['ep_code']}"
            series_id: str | None = s_obj["series_id"]
        else:
            series_key = "learn"
            series_label = "求知单篇"
            series_id = None

        all_learn_items.append(
            {
                "series": series_key,
                "series_label": series_label,
                "series_id": series_id,
                "num": art["num"],
                "slug": art["slug"],
                "aliases": art.get("aliases", []),
                "url": f"/learn/{art['slug']}/",
                "title": strip_emoji(art["title"]),
                "short_title": strip_emoji(art["short_title"]),
                "lede": strip_emoji(art["teaser"]),
                "teaser": strip_emoji(art["teaser"]),
                "date": art["updated"],
                "reading_time": art["reading_time"],
                "category": strip_emoji(art["category"]),
                "tags": [strip_emoji(t) for t in art["tags"]],
                "toc": toc,
                "prose_html": prose_html,
                "words": words,
            }
        )

    standalone_learn_items = sorted(
        (it for it in all_learn_items if not it.get("series_id")),
        key=lambda it: (it["date"], int(it["num"])),
        reverse=True,
    )
    series_learn_items = [it for it in all_learn_items if it.get("series_id")]

    thought_items: list[dict[str, Any]] = []
    for md_path in sorted(VAULT_THOUGHTS_DIR.glob("*.md")):
        thought_items.append(parse_thought_markdown(md_path))
    thought_items.sort(key=lambda x: x["date"], reverse=True)

    all_items = thought_items + all_learn_items
    all_items.sort(key=lambda x: (x["date"], 1 if x["series"] == "thoughts" else 0), reverse=True)

    tag_map: dict[str, list[dict[str, Any]]] = {}
    for item in all_items:
        for t in item["tags"]:
            tag_map.setdefault(t, []).append(item)

    sorted_tags = sorted(tag_map.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    tag_id_map = {t: f"t{idx}" for idx, (t, _) in enumerate(sorted_tags)}

    build_home_page(
        all_items,
        standalone_learn_items,
        thought_items,
        sorted_tags,
        tag_id_map,
        series_catalog=series_catalog,
    )

    build_series_index_page(series_catalog, len(standalone_learn_items), tag_id_map)
    build_series_detail_pages(series_catalog)

    build_series_list_page(
        out_path=LEARN_DIR / "index.html",
        active_nav="learn",
        title="求知单篇",
        intro="独立成篇的硬核科普与工程拆解——用生活教具拆穿抽象技术、物理、商业与生理原理，先给一句话结论，再答核心痛点，最后附立即可用清单。长连载课程请前往「体系专栏（/series/）」。",
        items=standalone_learn_items,
        aside_title="关于求知单篇",
        aside_desc="每篇笔记聚焦一个独立主题，按「一句话结论 · 核心痛点问答 · 立即可用清单 · 叙事与制作拆解」整理；多模块递进的长连载课程已独立至「体系专栏（/series/）」。",
        tag_id_map=tag_id_map,
    )

    build_series_list_page(
        out_path=THOUGHTS_DIR / "index.html",
        active_nav="thoughts",
        title="思考与感悟",
        intro="记录日常折腾智能家居、减法工具设计与生活习惯时的真实随笔。",
        items=thought_items,
        aside_title="关于思考与感悟",
        aside_desc="不追求大而全的系统宏图，只记录那些真正让手头工作和生活变顺手的一点顿悟。",
        tag_id_map=tag_id_map,
    )

    build_post_pages(
        all_learn_items,
        active_nav="learn",
        back_href="/learn/",
        back_label="返回求知单篇",
        base_dir=LEARN_DIR,
        tag_id_map=tag_id_map,
        series_by_id=series_by_id,
    )

    build_post_pages(
        thought_items,
        active_nav="thoughts",
        back_href="/thoughts/",
        back_label="返回思考与感悟",
        base_dir=THOUGHTS_DIR,
        tag_id_map=tag_id_map,
    )

    build_archive_page(all_items, sorted_tags, tag_id_map)
    build_tags_page(sorted_tags, tag_id_map)
    build_about_page(
        len(standalone_learn_items),
        len(thought_items),
        series_count=len(series_catalog),
        series_ep_count=len(series_learn_items),
    )
    build_vault_page()
    build_demos_index_page()
    build_404_page()
    build_feed_xml(all_items)

    print(
        f"Built unified quiet editorial site: {len(series_catalog)} structured series "
        f"({len(series_learn_items)} series episodes), {len(standalone_learn_items)} standalone learn posts, "
        f"{len(thought_items)} thought posts, {len(sorted_tags)} tags."
    )


if __name__ == "__main__":
    main()
