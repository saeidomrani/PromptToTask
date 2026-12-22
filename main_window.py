import os
import sys
from typing import Any, Dict, List, Optional

from PySide6.QtCore import QObject, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from api_client import (
    APIError,
    classify_models_with_ai,
    decompose_prompt,
    fetch_models,
)
from config_store import (
    DEFAULT_CUSTOM_MODELS,
    PROVIDER_PRESETS,
    append_history,
    infer_model_profile,
    load_config,
    make_custom_model,
    save_config,
)
from ui_widgets import InlineThinkingIndicator, ThinkingBanner

SHORTCUT_HINT = "⌘+Enter" if sys.platform == "darwin" else "Ctrl+Enter"


def _tier_badge_object_name(tier: str) -> str:
    t = (tier or "").lower()
    if "fast" in t or "efficient" in t or "cheap" in t:
        return "TierBadgeFast"
    if "frontier" in t or "reason" in t or "flagship" in t:
        return "TierBadgeFrontier"
    if "cod" in t:
        return "TierBadgeCoding"
    if "local" in t or "free" in t:
        return "TierBadgeLocal"
    return "TierBadgeBalanced"


class FetchModelsWorker(QObject):
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, base_url: str, api_token: str, provider_hint: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.api_token = api_token
        self.provider_hint = provider_hint

    def run(self) -> None:
        try:
            models = fetch_models(self.base_url, self.api_token, self.provider_hint)
            self.finished.emit(models)
        except APIError as exc:
            self.error.emit(str(exc))
        except Exception as exc:
            self.error.emit(f"Unexpected error: {exc}")


class ClassifyModelsWorker(QObject):
    finished = Signal(list)
    error = Signal(str)

    def __init__(
        self,
        base_url: str,
        api_token: str,
        planner_model: str,
        models: List[Dict[str, Any]],
        provider_hint: str,
    ) -> None:
        super().__init__()
        self.base_url = base_url
        self.api_token = api_token
        self.planner_model = planner_model
        self.models = models
        self.provider_hint = provider_hint

    def run(self) -> None:
        try:
            classified = classify_models_with_ai(
                base_url=self.base_url,
                api_token=self.api_token,
                planner_model=self.planner_model,
                models=self.models,
                provider_hint=self.provider_hint,
            )
            self.finished.emit(classified)
        except APIError as exc:
            self.error.emit(str(exc))
        except Exception as exc:
            self.error.emit(f"Unexpected error: {exc}")


class DecomposeWorker(QObject):
    finished = Signal(dict, dict)
    error = Signal(str)

    def __init__(
        self,
        base_url: str,
        api_token: str,
        planner_model: str,
        user_prompt: str,
        custom_models: List[Dict[str, Any]],
        output_language: str,
        provider_hint: str,
    ) -> None:
        super().__init__()
        self.base_url = base_url
        self.api_token = api_token
        self.planner_model = planner_model
        self.user_prompt = user_prompt
        self.custom_models = custom_models
        self.output_language = output_language
        self.provider_hint = provider_hint

    def run(self) -> None:
        try:
            result, usage = decompose_prompt(
                base_url=self.base_url,
                api_token=self.api_token,
                planner_model=self.planner_model,
                user_prompt=self.user_prompt,
                custom_models=self.custom_models,
                output_language=self.output_language,
                provider_hint=self.provider_hint,
            )
            self.finished.emit(result, usage)
        except APIError as exc:
            self.error.emit(str(exc))
        except Exception as exc:
            self.error.emit(f"Unexpected error: {exc}")


