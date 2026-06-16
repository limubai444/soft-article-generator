"""桌面 GUI 界面 - 基于 CustomTkinter 的软文生成工具"""

from __future__ import annotations

import re
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from .article_generator import ARTICLE_STYLES, generate_article
from .memory import add_memory, extract_key_points, extract_keywords_from_article
from .config import ProductConfig, get_qiniu_config, get_text_config, get_vision_config
from .formatter import format_markdown, format_plain_text
from .preview import MarkdownPreview
from .qiniu_upload import upload_images
from .topic_generator import ARTICLE_TYPES, generate_topics
from .vision import analyze_images
from .wechat_html import save_wechat_preview

ctk.set_appearance_mode("system")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    """软文生成工具主窗口"""

    def __init__(self) -> None:
        super().__init__()

        self.title("软文生成工具 v1.0")
        self.geometry("1200x800")
        self.minsize(1000, 680)

        self.selected_images: list[str] = []
        self.image_descriptions: list[dict[str, str]] = []
        self.generated_article: str = ""
        self.product_config = ProductConfig.load()

        self._build_ui()
        self._load_product_config()
        self._check_api_config()

    # ------------------------------------------------------------------ #
    #  UI 构建
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # 顶部产品信息栏
        self._build_product_bar()

        # 标签页
        self.tabview = ctk.CTkTabview(self)
        self.tabview.grid(row=1, column=0, padx=12, pady=(0, 4), sticky="nsew")

        tab_topic = self.tabview.add("话题生成")
        tab_article = self.tabview.add("文章生成")

        self._build_topic_tab(tab_topic)
        self._build_article_tab(tab_article)

        # 状态栏
        self.status_var = tk.StringVar(value="就绪")
        status_bar = ctk.CTkLabel(
            self, textvariable=self.status_var, anchor="w",
            font=ctk.CTkFont(size=12),
        )
        status_bar.grid(row=2, column=0, padx=12, pady=(0, 8), sticky="ew")

    # ---------- 产品信息栏 ---------- #

    def _build_product_bar(self) -> None:
        bar = ctk.CTkFrame(self)
        bar.grid(row=0, column=0, padx=12, pady=(12, 4), sticky="ew")
        bar.grid_columnconfigure(1, weight=1)
        bar.grid_columnconfigure(3, weight=2)
        bar.grid_columnconfigure(5, weight=1)

        ctk.CTkLabel(bar, text="产品名称:").grid(row=0, column=0, padx=(12, 4), pady=8)
        self.ent_product_name = ctk.CTkEntry(bar, placeholder_text="例如：轻风像素画")
        self.ent_product_name.grid(row=0, column=1, padx=4, pady=8, sticky="ew")

        ctk.CTkLabel(bar, text="产品描述:").grid(row=0, column=2, padx=(12, 4), pady=8)
        self.ent_product_desc = ctk.CTkEntry(
            bar, placeholder_text="像素画编辑器和拼豆图纸社区",
        )
        self.ent_product_desc.grid(row=0, column=3, padx=4, pady=8, sticky="ew")

        ctk.CTkLabel(bar, text="关键词:").grid(row=0, column=4, padx=(12, 4), pady=8)
        self.ent_keywords = ctk.CTkEntry(
            bar, placeholder_text="像素画,拼豆,图纸,拼豆图纸",
        )
        self.ent_keywords.grid(row=0, column=5, padx=4, pady=8, sticky="ew")

        btn_save = ctk.CTkButton(
            bar, text="保存配置", width=80, command=self._save_product_config,
        )
        btn_save.grid(row=0, column=6, padx=(8, 12), pady=8)

    # ---------- 话题生成标签页 ---------- #

    def _build_topic_tab(self, parent: ctk.CTkFrame) -> None:
        parent.grid_columnconfigure(0, weight=1)
        parent.grid_rowconfigure(2, weight=1)

        # 控制区
        ctrl = ctk.CTkFrame(parent)
        ctrl.grid(row=0, column=0, padx=8, pady=(8, 4), sticky="ew")

        ctk.CTkLabel(ctrl, text="文章类型:").pack(side="left", padx=(12, 4), pady=8)
        self.opt_article_type = ctk.CTkOptionMenu(
            ctrl, values=list(ARTICLE_TYPES.keys()), width=140,
        )
        self.opt_article_type.pack(side="left", padx=4, pady=8)

        ctk.CTkLabel(ctrl, text="生成数量:").pack(side="left", padx=(16, 4), pady=8)
        self.opt_topic_count = ctk.CTkOptionMenu(
            ctrl, values=["5", "10", "15", "20"], width=70,
        )
        self.opt_topic_count.set("10")
        self.opt_topic_count.pack(side="left", padx=4, pady=8)

        self.btn_gen_topics = ctk.CTkButton(
            ctrl, text="生成话题标题", command=self._on_generate_topics,
        )
        self.btn_gen_topics.pack(side="left", padx=(20, 4), pady=8)

        btn_copy_topics = ctk.CTkButton(
            ctrl, text="复制全部标题", width=100, fg_color="gray",
            command=self._copy_all_topics,
        )
        btn_copy_topics.pack(side="right", padx=(4, 12), pady=8)

        # 提示
        hint = ctk.CTkLabel(
            parent, text="提示：点击任意标题可复制到剪贴板，双击可发送到「文章生成」标签页",
            font=ctk.CTkFont(size=12), text_color="gray",
        )
        hint.grid(row=1, column=0, padx=12, pady=2, sticky="w")

        # 结果区
        self.txt_topics = ctk.CTkTextbox(parent, font=ctk.CTkFont(size=14))
        self.txt_topics.grid(row=2, column=0, padx=8, pady=(4, 8), sticky="nsew")
        self.txt_topics.bind("<Double-Button-1>", self._on_topic_double_click)

    # ---------- 文章生成标签页 ---------- #

    def _build_article_tab(self, parent: ctk.CTkFrame) -> None:
        parent.grid_columnconfigure(0, weight=2)
        parent.grid_columnconfigure(1, weight=3)
        parent.grid_rowconfigure(0, weight=1)

        # 左侧输入区
        left = ctk.CTkFrame(parent)
        left.grid(row=0, column=0, padx=(8, 4), pady=8, sticky="nsew")
        left.grid_rowconfigure(6, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # 标题
        ctk.CTkLabel(left, text="文章标题:", font=ctk.CTkFont(weight="bold")).grid(
            row=0, column=0, padx=12, pady=(12, 2), sticky="w",
        )
        self.ent_title = ctk.CTkEntry(left, placeholder_text="输入或从话题生成器获取")
        self.ent_title.grid(row=1, column=0, padx=12, pady=(2, 8), sticky="ew")

        # 图片选择
        img_ctrl = ctk.CTkFrame(left, fg_color="transparent")
        img_ctrl.grid(row=2, column=0, padx=12, pady=(4, 2), sticky="ew")
        ctk.CTkLabel(img_ctrl, text="图片素材:", font=ctk.CTkFont(weight="bold")).pack(
            side="left",
        )
        ctk.CTkButton(
            img_ctrl, text="选择图片", width=80, command=self._select_images,
        ).pack(side="left", padx=(8, 4))
        ctk.CTkButton(
            img_ctrl, text="清空", width=50, fg_color="gray",
            command=self._clear_images,
        ).pack(side="left", padx=4)
        self.lbl_img_count = ctk.CTkLabel(img_ctrl, text="已选: 0 张", text_color="gray")
        self.lbl_img_count.pack(side="left", padx=8)

        # 图片缩略图区域（加大显示）
        self.frm_thumbnails = ctk.CTkScrollableFrame(
            left, height=130, orientation="horizontal",
        )
        self.frm_thumbnails.grid(row=3, column=0, padx=12, pady=(2, 8), sticky="ew")

        # 风格选择
        style_ctrl = ctk.CTkFrame(left, fg_color="transparent")
        style_ctrl.grid(row=4, column=0, padx=12, pady=(4, 2), sticky="ew")
        ctk.CTkLabel(style_ctrl, text="写作风格:", font=ctk.CTkFont(weight="bold")).pack(
            side="left",
        )
        self.opt_style = ctk.CTkOptionMenu(
            style_ctrl, values=list(ARTICLE_STYLES.keys()), width=140,
        )
        self.opt_style.pack(side="left", padx=8)

        # 文案素材
        ctk.CTkLabel(left, text="文案素材/要点:", font=ctk.CTkFont(weight="bold")).grid(
            row=5, column=0, padx=12, pady=(8, 2), sticky="nw",
        )
        self.txt_copy = ctk.CTkTextbox(left, font=ctk.CTkFont(size=13))
        self.txt_copy.grid(row=6, column=0, padx=12, pady=(2, 8), sticky="nsew")

        # 生成按钮
        btn_frame = ctk.CTkFrame(left, fg_color="transparent")
        btn_frame.grid(row=7, column=0, padx=12, pady=(4, 12), sticky="ew")
        self.btn_gen_article = ctk.CTkButton(
            btn_frame, text="生成文章", height=36,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._on_generate_article,
        )
        self.btn_gen_article.pack(side="left", fill="x", expand=True)

        # 右侧输出区
        right = ctk.CTkFrame(parent)
        right.grid(row=0, column=1, padx=(4, 8), pady=8, sticky="nsew")
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        # 输出标题和操作按钮
        out_header = ctk.CTkFrame(right, fg_color="transparent")
        out_header.grid(row=0, column=0, padx=8, pady=(8, 2), sticky="ew")

        ctk.CTkLabel(
            out_header, text="生成结果", font=ctk.CTkFont(size=14, weight="bold"),
        ).pack(side="left")

        self.btn_save = ctk.CTkButton(
            out_header, text="保存文件", width=70, fg_color="gray",
            command=self._save_article,
        )
        self.btn_save.pack(side="right", padx=3)

        self.btn_copy_text = ctk.CTkButton(
            out_header, text="复制纯文本", width=80, fg_color="gray",
            command=self._copy_plain_text,
        )
        self.btn_copy_text.pack(side="right", padx=3)

        self.btn_copy_wechat = ctk.CTkButton(
            out_header, text="复制(微信)", width=80, fg_color="#07C160",
            command=self._copy_wechat,
        )
        self.btn_copy_wechat.pack(side="right", padx=3)

        self.btn_copy_md_qiniu = ctk.CTkButton(
            out_header, text="复制MD(上传七牛)", width=110, fg_color="#e6393f",
            command=self._copy_md_qiniu,
        )
        self.btn_copy_md_qiniu.pack(side="right", padx=3)

        self.btn_copy_md = ctk.CTkButton(
            out_header, text="复制MD", width=65,
            command=self._copy_markdown,
        )
        self.btn_copy_md.pack(side="right", padx=3)

        self.btn_regen = ctk.CTkButton(
            out_header, text="重新生成", width=70, fg_color="orange",
            command=self._on_generate_article,
        )
        self.btn_regen.pack(side="right", padx=3)

        # 输出区：源码 + 渲染预览 双标签
        self.output_tabview = ctk.CTkTabview(right, height=0)
        self.output_tabview.grid(row=1, column=0, padx=8, pady=(2, 8), sticky="nsew")

        tab_source = self.output_tabview.add("Markdown 源码")
        tab_preview = self.output_tabview.add("渲染预览")

        # 源码标签
        tab_source.grid_columnconfigure(0, weight=1)
        tab_source.grid_rowconfigure(0, weight=1)
        self.txt_output = ctk.CTkTextbox(
            tab_source, font=ctk.CTkFont(size=13), wrap="word",
        )
        self.txt_output.grid(row=0, column=0, sticky="nsew")

        # 渲染预览标签
        tab_preview.grid_columnconfigure(0, weight=1)
        tab_preview.grid_rowconfigure(0, weight=1)
        self.md_preview = MarkdownPreview(tab_preview, bg="white", fg="black")
        self.md_preview.grid(row=0, column=0, sticky="nsew")

        # 切换到预览标签时自动刷新
        self.output_tabview.configure(command=self._on_output_tab_change)

    # ------------------------------------------------------------------ #
    #  产品配置
    # ------------------------------------------------------------------ #

    def _save_product_config(self) -> None:
        self.product_config.name = self.ent_product_name.get().strip()
        self.product_config.description = self.ent_product_desc.get().strip()
        self.product_config.keywords = self.ent_keywords.get().strip()
        self.product_config.save()
        self._set_status("产品配置已保存")

    def _load_product_config(self) -> None:
        if self.product_config.name:
            self.ent_product_name.insert(0, self.product_config.name)
        if self.product_config.description:
            self.ent_product_desc.insert(0, self.product_config.description)
        if self.product_config.keywords:
            self.ent_keywords.insert(0, self.product_config.keywords)

    def _get_product_info(self) -> tuple[str, str, str]:
        return (
            self.ent_product_name.get().strip(),
            self.ent_product_desc.get().strip(),
            self.ent_keywords.get().strip(),
        )

    # ------------------------------------------------------------------ #
    #  API 检查
    # ------------------------------------------------------------------ #

    def _check_api_config(self) -> None:
        vision_cfg = get_vision_config()
        text_cfg = get_text_config()
        qiniu_cfg = get_qiniu_config()
        missing: list[str] = []
        if not vision_cfg.is_valid():
            missing.append("视觉AI")
        if not text_cfg.is_valid():
            missing.append("文本AI")
        info_parts: list[str] = []
        if missing:
            info_parts.append(f"警告: {', '.join(missing)} 未配置")
        if not qiniu_cfg.is_valid():
            info_parts.append("七牛云未配置(可选)")
        if info_parts:
            self._set_status("。".join(info_parts) + "。请在 .env 文件中设置。")

    # ------------------------------------------------------------------ #
    #  话题生成
    # ------------------------------------------------------------------ #

    def _on_generate_topics(self) -> None:
        name, desc, kw = self._get_product_info()
        if not name:
            messagebox.showwarning("提示", "请先填写产品名称")
            return

        text_cfg = get_text_config()
        if not text_cfg.is_valid():
            messagebox.showerror("配置错误", "文本AI未配置，请检查 .env 文件")
            return

        self.btn_gen_topics.configure(state="disabled", text="生成中...")
        self._set_status("正在生成话题标题...")

        article_type = self.opt_article_type.get()
        count = int(self.opt_topic_count.get())

        def worker() -> None:
            try:
                topics = generate_topics(
                    text_cfg, name, desc or name, kw, article_type, count,
                )
                self.after(0, lambda: self._on_topics_done(topics))
            except Exception as e:
                self.after(0, lambda: self._on_topics_error(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_topics_done(self, topics: list[str]) -> None:
        self.btn_gen_topics.configure(state="normal", text="生成话题标题")
        self.txt_topics.delete("1.0", "end")
        for topic in topics:
            self.txt_topics.insert("end", topic + "\n\n")
        self._set_status(f"已生成 {len(topics)} 个话题标题")

    def _on_topics_error(self, error: str) -> None:
        self.btn_gen_topics.configure(state="normal", text="生成话题标题")
        self._set_status(f"生成失败: {error}")
        messagebox.showerror("生成失败", f"话题生成出错:\n{error}")

    def _on_topic_double_click(self, event: tk.Event) -> None:
        """双击标题行，发送到文章生成标签页的标题输入框"""
        index = self.txt_topics.index(f"@{event.x},{event.y}")
        line_start = self.txt_topics.index(f"{index} linestart")
        line_end = self.txt_topics.index(f"{index} lineend")
        text = self.txt_topics.get(line_start, line_end).strip()
        if text:
            self.ent_title.delete(0, "end")
            self.ent_title.insert(0, text)
            self.tabview.set("文章生成")
            self._set_status(f"已将标题发送到文章生成: {text}")

    def _copy_all_topics(self) -> None:
        text = self.txt_topics.get("1.0", "end").strip()
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self._set_status("已复制全部标题到剪贴板")
        else:
            self._set_status("没有可复制的标题")

    # ------------------------------------------------------------------ #
    #  图片管理
    # ------------------------------------------------------------------ #

    def _select_images(self) -> None:
        paths = filedialog.askopenfilenames(
            title="选择图片素材",
            filetypes=[
                ("图片文件", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"),
                ("所有文件", "*.*"),
            ],
        )
        if paths:
            self.selected_images.extend(paths)
            self._update_image_display()

    def _clear_images(self) -> None:
        self.selected_images.clear()
        self.image_descriptions.clear()
        self._update_image_display()

    def _remove_image(self, index: int) -> None:
        if 0 <= index < len(self.selected_images):
            self.selected_images.pop(index)
            self._update_image_display()

    def _update_image_display(self) -> None:
        for widget in self.frm_thumbnails.winfo_children():
            widget.destroy()

        self.lbl_img_count.configure(text=f"已选: {len(self.selected_images)} 张")

        if not hasattr(self, "_thumb_refs"):
            self._thumb_refs: list[ctk.CTkImage] = []
        self._thumb_refs.clear()

        for i, path in enumerate(self.selected_images):
            frame = ctk.CTkFrame(self.frm_thumbnails)
            frame.pack(side="left", padx=4, pady=4)

            try:
                img = Image.open(path)
                img.thumbnail((100, 100))
                ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(100, 100))
                self._thumb_refs.append(ctk_img)
                lbl = ctk.CTkLabel(frame, image=ctk_img, text="")
                lbl.pack(padx=2, pady=(2, 0))
            except Exception:
                lbl = ctk.CTkLabel(frame, text="[图片]", width=100, height=100)
                lbl.pack(padx=2, pady=(2, 0))

            name = Path(path).name
            if len(name) > 12:
                name = name[:10] + ".."
            ctk.CTkLabel(frame, text=name, font=ctk.CTkFont(size=10)).pack(pady=0)

            btn_rm = ctk.CTkButton(
                frame, text="x", width=24, height=18, font=ctk.CTkFont(size=10),
                fg_color="gray", command=lambda idx=i: self._remove_image(idx),
            )
            btn_rm.pack(pady=(0, 2))

    # ------------------------------------------------------------------ #
    #  文章生成
    # ------------------------------------------------------------------ #

    def _on_generate_article(self) -> None:
        name, desc, _ = self._get_product_info()
        title = self.ent_title.get().strip()
        copy_text = self.txt_copy.get("1.0", "end").strip()

        if not name:
            messagebox.showwarning("提示", "请先填写产品名称")
            return
        if not title:
            messagebox.showwarning("提示", "请输入文章标题")
            return
        if not copy_text and not self.selected_images:
            messagebox.showwarning("提示", "请至少提供文案素材或图片素材")
            return

        text_cfg = get_text_config()
        if not text_cfg.is_valid():
            messagebox.showerror("配置错误", "文本AI未配置，请检查 .env 文件")
            return

        vision_cfg = get_vision_config()
        has_images = bool(self.selected_images)
        if has_images and not vision_cfg.is_valid():
            messagebox.showerror("配置错误", "已选择图片但视觉AI未配置，请检查 .env 文件")
            return

        style = self.opt_style.get()
        self.btn_gen_article.configure(state="disabled", text="生成中...")
        self.btn_regen.configure(state="disabled")
        self._set_status("正在生成文章...")

        def worker() -> None:
            try:
                img_descs: list[dict[str, str]] = []

                # 1. 分析图片
                if has_images:
                    def progress(i: int, total: int) -> None:
                        self.after(
                            0,
                            lambda: self._set_status(
                                f"正在分析图片 ({i + 1}/{total})...",
                            ),
                        )

                    img_descs = analyze_images(
                        vision_cfg, list(self.selected_images), progress,
                    )
                    self.image_descriptions = img_descs

                # 2. 生成文章
                self.after(0, lambda: self._set_status("正在生成文章内容..."))
                article = generate_article(
                    text_cfg,
                    title=title,
                    style=style,
                    copy_materials=copy_text or "（无额外文案素材，请根据图片内容和产品信息生成）",
                    product_name=name,
                    product_description=desc or name,
                    image_descriptions=img_descs,
                )
                self.after(0, lambda: self._on_article_done(article))

            except Exception as e:
                self.after(0, lambda: self._on_article_error(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_article_done(self, article: str) -> None:
        self.generated_article = article
        self.btn_gen_article.configure(state="normal", text="生成文章")
        self.btn_regen.configure(state="normal")

        # 更新源码
        self.txt_output.delete("1.0", "end")
        self.txt_output.insert("1.0", article)

        # 更新渲染预览
        self._refresh_preview()

        # 保存记忆
        self._save_memory(article)

        # 自动切换到预览标签
        self.output_tabview.set("渲染预览")
        self._set_status("文章生成完成")

    def _save_memory(self, article: str) -> None:
        """生成后自动保存文章摘要到记忆库"""
        try:
            title = self.entry_title.get().strip() or "无标题"
            style = self.style_var.get()
            product_name = self.entry_name.get().strip()
            keywords = extract_keywords_from_article(article)
            key_points = extract_key_points(article)
            image_count = len(self.selected_images)

            add_memory(
                title=title,
                style=style,
                keywords=keywords,
                key_points=key_points,
                product_name=product_name,
                image_count=image_count,
            )
        except Exception:
            pass  # 记忆保存失败不影响主流程

    def _on_article_error(self, error: str) -> None:
        self.btn_gen_article.configure(state="normal", text="生成文章")
        self.btn_regen.configure(state="normal")
        self._set_status(f"生成失败: {error}")
        messagebox.showerror("生成失败", f"文章生成出错:\n{error}")

    # ------------------------------------------------------------------ #
    #  预览
    # ------------------------------------------------------------------ #

    def _on_output_tab_change(self) -> None:
        """切换到预览标签时自动刷新渲染"""
        if self.output_tabview.get() == "渲染预览":
            self._refresh_preview()

    def _refresh_preview(self) -> None:
        """刷新 Markdown 渲染预览"""
        article = self._get_current_article()
        if article:
            self.md_preview.render(article, list(self.selected_images))

    # ------------------------------------------------------------------ #
    #  导出与复制
    # ------------------------------------------------------------------ #

    def _get_current_article(self) -> str:
        return self.txt_output.get("1.0", "end").strip()

    def _copy_markdown(self) -> None:
        article = self._get_current_article()
        if not article:
            self._set_status("没有可复制的内容")
            return
        formatted = format_markdown(article, list(self.selected_images))
        self.clipboard_clear()
        self.clipboard_append(formatted)
        self._set_status("已复制 Markdown 格式到剪贴板")

    def _copy_md_qiniu(self) -> None:
        """上传图片到七牛云后复制 Markdown（图片链接为 CDN 地址）"""
        article = self._get_current_article()
        if not article:
            self._set_status("没有可复制的内容")
            return

        if not self.selected_images:
            # 没有图片，直接复制
            self.clipboard_clear()
            self.clipboard_append(article)
            self._set_status("已复制 Markdown（无图片需要上传）")
            return

        qiniu_cfg = get_qiniu_config()
        if not qiniu_cfg.is_valid():
            messagebox.showerror(
                "配置错误",
                "七牛云未配置。请在 .env 文件中设置:\n"
                "QINIU_ACCESS_KEY\nQINIU_SECRET_KEY\n"
                "QINIU_BUCKET\nQINIU_DOMAIN",
            )
            return

        self.btn_copy_md_qiniu.configure(state="disabled", text="上传中...")
        self._set_status("正在上传图片到七牛云...")

        def worker() -> None:
            try:
                def progress(i: int, total: int) -> None:
                    self.after(
                        0,
                        lambda: self._set_status(
                            f"正在上传图片 ({i + 1}/{total})...",
                        ),
                    )

                results = upload_images(
                    qiniu_cfg, list(self.selected_images), progress,
                )

                # 替换图片路径为 CDN URL
                formatted = article
                for i, item in enumerate(results, 1):
                    url = item.get("url", "")
                    if url:
                        formatted = re.sub(
                            rf"!\[([^\]]*)\]\(图片{i}\)",
                            rf"![\1]({url})",
                            formatted,
                        )

                self.after(0, lambda: self._on_qiniu_done(formatted, results))

            except Exception as e:
                self.after(0, lambda: self._on_qiniu_error(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_qiniu_done(
        self, formatted: str, results: list[dict[str, str]],
    ) -> None:
        self.btn_copy_md_qiniu.configure(state="normal", text="复制MD(上传七牛)")
        errors = [r for r in results if r.get("error")]
        if errors:
            err_msg = "\n".join(
                f"  {Path(r['path']).name}: {r['error']}" for r in errors
            )
            messagebox.showwarning("部分上传失败", f"以下图片上传失败:\n{err_msg}")

        self.clipboard_clear()
        self.clipboard_append(formatted)
        ok_count = len(results) - len(errors)
        self._set_status(
            f"已复制 Markdown（{ok_count}/{len(results)} 张图片已上传到七牛云）",
        )

    def _on_qiniu_error(self, error: str) -> None:
        self.btn_copy_md_qiniu.configure(state="normal", text="复制MD(上传七牛)")
        self._set_status(f"七牛云上传失败: {error}")
        messagebox.showerror("上传失败", f"七牛云上传出错:\n{error}")

    def _copy_wechat(self) -> None:
        """生成微信公众号格式的 HTML 并在浏览器中打开"""
        article = self._get_current_article()
        if not article:
            self._set_status("没有可复制的内容")
            return

        self._set_status("正在生成微信格式...")

        # 构建图片 URL 映射（如果有七牛云 URL）
        image_urls: dict[str, str] | None = None
        image_paths = list(self.selected_images) if self.selected_images else None

        html_path = save_wechat_preview(
            article,
            image_paths=image_paths,
            image_urls=image_urls,
        )
        webbrowser.open(f"file:///{html_path}")
        self._set_status("已在浏览器中打开微信格式预览，点击页面上的「复制全文」按钮复制")

    def _copy_plain_text(self) -> None:
        article = self._get_current_article()
        if not article:
            self._set_status("没有可复制的内容")
            return
        formatted = format_plain_text(article)
        self.clipboard_clear()
        self.clipboard_append(formatted)
        self._set_status("已复制纯文本到剪贴板")

    def _save_article(self) -> None:
        article = self._get_current_article()
        if not article:
            self._set_status("没有可保存的内容")
            return

        path = filedialog.asksaveasfilename(
            title="保存文章",
            defaultextension=".md",
            filetypes=[
                ("Markdown", "*.md"),
                ("文本文件", "*.txt"),
                ("所有文件", "*.*"),
            ],
        )
        if not path:
            return

        qiniu_cfg = get_qiniu_config()
        has_images = bool(self.selected_images)

        if has_images and qiniu_cfg.is_valid():
            self._set_status("正在上传图片到七牛云...")

            def worker() -> None:
                try:
                    def progress(i: int, total: int) -> None:
                        self.after(
                            0,
                            lambda: self._set_status(
                                f"正在上传图片 ({i + 1}/{total})...",
                            ),
                        )

                    results = upload_images(
                        qiniu_cfg, list(self.selected_images), progress,
                    )

                    formatted = article
                    for i, item in enumerate(results, 1):
                        url = item.get("url", "")
                        if url:
                            formatted = re.sub(
                                rf"!\[([^\]]*)\]\(图片{i}\)",
                                rf"![\1]({url})",
                                formatted,
                            )

                    self.after(
                        0,
                        lambda: self._on_save_uploaded(path, formatted, results),
                    )
                except Exception as e:
                    self.after(
                        0,
                        lambda: self._on_save_fallback(path, article, str(e)),
                    )

            threading.Thread(target=worker, daemon=True).start()
        else:
            formatted = format_markdown(article, list(self.selected_images))
            Path(path).write_text(formatted, encoding="utf-8")
            self._set_status(f"文章已保存到: {path}")

    def _on_save_uploaded(
        self, path: str, formatted: str, results: list[dict[str, str]],
    ) -> None:
        Path(path).write_text(formatted, encoding="utf-8")
        errors = [r for r in results if r.get("error")]
        ok_count = len(results) - len(errors)
        if errors:
            err_names = ", ".join(Path(r["path"]).name for r in errors)
            self._set_status(
                f"已保存到 {path}（{ok_count}/{len(results)} 张图片上传成功，"
                f"失败: {err_names}）",
            )
        else:
            self._set_status(
                f"已保存到 {path}（{ok_count} 张图片已上传到七牛云）",
            )

    def _on_save_fallback(
        self, path: str, article: str, error: str,
    ) -> None:
        formatted = format_markdown(article, list(self.selected_images))
        Path(path).write_text(formatted, encoding="utf-8")
        self._set_status(f"已保存到 {path}（七牛云上传失败: {error}，使用本地路径）")

    # ------------------------------------------------------------------ #
    #  工具方法
    # ------------------------------------------------------------------ #

    def _set_status(self, text: str) -> None:
        self.status_var.set(text)