class MarkdownCodeBox(QFrame):
    """Chat-style Markdown code block with header bar, Raw/Preview toggle, and 1-click Copy."""

    def __init__(self, md_text: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("MarkdownBox")
        self._md_text = md_text

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header bar
        header = QFrame()
        header.setObjectName("MarkdownBoxHeader")
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(12, 7, 10, 7)
        h_layout.setSpacing(8)

        lang_lbl = QLabel("markdown")
        lang_lbl.setObjectName("MdLangTag")
        h_layout.addWidget(lang_lbl)
        h_layout.addStretch()

        self.toggle_btn = QPushButton("Preview")
        self.toggle_btn.setObjectName("GhostButton")
        self.toggle_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_btn.clicked.connect(self._toggle_mode)
        h_layout.addWidget(self.toggle_btn)

        self.copy_btn = QPushButton("Copy Markdown")
        self.copy_btn.setObjectName("CopyButton")
        self.copy_btn.setCursor(Qt.PointingHandCursor)
        self.copy_btn.clicked.connect(self._copy)
        h_layout.addWidget(self.copy_btn)

        layout.addWidget(header)

        # Content stack (Raw Markdown vs Rendered Preview)
        self.stack = QStackedWidget()

        self.raw_view = QPlainTextEdit()
        self.raw_view.setObjectName("MdRawView")
        self.raw_view.setReadOnly(True)
        self.raw_view.setPlainText(md_text)

        self.preview_view = QTextBrowser()
        self.preview_view.setObjectName("MdPreviewView")
        self.preview_view.setOpenExternalLinks(True)
        self.preview_view.setMarkdown(md_text)

        self.stack.addWidget(self.raw_view)
        self.stack.addWidget(self.preview_view)

        # Comfortable auto-height based on content lines
        line_count = max(4, min(18, md_text.count("\n") + len(md_text) // 85 + 2))
        self.stack.setFixedHeight(line_count * 21 + 24)
        layout.addWidget(self.stack)

    def _toggle_mode(self) -> None:
        if self.stack.currentIndex() == 0:
            self.stack.setCurrentIndex(1)
            self.toggle_btn.setText("Raw MD")
        else:
            self.stack.setCurrentIndex(0)
            self.toggle_btn.setText("Preview")

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._md_text)
        self.copy_btn.setText("Copied ✓")
        QTimer.singleShot(1500, lambda: self.copy_btn.setText("Copy Markdown"))


def result_to_markdown(original_prompt: str, result: Dict[str, Any]) -> str:
    lines = ["# PromptToTask Execution Plan", ""]
    if original_prompt.strip():
        lines.append("## Original Prompt")
        lines.append(original_prompt.strip())
        lines.append("")
    if result.get("summary"):
        lines.append("## Routing Strategy")
        lines.append(result["summary"])
        lines.append("")
    if result.get("estimated_savings_note"):
        lines.append(f"**Token Savings Note:** {result['estimated_savings_note']}")
        lines.append("")
    lines.append("## Tasks")
    lines.append("")
    for task in result.get("tasks", []):
        step = task.get("step", "")
        title = task.get("title", "")
        model = task.get("recommended_model", "")
        tier = task.get("model_tier", "")
        reason = task.get("reason", "")
        deps = task.get("depends_on", [])
        expected = task.get("expected_output", "")
        prompt = task.get("prompt", "")

        lines.append(f"### Step {step}: {title}")
        tier_suffix = f" ({tier})" if tier else ""
        lines.append(f"- **Recommended Model:** `{model}`{tier_suffix}")
        if reason:
            lines.append(f"- **Why:** {reason}")
        if deps:
            deps_str = ", ".join(f"Step {d}" for d in deps)
            lines.append(f"- **Depends On:** {deps_str}")
        if expected:
            lines.append(f"- **Expected Output:** {expected}")
        lines.append("")
        lines.append("```markdown")
        lines.append(prompt)
        lines.append("```")
        lines.append("")
    return "\n".join(lines)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PromptToTask — AI Prompt Decomposer & Model Router")
        self.resize(1200, 780)
        self.setMinimumSize(960, 640)
        self.setLayoutDirection(Qt.LeftToRight)

        self.cfg: Dict[str, Any] = load_config()
        self.all_api_models: List[str] = list(self.cfg.get("cached_api_models", []))
        self.editing_model_id: Optional[str] = None
        self.last_result: Optional[Dict[str, Any]] = None
        self.last_prompt: str = ""
        self.last_usage: Dict[str, Any] = {}

        self._active_thread: Optional[QThread] = None
        self._active_worker: Optional[QObject] = None

        self._build_ui()
        self._load_state_into_ui()
        self._switch_page(0)

    def _current_provider_id(self) -> str:
        preset_name = self.cfg.get("provider", "Auto-Detect")
        return PROVIDER_PRESETS.get(preset_name, PROVIDER_PRESETS["Auto-Detect"])["id"]

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(240)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 22, 16, 18)
        sb_layout.setSpacing(8)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel("PT")
        logo.setObjectName("LogoBadge")
        logo.setFixedSize(36, 36)
        logo.setAlignment(Qt.AlignCenter)
        brand_row.addWidget(logo)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        title = QLabel("PromptToTask")
        title.setObjectName("AppTitle")
        subtitle = QLabel("AI Task Router")
        subtitle.setObjectName("AppSubtitle")
        brand_text.addWidget(title)
        brand_text.addWidget(subtitle)
        brand_row.addLayout(brand_text)
        brand_row.addStretch()
        sb_layout.addLayout(brand_row)
        sb_layout.addSpacing(20)

        self.nav_buttons: List[QPushButton] = []
        nav_items = [
            "⚡   Decompose",
            "🤖   My Models",
            "🔑   API Settings",
            "🕘   History",
        ]
        for idx, label in enumerate(nav_items):
            btn = QPushButton(label)
            btn.setObjectName("NavButton")
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda checked=False, i=idx: self._switch_page(i))
            sb_layout.addWidget(btn)
            self.nav_buttons.append(btn)

        sb_layout.addStretch()

        # Sidebar status summary card
        status_card = QFrame()
        status_card.setObjectName("Card")
        sc_layout = QVBoxLayout(status_card)
        sc_layout.setContentsMargins(12, 11, 12, 11)
        sc_layout.setSpacing(5)

        sc_head = QLabel("ACTIVE ENGINE")
        sc_head.setStyleSheet("font-size: 10px; font-weight: 700; color: #64748B; letter-spacing: 0.8px;")
        sc_layout.addWidget(sc_head)

        self.sb_planner_lbl = QLabel("Not configured")
        self.sb_planner_lbl.setWordWrap(True)
        self.sb_planner_lbl.setStyleSheet("font-size: 12px; color: #E2E8F0; font-weight: 600;")
        self.sb_models_lbl = QLabel("0 target models active")
        self.sb_models_lbl.setStyleSheet("font-size: 11.5px; color: #34D399; font-weight: 600;")
        sc_layout.addWidget(self.sb_planner_lbl)
        sc_layout.addWidget(self.sb_models_lbl)
        sb_layout.addWidget(status_card)

        root_layout.addWidget(sidebar)

        # Stacked content pages
        self.pages = QStackedWidget()
        self.pages.addWidget(self._build_decomposer_page())
        self.pages.addWidget(self._build_custom_models_page())
        self.pages.addWidget(self._build_api_settings_page())
        self.pages.addWidget(self._build_history_page())
        root_layout.addWidget(self.pages, 1)

        shortcut = QShortcut(QKeySequence("Ctrl+Return"), self)
        shortcut.activated.connect(self._on_shortcut_run)

    # ------------------------------------------------------------------
    # Page 0: Prompt Decomposer
    # ------------------------------------------------------------------
    def _build_decomposer_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        header_row = QHBoxLayout()
        header_text = QVBoxLayout()
        header_text.setSpacing(3)
        h_title = QLabel("Decompose Prompt into Sequential Tasks")
        h_title.setObjectName("SectionTitle")
        h_hint = QLabel(
            "Enter a broad request. The planner splits it into minimal, fluff-free Markdown tasks and routes each step to the best model from My Models."
        )
        h_hint.setObjectName("SectionHint")
        h_hint.setWordWrap(True)
        header_text.addWidget(h_title)
        header_text.addWidget(h_hint)
        header_row.addLayout(header_text, 1)

        lang_box = QVBoxLayout()
        lang_box.setSpacing(4)
        lang_lbl = QLabel("Output Language")
        lang_lbl.setObjectName("FieldLabel")
        self.lang_combo = QComboBox()
        self.lang_combo.addItems(["Auto (Match Prompt)", "English", "Persian"])
        self.lang_combo.setFixedWidth(180)
        self.lang_combo.currentTextChanged.connect(self._on_language_changed)
        lang_box.addWidget(lang_lbl)
        lang_box.addWidget(self.lang_combo)
        header_row.addLayout(lang_box)
        layout.addLayout(header_row)

        # Quick status pills
        pills_row = QHBoxLayout()
        pills_row.setSpacing(10)

        self.pill_api_btn = QPushButton("Planner: Not selected — Configure API")
        self.pill_api_btn.setObjectName("SecondaryButton")
        self.pill_api_btn.setCursor(Qt.PointingHandCursor)
        self.pill_api_btn.clicked.connect(lambda: self._switch_page(2))
        pills_row.addWidget(self.pill_api_btn)

        self.pill_models_btn = QPushButton("Target Models: 0 active")
        self.pill_models_btn.setObjectName("SecondaryButton")
        self.pill_models_btn.setCursor(Qt.PointingHandCursor)
        self.pill_models_btn.clicked.connect(lambda: self._switch_page(1))
        pills_row.addWidget(self.pill_models_btn)

        pills_row.addStretch()
        layout.addLayout(pills_row)

        # Prompt input card
        input_card = QFrame()
        input_card.setObjectName("Card")
        ic_layout = QVBoxLayout(input_card)
        ic_layout.setContentsMargins(16, 14, 16, 14)
        ic_layout.setSpacing(10)

        p_lbl = QLabel("Your Request / Prompt")
        p_lbl.setObjectName("FieldLabel")
        ic_layout.addWidget(p_lbl)

        self.prompt_input = QPlainTextEdit()
        self.prompt_input.setPlaceholderText(
            "Example: Build a FastAPI + React e-commerce starter, design the PostgreSQL schema, write OpenAPI docs, and translate the landing page copy into German and Spanish..."
        )
        self.prompt_input.setFixedHeight(115)
        ic_layout.addWidget(self.prompt_input)

        action_row = QHBoxLayout()
        self.run_btn = QPushButton(f"⚡ Decompose Prompt  ({SHORTCUT_HINT})")
        self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.setCursor(Qt.PointingHandCursor)
        self.run_btn.clicked.connect(self._run_decompose)
        action_row.addWidget(self.run_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("SecondaryButton")
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_prompt_and_results)
        action_row.addWidget(clear_btn)

        self.run_spinner = InlineThinkingIndicator()
        action_row.addWidget(self.run_spinner)

        self.run_status_lbl = QLabel("")
        self.run_status_lbl.setStyleSheet("color: #93C5FD; font-weight: 600;")
        action_row.addWidget(self.run_status_lbl, 1)
        ic_layout.addLayout(action_row)
        layout.addWidget(input_card)

        # Results scroll area
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidgetResizable(True)
        self.results_container = QWidget()
        self.results_layout = QVBoxLayout(self.results_container)
        self.results_layout.setContentsMargins(2, 4, 6, 18)
        self.results_layout.setSpacing(14)
        self.results_scroll.setWidget(self.results_container)
        layout.addWidget(self.results_scroll, 1)

        self._render_empty_results()
        return page

    # ------------------------------------------------------------------
    # Page 1: My Models (Auto-Tiered, Independent of API)
    # ------------------------------------------------------------------
    def _build_custom_models_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        top_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(3)
        title = QLabel("My Target Models")
        title.setObjectName("SectionTitle")
        hint = QLabel(
            "Add any AI models you have access to (independent of your API provider). Capabilities and tiers are assigned automatically — no manual tiering needed."
        )
        hint.setObjectName("SectionHint")
        hint.setWordWrap(True)
        title_col.addWidget(title)
        title_col.addWidget(hint)
        top_row.addLayout(title_col, 1)

        self.ai_classify_btn = QPushButton("✨ Auto-Classify with AI")
        self.ai_classify_btn.setObjectName("AccentButton")
        self.ai_classify_btn.setCursor(Qt.PointingHandCursor)
        self.ai_classify_btn.clicked.connect(self._run_ai_classify_models)
        top_row.addWidget(self.ai_classify_btn)

        preset_btn = QPushButton("Restore Samples")
        preset_btn.setObjectName("SecondaryButton")
        preset_btn.setCursor(Qt.PointingHandCursor)
        preset_btn.clicked.connect(self._restore_sample_models)
        top_row.addWidget(preset_btn)
        layout.addLayout(top_row)

        # Add / Edit form card (NO manual tier dropdown!)
        form_card = QFrame()
        form_card.setObjectName("Card")
        fc_layout = QVBoxLayout(form_card)
        fc_layout.setContentsMargins(16, 14, 16, 14)
        fc_layout.setSpacing(10)

        self.model_form_title = QLabel("Add Model(s)")
        self.model_form_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #F8FAFC;")
        fc_layout.addWidget(self.model_form_title)

        row1 = QHBoxLayout()
        row1.setSpacing(12)

        name_col = QVBoxLayout()
        name_lbl = QLabel("Model Name (separate multiple with commas):")
        name_lbl.setObjectName("FieldLabel")
        self.cm_name_input = QLineEdit()
        self.cm_name_input.setPlaceholderText("e.g. Claude 3.7 Sonnet, Gemini 2.5 Flash, DeepSeek-R1, o3-mini")
        name_col.addWidget(name_lbl)
        name_col.addWidget(self.cm_name_input)
        row1.addLayout(name_col, 2)

        notes_col = QVBoxLayout()
        notes_lbl = QLabel("Optional Notes (e.g. local, free tier, private):")
        notes_lbl.setObjectName("FieldLabel")
        self.cm_notes_input = QLineEdit()
        self.cm_notes_input.setPlaceholderText("Optional context (tier is detected automatically)")
        notes_col.addWidget(notes_lbl)
        notes_col.addWidget(self.cm_notes_input)
        row1.addLayout(notes_col, 1)

        fc_layout.addLayout(row1)

        btn_row = QHBoxLayout()
        self.cm_save_btn = QPushButton("Add Model")
        self.cm_save_btn.setObjectName("PrimaryButton")
        self.cm_save_btn.setCursor(Qt.PointingHandCursor)
        self.cm_save_btn.clicked.connect(self._save_custom_model)
        btn_row.addWidget(self.cm_save_btn)

        self.cm_cancel_btn = QPushButton("Cancel Edit")
        self.cm_cancel_btn.setObjectName("SecondaryButton")
        self.cm_cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cm_cancel_btn.clicked.connect(self._cancel_edit_custom_model)
        self.cm_cancel_btn.setVisible(False)
        btn_row.addWidget(self.cm_cancel_btn)

        self.cm_spinner = InlineThinkingIndicator()
        btn_row.addWidget(self.cm_spinner)

        self.cm_status_lbl = QLabel("")
        self.cm_status_lbl.setStyleSheet("color: #38BDF8; font-size: 12px; font-weight: 600;")
        btn_row.addWidget(self.cm_status_lbl, 1)
        fc_layout.addLayout(btn_row)

        layout.addWidget(form_card)

        # Scrollable model list
        self.models_scroll = QScrollArea()
        self.models_scroll.setWidgetResizable(True)
        self.models_list_container = QWidget()
        self.models_list_layout = QVBoxLayout(self.models_list_container)
        self.models_list_layout.setContentsMargins(2, 4, 6, 16)
        self.models_list_layout.setSpacing(10)
        self.models_scroll.setWidget(self.models_list_container)
        layout.addWidget(self.models_scroll, 1)

        return page

    # ------------------------------------------------------------------
    # Page 2: API Settings (Multi-Provider: OpenAI, Google Gemini, Anthropic...)
    # ------------------------------------------------------------------
    def _build_api_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        title = QLabel("API Settings (Planner Engine)")
        title.setObjectName("SectionTitle")
        hint = QLabel(
            "Connect any OpenAI-compatible API, Google Gemini (AI Studio), Anthropic Claude, OpenRouter, or local Ollama instance to power the decomposition engine."
        )
        hint.setObjectName("SectionHint")
        hint.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(hint)

        card = QFrame()
        card.setObjectName("Card")
        c_layout = QVBoxLayout(card)
        c_layout.setContentsMargins(18, 18, 18, 18)
        c_layout.setSpacing(12)

        # Provider + Base URL row
        top_fields = QHBoxLayout()
        top_fields.setSpacing(12)

        prov_col = QVBoxLayout()
        prov_lbl = QLabel("API Provider")
        prov_lbl.setObjectName("FieldLabel")
        self.provider_combo = QComboBox()
        self.provider_combo.addItems(list(PROVIDER_PRESETS.keys()))
        self.provider_combo.setFixedWidth(190)
        self.provider_combo.currentTextChanged.connect(self._on_provider_changed)
        prov_col.addWidget(prov_lbl)
        prov_col.addWidget(self.provider_combo)
        top_fields.addLayout(prov_col)

        url_col = QVBoxLayout()
        url_lbl = QLabel("Base URL")
        url_lbl.setObjectName("FieldLabel")
        self.base_url_input = QLineEdit()
        self.base_url_input.setPlaceholderText("https://api.openai.com/v1 or https://generativelanguage.googleapis.com/v1beta")
        url_col.addWidget(url_lbl)
        url_col.addWidget(self.base_url_input)
        top_fields.addLayout(url_col, 1)

        c_layout.addLayout(top_fields)

        # API Token
        tok_lbl = QLabel("API Key / Token")
        tok_lbl.setObjectName("FieldLabel")
        tok_row = QHBoxLayout()
        self.token_input = QLineEdit()
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.setPlaceholderText("sk-... or AIza... (leave empty for local Ollama)")
        tok_row.addWidget(self.token_input, 1)

        self.toggle_tok_btn = QPushButton("Show")
        self.toggle_tok_btn.setObjectName("SecondaryButton")
        self.toggle_tok_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_tok_btn.setFixedWidth(78)
        self.toggle_tok_btn.clicked.connect(self._toggle_token_visibility)
        tok_row.addWidget(self.toggle_tok_btn)
        c_layout.addWidget(tok_lbl)
        c_layout.addLayout(tok_row)

        # Fetch button + status
        fetch_row = QHBoxLayout()
        self.fetch_models_btn = QPushButton("Fetch Available Models")
        self.fetch_models_btn.setObjectName("PrimaryButton")
        self.fetch_models_btn.setCursor(Qt.PointingHandCursor)
        self.fetch_models_btn.clicked.connect(self._fetch_api_models)
        fetch_row.addWidget(self.fetch_models_btn)

        self.api_spinner = InlineThinkingIndicator()
        fetch_row.addWidget(self.api_spinner)

        self.api_status_lbl = QLabel("")
        self.api_status_lbl.setWordWrap(True)
        self.api_status_lbl.setStyleSheet("color: #94A3B8;")
        fetch_row.addWidget(self.api_status_lbl, 1)
        c_layout.addLayout(fetch_row)

        c_layout.addSpacing(4)

        # Live Filter + Visible Model List
        filter_head = QHBoxLayout()
        filter_lbl = QLabel("Search & Select Planner Model")
        filter_lbl.setObjectName("FieldLabel")
        filter_head.addWidget(filter_lbl)
        filter_head.addStretch()
        self.api_models_count_lbl = QLabel("0 models")
        self.api_models_count_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
        filter_head.addWidget(self.api_models_count_lbl)
        c_layout.addLayout(filter_head)

        self.api_model_filter = QLineEdit()
        self.api_model_filter.setPlaceholderText("Filter models (e.g. gemini-2.5, flash, mini, sonnet)...")
        self.api_model_filter.textChanged.connect(self._filter_api_models)
        c_layout.addWidget(self.api_model_filter)

        self.api_model_list = QListWidget()
        self.api_model_list.setObjectName("ApiModelList")
        self.api_model_list.setMinimumHeight(200)
        self.api_model_list.itemClicked.connect(self._on_api_model_item_clicked)
        c_layout.addWidget(self.api_model_list, 1)

        sel_lbl = QLabel("Selected Planner Model (click a model above or enter manually)")
        sel_lbl.setObjectName("FieldLabel")
        self.api_selected_model_input = QLineEdit()
        self.api_selected_model_input.setPlaceholderText("Select a model from the list above...")
        c_layout.addWidget(sel_lbl)
        c_layout.addWidget(self.api_selected_model_input)

        save_row = QHBoxLayout()
        save_btn = QPushButton("Save API Settings")
        save_btn.setObjectName("CopyButton")
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setStyleSheet("padding: 8px 16px; font-size: 13px;")
        save_btn.clicked.connect(self._save_api_settings)
        save_row.addWidget(save_btn)
        save_row.addStretch()
        c_layout.addLayout(save_row)

        layout.addWidget(card, 1)
        return page

    # ------------------------------------------------------------------
    # Page 3: History
    # ------------------------------------------------------------------
    def _build_history_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(14)

        top_row = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(3)
        title = QLabel("Decomposition History")
        title.setObjectName("SectionTitle")
        hint = QLabel("Recent task plans are saved locally so you can reload and copy them anytime.")
        hint.setObjectName("SectionHint")
        col.addWidget(title)
        col.addWidget(hint)
        top_row.addLayout(col, 1)

        clear_hist_btn = QPushButton("Clear History")
        clear_hist_btn.setObjectName("DangerButton")
        clear_hist_btn.setCursor(Qt.PointingHandCursor)
        clear_hist_btn.clicked.connect(self._clear_history)
        top_row.addWidget(clear_hist_btn)
        layout.addLayout(top_row)

        self.history_scroll = QScrollArea()
        self.history_scroll.setWidgetResizable(True)
        self.history_container = QWidget()
        self.history_layout = QVBoxLayout(self.history_container)
        self.history_layout.setContentsMargins(2, 4, 6, 16)
        self.history_layout.setSpacing(10)
        self.history_scroll.setWidget(self.history_container)
        layout.addWidget(self.history_scroll, 1)
        return page

    # ------------------------------------------------------------------
    # State & Navigation
    # ------------------------------------------------------------------
    def _switch_page(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", i == index)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        if index == 3:
            self._render_history()

    def _load_state_into_ui(self) -> None:
        self.provider_combo.blockSignals(True)
        prov = self.cfg.get("provider", "Auto-Detect")
        p_idx = self.provider_combo.findText(prov)
        if p_idx >= 0:
            self.provider_combo.setCurrentIndex(p_idx)
        self.provider_combo.blockSignals(False)

        self.base_url_input.setText(self.cfg.get("base_url", ""))
        self.token_input.setText(self.cfg.get("api_token", ""))

        lang = self.cfg.get("output_language", "Auto (Match Prompt)")
        l_idx = self.lang_combo.findText(lang)
        if l_idx >= 0:
            self.lang_combo.setCurrentIndex(l_idx)

        self._populate_api_model_list(self.all_api_models, self.cfg.get("selected_planner_model", ""))
        self._render_custom_models()
        self._refresh_status_indicators()

    def _refresh_status_indicators(self) -> None:
        planner = (self.cfg.get("selected_planner_model") or "").strip()
        active_count = sum(1 for m in self.cfg.get("custom_models", []) if m.get("enabled", True))
        total_count = len(self.cfg.get("custom_models", []))

        if planner:
            self.sb_planner_lbl.setText(planner)
            self.pill_api_btn.setText(f"🔑 Planner: {planner}")
        else:
            self.sb_planner_lbl.setText("Not configured")
            self.pill_api_btn.setText("🔑 Planner: Not selected — Configure API")

        self.sb_models_lbl.setText(f"{active_count} of {total_count} models active")
        self.pill_models_btn.setText(f"🤖 Target Models: {active_count} active")

    def _on_language_changed(self, text: str) -> None:
        self.cfg["output_language"] = text
        save_config(self.cfg)

    def _on_provider_changed(self, preset_name: str) -> None:
        preset = PROVIDER_PRESETS.get(preset_name)
        if not preset:
            return
        self.cfg["provider"] = preset_name
        if preset["base_url"]:
            self.base_url_input.setText(preset["base_url"])
        self.base_url_input.setPlaceholderText(preset["placeholder"])
        save_config(self.cfg)

    def _on_shortcut_run(self) -> None:
        if self.pages.currentIndex() == 0 and self.run_btn.isEnabled():
            self._run_decompose()

    # ------------------------------------------------------------------
    # API Settings Handlers
    # ------------------------------------------------------------------
    def _toggle_token_visibility(self) -> None:
        if self.token_input.echoMode() == QLineEdit.Password:
            self.token_input.setEchoMode(QLineEdit.Normal)
            self.toggle_tok_btn.setText("Hide")
        else:
            self.token_input.setEchoMode(QLineEdit.Password)
            self.toggle_tok_btn.setText("Show")

    def _populate_api_model_list(self, models: List[str], selected: Optional[str] = None) -> None:
        if selected is not None:
            self.api_selected_model_input.setText(selected)
        current = self.api_selected_model_input.text().strip()

        self.api_model_list.blockSignals(True)
        self.api_model_list.clear()
        self.api_model_list.addItems(models)
        if current:
            matches = self.api_model_list.findItems(current, Qt.MatchExactly)
            if matches:
                self.api_model_list.setCurrentItem(matches[0])
                self.api_model_list.scrollToItem(matches[0])
        self.api_model_list.blockSignals(False)

        total = len(self.all_api_models)
        shown = len(models)
        if total == 0:
            self.api_models_count_lbl.setText("No models fetched yet")
        elif shown == total:
            self.api_models_count_lbl.setText(f"{total} models")
        else:
            self.api_models_count_lbl.setText(f"Showing {shown} of {total} models")

    def _on_api_model_item_clicked(self, item) -> None:
        model_name = item.text().strip()
        self.api_selected_model_input.setText(model_name)
        self.cfg["selected_planner_model"] = model_name
        save_config(self.cfg)
        self._refresh_status_indicators()
        self.api_status_lbl.setStyleSheet("color: #34D399; font-weight: 600;")
        self.api_status_lbl.setText(f"Selected planner model: {model_name}")

    def _filter_api_models(self, query: str) -> None:
        q = query.strip().lower()
        filtered = [m for m in self.all_api_models if q in m.lower()] if q else list(self.all_api_models)
        self._populate_api_model_list(filtered)

    def _fetch_api_models(self) -> None:
        base_url = self.base_url_input.text().strip()
        token = self.token_input.text().strip()
        if not base_url:
            QMessageBox.warning(self, "Missing Base URL", "Please enter a Base URL first.")
            return

        self.fetch_models_btn.setEnabled(False)
        self.fetch_models_btn.setText("Fetching...")
        self.api_status_lbl.setText("")
        self.api_spinner.start("Fetching models")

        thread = QThread(self)
        worker = FetchModelsWorker(base_url, token, self._current_provider_id())
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_models_fetched)
        worker.error.connect(self._on_models_fetch_error)
        worker.finished.connect(thread.quit)
        worker.error.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self._active_thread = thread
        self._active_worker = worker
        thread.start()

    def _on_models_fetched(self, models: List[str]) -> None:
        self.api_spinner.stop()
        self.fetch_models_btn.setEnabled(True)
        self.fetch_models_btn.setText("Fetch Available Models")

        self.all_api_models = models
        self.cfg["provider"] = self.provider_combo.currentText()
        self.cfg["base_url"] = self.base_url_input.text().strip()
        self.cfg["api_token"] = self.token_input.text().strip()
        self.cfg["cached_api_models"] = models

        selected = self.api_selected_model_input.text().strip() or self.cfg.get("selected_planner_model", "")
        if not selected or selected not in models:
            selected = models[0]
        self.cfg["selected_planner_model"] = selected
        save_config(self.cfg)

        self.api_model_filter.blockSignals(True)
        self.api_model_filter.clear()
        self.api_model_filter.blockSignals(False)
        self._populate_api_model_list(models, selected)
        self._refresh_status_indicators()

        self.api_status_lbl.setStyleSheet("color: #34D399; font-weight: 600;")
        self.api_status_lbl.setText(f"Fetched {len(models)} models. Click any model below to select it.")

    def _on_models_fetch_error(self, message: str) -> None:
        self.api_spinner.stop()
        self.fetch_models_btn.setEnabled(True)
        self.fetch_models_btn.setText("Fetch Available Models")
        self.api_status_lbl.setStyleSheet("color: #FCA5A5;")
        self.api_status_lbl.setText(message)

    def _save_api_settings(self) -> None:
        self.cfg["provider"] = self.provider_combo.currentText()
        self.cfg["base_url"] = self.base_url_input.text().strip()
        self.cfg["api_token"] = self.token_input.text().strip()
        self.cfg["selected_planner_model"] = self.api_selected_model_input.text().strip()
        save_config(self.cfg)
        self._refresh_status_indicators()
        self.api_status_lbl.setStyleSheet("color: #34D399; font-weight: 600;")
        self.api_status_lbl.setText("API settings saved.")

    # ------------------------------------------------------------------
    # Custom Models Handlers (Auto-Tiered)
    # ------------------------------------------------------------------
    def _save_custom_model(self) -> None:
        raw_name = self.cm_name_input.text().strip()
        notes = self.cm_notes_input.text().strip()

        if not raw_name:
            QMessageBox.warning(self, "Missing Model Name", "Please enter at least one model name.")
            return

        models = self.cfg.get("custom_models", [])
        if self.editing_model_id:
            inferred = infer_model_profile(raw_name, notes)
            for m in models:
                if m.get("id") == self.editing_model_id:
                    m["name"] = raw_name
                    m["notes"] = notes
                    m["auto_tier"] = inferred["auto_tier"]
                    m["auto_capabilities"] = inferred["auto_capabilities"]
                    m["classified_by"] = "auto"
                    break
            self._cancel_edit_custom_model()
            self.cm_status_lbl.setText("Model updated & auto-classified.")
        else:
            names = [n.strip() for n in raw_name.split(",") if n.strip()]
            for n in names:
                models.append(make_custom_model(n, notes, enabled=True))
            self.cm_status_lbl.setText(
                f"Added {len(names)} model(s) with automatic capability tiering."
            )

        self.cfg["custom_models"] = models
        save_config(self.cfg)
        self.cm_name_input.clear()
        self.cm_notes_input.clear()
        self._render_custom_models()
        self._refresh_status_indicators()

    def _start_edit_custom_model(self, model_id: str) -> None:
        for m in self.cfg.get("custom_models", []):
            if m.get("id") == model_id:
                self.editing_model_id = model_id
                self.model_form_title.setText(f"Edit Model: {m.get('name', '')}")
                self.cm_name_input.setText(m.get("name", ""))
                self.cm_notes_input.setText(m.get("notes", ""))
                self.cm_save_btn.setText("Save Changes")
                self.cm_cancel_btn.setVisible(True)
                self.cm_name_input.setFocus()
                break

    def _cancel_edit_custom_model(self) -> None:
        self.editing_model_id = None
        self.model_form_title.setText("Add Model(s)")
        self.cm_name_input.clear()
        self.cm_notes_input.clear()
        self.cm_save_btn.setText("Add Model")
        self.cm_cancel_btn.setVisible(False)

    def _toggle_custom_model(self, model_id: str, checked: bool) -> None:
        for m in self.cfg.get("custom_models", []):
            if m.get("id") == model_id:
                m["enabled"] = checked
                break
        save_config(self.cfg)
        self._refresh_status_indicators()

    def _delete_custom_model(self, model_id: str) -> None:
        self.cfg["custom_models"] = [
            m for m in self.cfg.get("custom_models", []) if m.get("id") != model_id
        ]
        if self.editing_model_id == model_id:
            self._cancel_edit_custom_model()
        save_config(self.cfg)
        self._render_custom_models()
        self._refresh_status_indicators()

    def _restore_sample_models(self) -> None:
        existing_names = {m.get("name", "").lower() for m in self.cfg.get("custom_models", [])}
        added = 0
        for sample in DEFAULT_CUSTOM_MODELS:
            if sample["name"].lower() not in existing_names:
                self.cfg["custom_models"].append(dict(sample))
                added += 1
        save_config(self.cfg)
        self._render_custom_models()
        self._refresh_status_indicators()
        if added == 0:
            self.cm_status_lbl.setText("All sample models are already in your list.")
        else:
            self.cm_status_lbl.setText(f"Restored {added} sample model(s).")

    def _run_ai_classify_models(self) -> None:
        models = self.cfg.get("custom_models", [])
        if not models:
            QMessageBox.information(self, "No Models", "Add at least one model to classify.")
            return

        base_url = (self.cfg.get("base_url") or "").strip()
        api_token = (self.cfg.get("api_token") or "").strip()
        planner_model = (self.cfg.get("selected_planner_model") or "").strip()
        if not base_url or not planner_model:
            reply = QMessageBox.question(
                self,
                "API Not Configured",
                "AI auto-classification uses your selected planner model in API Settings. Go to API Settings now?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                self._switch_page(2)
            return

        self.ai_classify_btn.setEnabled(False)
        self.ai_classify_btn.setText("Classifying...")
        self.cm_status_lbl.setText("")
        self.cm_spinner.start(f"Profiling {len(models)} models with {planner_model}")

        thread = QThread(self)
        worker = ClassifyModelsWorker(
            base_url=base_url,
            api_token=api_token,
            planner_model=planner_model,
            models=models,
            provider_hint=self._current_provider_id(),
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_ai_classify_finished)
        worker.error.connect(self._on_ai_classify_error)
        worker.finished.connect(thread.quit)
        worker.error.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self._active_thread = thread
        self._active_worker = worker
        thread.start()

    def _on_ai_classify_finished(self, classified_items: List[Dict[str, str]]) -> None:
        self.cm_spinner.stop()
        self.ai_classify_btn.setEnabled(True)
        self.ai_classify_btn.setText("✨ Auto-Classify with AI")

        lookup = {
            str(item.get("name", "")).strip().lower(): item
            for item in classified_items
            if isinstance(item, dict)
        }
        updated = 0
        for m in self.cfg.get("custom_models", []):
            key = str(m.get("name", "")).strip().lower()
            match = lookup.get(key)
            if match:
                if match.get("auto_tier"):
                    m["auto_tier"] = str(match["auto_tier"]).strip()
                if match.get("auto_capabilities"):
                    m["auto_capabilities"] = str(match["auto_capabilities"]).strip()
                m["classified_by"] = "ai"
                updated += 1

        save_config(self.cfg)
        self._render_custom_models()
        self.cm_status_lbl.setStyleSheet("color: #34D399; font-size: 12px; font-weight: 600;")
        self.cm_status_lbl.setText(f"AI profiled {updated} model(s) by capability tier.")

    def _on_ai_classify_error(self, message: str) -> None:
        self.cm_spinner.stop()
        self.ai_classify_btn.setEnabled(True)
        self.ai_classify_btn.setText("✨ Auto-Classify with AI")
        self.cm_status_lbl.setStyleSheet("color: #FCA5A5; font-size: 12px;")
        self.cm_status_lbl.setText(message)

    def _render_custom_models(self) -> None:
        self._clear_layout(self.models_list_layout)
        models = self.cfg.get("custom_models", [])
        if not models:
            empty = QLabel("No models added yet. Enter a model name above — its capability tier will be assigned automatically.")
            empty.setStyleSheet("color: #64748B; padding: 24px;")
            empty.setAlignment(Qt.AlignCenter)
            self.models_list_layout.addWidget(empty)
            self.models_list_layout.addStretch()
            return

        for m in models:
            mid = m.get("id", "")
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(15, 12, 15, 12)
            cl.setSpacing(6)

            top = QHBoxLayout()
            cb = QCheckBox(m.get("name", ""))
            cb.setChecked(bool(m.get("enabled", True)))
            cb.setStyleSheet("font-size: 14px; font-weight: 700; color: #F8FAFC;")
            cb.toggled.connect(lambda checked, i=mid: self._toggle_custom_model(i, checked))
            top.addWidget(cb)

            tier_text = m.get("auto_tier", "Balanced")
            tier_lbl = QLabel(tier_text)
            tier_lbl.setObjectName(_tier_badge_object_name(tier_text))
            top.addWidget(tier_lbl)

            src_tag = "AI-Profiled" if m.get("classified_by") == "ai" else "Auto-Tiered"
            src_lbl = QLabel(src_tag)
            src_lbl.setStyleSheet("color: #64748B; font-size: 11px;")
            top.addWidget(src_lbl)
            top.addStretch()

            edit_btn = QPushButton("Edit")
            edit_btn.setObjectName("GhostButton")
            edit_btn.setCursor(Qt.PointingHandCursor)
            edit_btn.clicked.connect(lambda checked=False, i=mid: self._start_edit_custom_model(i))
            top.addWidget(edit_btn)

            del_btn = QPushButton("Remove")
            del_btn.setObjectName("DangerButton")
            del_btn.setCursor(Qt.PointingHandCursor)
            del_btn.clicked.connect(lambda checked=False, i=mid: self._delete_custom_model(i))
            top.addWidget(del_btn)
            cl.addLayout(top)

            caps = (m.get("auto_capabilities") or "").strip()
            if caps:
                c_lbl = QLabel(caps)
                c_lbl.setWordWrap(True)
                c_lbl.setStyleSheet("color: #94A3B8; font-size: 12px; padding-left: 25px;")
                cl.addWidget(c_lbl)

            notes = (m.get("notes") or "").strip()
            if notes:
                n_lbl = QLabel(f"Note: {notes}")
                n_lbl.setWordWrap(True)
                n_lbl.setStyleSheet("color: #64748B; font-size: 11.5px; font-style: italic; padding-left: 25px;")
                cl.addWidget(n_lbl)

            self.models_list_layout.addWidget(card)

        self.models_list_layout.addStretch()

    # ------------------------------------------------------------------
    # Decompose Execution & Rendering
    # ------------------------------------------------------------------
    def _run_decompose(self) -> None:
        prompt = self.prompt_input.toPlainText().strip()
        if not prompt:
            QMessageBox.warning(self, "Empty Prompt", "Please enter a prompt to decompose.")
            return

        base_url = (self.cfg.get("base_url") or "").strip()
        api_token = (self.cfg.get("api_token") or "").strip()
        planner_model = (self.cfg.get("selected_planner_model") or "").strip()

        if not base_url or not planner_model:
            reply = QMessageBox.question(
                self,
                "API Settings Incomplete",
                "Please configure your Base URL and select a planner model in API Settings first. Open API Settings now?",
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply == QMessageBox.Yes:
                self._switch_page(2)
            return

        active_models = [m for m in self.cfg.get("custom_models", []) if m.get("enabled", True)]
        if not active_models:
            QMessageBox.warning(
                self,
                "No Active Target Models",
                "Please enable or add at least one model in 'My Models'.",
            )
            self._switch_page(1)
            return

        self.last_prompt = prompt
        self.run_btn.setEnabled(False)
        self.run_btn.setText("Thinking...")
        self.run_status_lbl.setText("")
        self.run_spinner.start(f"Thinking with {planner_model}")
        self._render_thinking_state(planner_model)

        thread = QThread(self)
        worker = DecomposeWorker(
            base_url=base_url,
            api_token=api_token,
            planner_model=planner_model,
            user_prompt=prompt,
            custom_models=active_models,
            output_language=self.lang_combo.currentText(),
            provider_hint=self._current_provider_id(),
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_decompose_finished)
        worker.error.connect(self._on_decompose_error)
        worker.finished.connect(thread.quit)
        worker.error.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        self._active_thread = thread
        self._active_worker = worker
        thread.start()

    def _render_thinking_state(self, planner_model: str) -> None:
        self._clear_layout(self.results_layout)
        self._thinking_banner = ThinkingBanner(planner_model)
        self.results_layout.addWidget(self._thinking_banner)
        self.results_layout.addStretch()

    def _on_decompose_finished(self, result: Dict[str, Any], usage: Dict[str, Any]) -> None:
        self.run_spinner.stop()
        self.run_btn.setEnabled(True)
        self.run_btn.setText(f"⚡ Decompose Prompt  ({SHORTCUT_HINT})")
        self.last_result = result
        self.last_usage = usage or {}

        task_count = len(result.get("tasks", []))
        self.run_status_lbl.setStyleSheet("color: #34D399; font-weight: 600;")
        self.run_status_lbl.setText(f"Done — {task_count} task(s) generated.")

        append_history(
            self.cfg,
            prompt=self.last_prompt,
            planner_model=self.cfg.get("selected_planner_model", ""),
            result=result,
        )
        self._render_results(result, self.last_usage)

    def _on_decompose_error(self, message: str) -> None:
        self.run_spinner.stop()
        self.run_btn.setEnabled(True)
        self.run_btn.setText(f"⚡ Decompose Prompt  ({SHORTCUT_HINT})")
        self.run_status_lbl.setStyleSheet("color: #FCA5A5; font-weight: 600;")
        self.run_status_lbl.setText("Decomposition failed")
        if self.last_result:
            self._render_results(self.last_result, self.last_usage)
        else:
            self._render_empty_results()
        QMessageBox.critical(self, "API Error", message)

    def _clear_prompt_and_results(self) -> None:
        self.prompt_input.clear()
        self.run_status_lbl.clear()
        self.last_result = None
        self.last_prompt = ""
        self.last_usage = {}
        self._render_empty_results()

    def _render_empty_results(self) -> None:
        self._clear_layout(self.results_layout)
        card = QFrame()
        card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(24, 34, 24, 34)
        lbl = QLabel(
            "Enter a prompt above and click Decompose Prompt.\nEach step will appear here with its recommended model and a copyable Markdown prompt box."
        )
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("color: #64748B; font-size: 13px; line-height: 1.6;")
        cl.addWidget(lbl)
        self.results_layout.addWidget(card)
        self.results_layout.addStretch()

    def _render_results(self, result: Dict[str, Any], usage: Optional[Dict[str, Any]] = None) -> None:
        self._clear_layout(self.results_layout)
        tasks = result.get("tasks", [])

        # Strategy Summary Banner
        banner = QFrame()
        banner.setObjectName("SummaryBanner")
        bl = QVBoxLayout(banner)
        bl.setContentsMargins(16, 14, 16, 14)
        bl.setSpacing(8)

        b_top = QHBoxLayout()
        is_single = result.get("is_single_task", len(tasks) == 1) or len(tasks) == 1
        badge_text = "1 Single Task (No Split Needed)" if is_single else f"{len(tasks)} Sequential Tasks"
        count_badge = QLabel(badge_text)
        count_badge.setObjectName("StepBadge")
        b_top.addWidget(count_badge)

        if usage and usage.get("total_tokens"):
            tok_lbl = QLabel(f"Planner usage: {usage.get('total_tokens')} tokens")
            tok_lbl.setStyleSheet("color: #93C5FD; font-size: 11.5px;")
            b_top.addWidget(tok_lbl)

        b_top.addStretch()

        copy_all_btn = QPushButton("Copy Full Plan (.md)")
        copy_all_btn.setObjectName("SecondaryButton")
        copy_all_btn.setCursor(Qt.PointingHandCursor)
        copy_all_btn.clicked.connect(
            lambda: self._copy_with_feedback(
                result_to_markdown(self.last_prompt, result), copy_all_btn, "Copy Full Plan (.md)"
            )
        )
        b_top.addWidget(copy_all_btn)

        export_btn = QPushButton("Export .md")
        export_btn.setObjectName("SecondaryButton")
        export_btn.setCursor(Qt.PointingHandCursor)
        export_btn.clicked.connect(lambda: self._export_markdown(result))
        b_top.addWidget(export_btn)
        bl.addLayout(b_top)

        if result.get("summary"):
            sum_lbl = QLabel(result["summary"])
            sum_lbl.setWordWrap(True)
            sum_lbl.setStyleSheet("color: #EFF6FF; font-size: 13px;")
            bl.addWidget(sum_lbl)

        if result.get("estimated_savings_note"):
            sav_lbl = QLabel(f"💡 Token Efficiency: {result['estimated_savings_note']}")
            sav_lbl.setWordWrap(True)
            sav_lbl.setStyleSheet("color: #93C5FD; font-size: 12px;")
            bl.addWidget(sav_lbl)

        self.results_layout.addWidget(banner)

        # Sequential Task Cards
        for idx, task in enumerate(tasks, start=1):
            t_card = QFrame()
            t_card.setObjectName("TaskCard")
            tl = QVBoxLayout(t_card)
            tl.setContentsMargins(16, 15, 16, 15)
            tl.setSpacing(10)

            t_head = QHBoxLayout()
            t_head.setSpacing(8)
            step_lbl = QLabel(f"STEP {task.get('step', idx)}")
            step_lbl.setObjectName("StepBadge")
            t_head.addWidget(step_lbl)

            t_title = QLabel(task.get("title", f"Task {idx}"))
            t_title.setStyleSheet("font-size: 15px; font-weight: 700; color: #F8FAFC;")
            t_title.setWordWrap(True)
            t_head.addWidget(t_title, 1)

            if task.get("model_tier"):
                tier_badge = QLabel(task["model_tier"])
                tier_badge.setObjectName(_tier_badge_object_name(task["model_tier"]))
                t_head.addWidget(tier_badge)

            model_badge = QLabel(f"🤖 {task.get('recommended_model', 'Unknown')}")
            model_badge.setObjectName("ModelBadge")
            t_head.addWidget(model_badge)
            tl.addLayout(t_head)

            if task.get("reason"):
                r_lbl = QLabel(f"Why this model: {task['reason']}")
                r_lbl.setWordWrap(True)
                r_lbl.setStyleSheet("color: #CBD5E1; font-size: 12.5px;")
                tl.addWidget(r_lbl)

            meta_parts = []
            deps = task.get("depends_on") or []
            if deps:
                meta_parts.append("Depends on: " + ", ".join(f"Step {d}" for d in deps))
            if task.get("expected_output"):
                meta_parts.append(f"Expected output: {task['expected_output']}")
            if meta_parts:
                meta_lbl = QLabel("  •  ".join(meta_parts))
                meta_lbl.setWordWrap(True)
                meta_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
                tl.addWidget(meta_lbl)

            # Chat-style Markdown Code-Box with Copy & Preview toggle
            md_box = MarkdownCodeBox(task.get("prompt", ""))
            tl.addWidget(md_box)

            self.results_layout.addWidget(t_card)

        self.results_layout.addStretch()

    def _copy_with_feedback(self, text: str, btn: QPushButton, original_label: str) -> None:
        QApplication.clipboard().setText(text)
        btn.setText("Copied ✓")
        QTimer.singleShot(1500, lambda: btn.setText(original_label))

    def _export_markdown(self, result: Dict[str, Any]) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Task Plan as Markdown",
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks_plan.md"),
            "Markdown Files (*.md);;All Files (*)",
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(result_to_markdown(self.last_prompt, result))
            QMessageBox.information(self, "Exported", f"Saved successfully to:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Export Error", str(exc))

    # ------------------------------------------------------------------
    # History Handlers
    # ------------------------------------------------------------------
    def _render_history(self) -> None:
        self._clear_layout(self.history_layout)
        history = self.cfg.get("history", [])
        if not history:
            empty = QLabel("No decomposition history yet.")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("color: #64748B; padding: 28px;")
            self.history_layout.addWidget(empty)
            self.history_layout.addStretch()
            return

        for entry in history:
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(15, 12, 15, 12)
            cl.setSpacing(6)

            top = QHBoxLayout()
            ts = QLabel(entry.get("timestamp", ""))
            ts.setStyleSheet("color: #64748B; font-size: 11.5px;")
            top.addWidget(ts)

            pm = QLabel(f"Planner: {entry.get('planner_model', '-')}")
            pm.setObjectName("TierBadgeBalanced")
            top.addWidget(pm)

            t_count = len(entry.get("result", {}).get("tasks", []))
            tc = QLabel(f"{t_count} task(s)")
            tc.setObjectName("ModelBadge")
            top.addWidget(tc)
            top.addStretch()

            load_btn = QPushButton("Load")
            load_btn.setObjectName("PrimaryButton")
            load_btn.setCursor(Qt.PointingHandCursor)
            load_btn.clicked.connect(lambda checked=False, e=entry: self._load_history_entry(e))
            top.addWidget(load_btn)
            cl.addLayout(top)

            preview = entry.get("prompt", "").strip().replace("\n", " ")
            if len(preview) > 190:
                preview = preview[:190] + "..."
            p_lbl = QLabel(preview)
            p_lbl.setWordWrap(True)
            p_lbl.setStyleSheet("color: #E2E8F0; font-size: 13px;")
            cl.addWidget(p_lbl)

            self.history_layout.addWidget(card)

        self.history_layout.addStretch()

    def _load_history_entry(self, entry: Dict[str, Any]) -> None:
        self.last_prompt = entry.get("prompt", "")
        self.last_result = entry.get("result", {})
        self.prompt_input.setPlainText(self.last_prompt)
        self._render_results(self.last_result, {})
        self._switch_page(0)

    def _clear_history(self) -> None:
        if not self.cfg.get("history"):
            return
        reply = QMessageBox.question(
            self,
            "Clear History",
            "Are you sure you want to clear all saved history?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            self.cfg["history"] = []
            save_config(self.cfg)
            self._render_history()

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------
    @staticmethod
    def _clear_layout(layout: QVBoxLayout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
