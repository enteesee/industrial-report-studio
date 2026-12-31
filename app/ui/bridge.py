"""QObject Bridge kết nối Qt Quick/QML với toàn bộ core engine Industrial Report Studio."""

from __future__ import annotations

import copy
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx
from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot
from PySide6.QtGui import QFontDatabase, QGuiApplication

from app.evidence_guard import UNVERIFIED, count_unverified, free_path
from app.ai_client import (
    AIClientError,
    OpenAICompatibleClient,
    normalize_base_url,
    normalize_proxy_url,
    resolve_ssl_verify,
)
from app.ai_log import (
    FEATURE_LABELS,
    feature_label_for,
    get_ai_logger,
    log_ai_event,
    normalize_feature_key,
)
from app.config import (
    API_PROVIDER_PRESETS,
    DEFAULT_CONTEXT_WINDOW,
    DEFAULT_MAX_TOKENS,
    DEFAULT_MODEL,
    DEFAULT_REASONING_EFFORT,
    DEFAULT_TOTAL_BUDGET_TOKENS,
    MAX_CONTEXT_WINDOW,
    MAX_OUTPUT_TOKENS,
    MIN_CONTEXT_WINDOW,
    PRIVACY_NOTICE,
    SUGGESTED_MODELS,
    VALID_REASONING_EFFORTS,
    load_config,
    mask_proxy_url,
    save_config,
    scrub_secret,
    scrub_url,
    validate_extra_headers,
)
from app.graphics import compile_scene
from app.design_system import (
    ARCHETYPE_MAP,
    CREATIVITY_LEVELS,
    contrast_ratio,
    delete_custom_theme,
    duplicate_custom_theme,
    ensure_theme_wcag_contrast,
    export_theme_json,
    get_custom_theme,
    import_theme_json,
    list_all_themes,
    list_custom_themes,
    relative_luminance,
    save_custom_theme,
)
from app.style_reference import compute_theme_token_diff
from app.ingest import (
    CORPORATE_ZIP_HINT,
    IngestError,
    build_pptx_or_zip_file_filters,
    build_reference_chunks,
    build_reference_file_filters,
    build_style_ref_file_filters,
    check_source_pptx_status,
    extract_single_pptx_from_bytes,
    format_os_error_vi,
    normalize_local_path,
    read_file_bytes_safe,
    resolve_source_pptx_bytes,
)
from app.pipeline import merge_slides, split_slide
from app.pptx_export import build_export_manifest, export_html, export_markdown
from app.projects import (
    append_usage_history,
    create_project,
    delete_project,
    get_project,
    list_projects,
    list_snapshots,
    rename_project,
    restore_snapshot,
    save_project,
    save_snapshot,
)
from app.prompt_presets import delete_prompt_preset, list_prompt_presets, save_prompt_preset
from app.qc_code import format_qa_report_markdown, run_code_qc
from app.settings import (
    SLIDE_SIZE_PRESETS,
    ReportSettings,
    delete_preset,
    get_preset,
    list_presets,
    rename_preset,
    save_preset,
)
from app.skills_loader import (
    DEFAULT_SKILL_ASSIGNMENTS,
    delete_skill,
    duplicate_skill,
    export_skill_markdown,
    get_skill_by_id,
    import_skill_files,
    list_skill_slots_with_selection,
    list_skills_metadata,
    save_skill_edit,
    set_skill_enabled,
    set_skill_priority,
)
from app.fonts import WINDOWS_SAFE_FONTS, safe_font_name
from app.slide_ir import apply_slide_diff_decisions, normalize_locks, normalize_permission, parse_slide_scope
from app.source_registry import SOURCE_ROLES, get_mode_role_label, normalize_source_entry
from app.templates import (
    apply_settings_to_theme,
    build_demo_slide_plan,
    list_layouts,
    list_templates,
    list_themes,
    resolve_theme,
)
from app.token_budget import (
    BudgetConfig,
    compute_artifact_max_tokens,
    estimate_run_tokens,
    export_usage_history_csv,
)
from app.translate import (
    SUPPORTED_LANGUAGES,
    export_translated_zip_bytes,
    load_app_glossary,
    rebuild_translated_pptx_with_decisions,
    save_app_glossary,
)
from app.ui.workers import (
    ApiActionWorker,
    ChatWorker,
    ExportWorker,
    IngestWorker,
    PipelineWorker,
    QuizWorker,
    StyleReferenceWorker,
    TranslateWorker,
    VideoWorker,
)

UI_PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#0F1215",
        "surface": "#14181C",
        "surfaceRaised": "#1A1F24",
        "surfaceAlt": "#1C2228",
        "surfaceHover": "#1F2633",
        "surfaceActive": "#252E3E",
        "stageBg": "#0C0F11",
        "border": "#262E3D",
        "borderSubtle": "#1B212C",
        "borderStrong": "#3A465C",
        "text": "#F1F5F9",
        "textSecondary": "#CBD5E1",
        "textMuted": "#94A3B8",
        "accent": "#4FB3C4",
        "accentHover": "#6AC4D3",
        "accentPressed": "#3C9BAC",
        "accentFg": "#6AC4D3",
        "accentSoft": "#11272C",
        "accentSoftHover": "#163239",
        "accentBorder": "#2C5F69",
        "accentText": "#08181B",
        "selectedBg": "#132A30",
        "selectedHoverBg": "#18353C",
        "selectedText": "#F8FAFC",
        "selectedAccent": "#6AC4D3",
        "selectedBorder": "#3C8E9C",
        "disabledBg": "#141820",
        "disabledBorder": "#232A37",
        "disabledText": "#8B99AE",
        "focusRing": "#6AC4D3",
        "ragGreen": "#34D399",
        "ragGreenSoft": "#102820",
        "ragAmber": "#FACC15",
        "ragAmberSoft": "#28220E",
        "ragRed": "#F87171",
        "ragRedSoft": "#2C1518",
        "dangerBg": "#DC2626",
        "dangerHover": "#B91C1C",
        "dangerPressed": "#991B1B",
        "dangerText": "#FFFFFF",
        "successBg": "#15803D",
        "successHover": "#166534",
        "successPressed": "#14532D",
        "successText": "#FFFFFF",
        "shadowColor": "#88000000",
        "badgeBg": "#1C222E",
        "statusBg": "#0D1016",
    },
    "light": {
        "bg": "#F1F3F6",
        "surface": "#F8F9FB",
        "surfaceRaised": "#FFFFFF",
        "surfaceAlt": "#FFFFFF",
        "surfaceHover": "#EAEFF5",
        "surfaceActive": "#DFE6F0",
        "stageBg": "#E8ECF2",
        "border": "#D5DCE6",
        "borderSubtle": "#E4E9F1",
        "borderStrong": "#B4C0D0",
        "text": "#0F172A",
        "textSecondary": "#334155",
        "textMuted": "#4B586B",
        "accent": "#0B5C6B",
        "accentHover": "#09505D",
        "accentPressed": "#07434E",
        "accentFg": "#0A4F5C",
        "accentSoft": "#E6F2F4",
        "accentSoftHover": "#D6EBEE",
        "accentBorder": "#8FC0C8",
        "accentText": "#FFFFFF",
        "selectedBg": "#E2F0F3",
        "selectedHoverBg": "#D3E9ED",
        "selectedText": "#0F172A",
        "selectedAccent": "#0A4F5C",
        "selectedBorder": "#2F7F8D",
        "disabledBg": "#ECEFF4",
        "disabledBorder": "#CFD7E3",
        "disabledText": "#4F5D71",
        "focusRing": "#0B5C6B",
        "ragGreen": "#147236",
        "ragGreenSoft": "#EBF9F0",
        "ragAmber": "#8C5200",
        "ragAmberSoft": "#FEF6DC",
        "ragRed": "#B91C1C",
        "ragRedSoft": "#FDECEC",
        "dangerBg": "#B91C1C",
        "dangerHover": "#991B1B",
        "dangerPressed": "#7F1D1D",
        "dangerText": "#FFFFFF",
        "successBg": "#15803D",
        "successHover": "#166534",
        "successPressed": "#14532D",
        "successText": "#FFFFFF",
        "shadowColor": "#220F172A",
        "badgeBg": "#E6ECF4",
        "statusBg": "#E8ECF2",
    },
}


def _url_to_local_path(raw: Any) -> str:
    """Mọi đường nạp/xuất đi qua MỘT hàm chuẩn hóa ingest.normalize_local_path.

    Nhận QUrl thật từ FileDialog/FolderDialog/kéo thả, repr QUrl do str() hóa,
    file URL percent-encoded/chưa encode (#, ?, khoảng trắng, nháy đơn, tiếng Việt),
    file://localhost, UNC/ổ mạng. KHÔNG str() QUrl trước (str cho repr, regex cũ gãy
    với tên chứa nháy đơn) và KHÔNG QUrl(chuỗi).toLocalFile() (cắt # thành fragment).
    """
    return normalize_local_path(raw)


def _url_list_to_local_paths(raw_list: Any) -> list[str]:
    """Chuẩn hóa danh sách QUrl/URL từ QML (selectedFiles, drop.urls) thành đường dẫn sạch."""
    if not raw_list:
        return []
    return [path for path in (_url_to_local_path(item) for item in raw_list) if path]


MODE_SPECS: dict[str, dict[str, Any]] = {
    "edit_pptx": {
        "id": "edit_pptx",
        "title": "Sửa slide có sẵn",
        "badge": "PATCH",
        "short_desc": "Bắt buộc nạp PPTX gốc (hoặc ZIP chứa 1 PPTX), chọn slide đích, mức quyền sửa và duyệt Diff Accept/Reject.",
        "steps_hint": "1. Nạp PPTX/ZIP gốc · 2. Chọn slide đích & mức sửa · 3. Chạy & duyệt Diff từng slide",
        "run_label": "Sửa slide đã chọn",
        "prompt_placeholder": "Nhập yêu cầu sửa slide đích — vd: cập nhật KPI tháng 11 theo Excel, thêm khối code PLC, rút gọn bullet...",
        "sources_title": "TÀI LIỆU ĐỐI CHIẾU KHI SỬA",
        "sources_empty_text": "Thêm Excel, Word, PDF, code hoặc .zip để đối chiếu số liệu",
        "requires_pptx": True,
        "requires_files": False,
    },
    "create_from_files": {
        "id": "create_from_files",
        "title": "Tạo báo cáo từ kho file",
        "badge": "GROUNDED",
        "short_desc": "Bắt buộc ít nhất 1 nguồn dữ kiện; dựng dàn ý chặt từ dữ kiện, hiện rõ vai trò từng tệp và trích dẫn [Nguồn: tên].",
        "steps_hint": "1. Nạp tệp dữ kiện / ZIP · 2. Kiểm tra vai trò nguồn · 3. Lập dàn ý hoặc tạo báo cáo",
        "run_label": "Tạo báo cáo từ file",
        "prompt_placeholder": "Yêu cầu bổ sung cho báo cáo từ dữ kiện (tùy chọn) — vd: nhấn mạnh chuyền 2 tụt OEE, thêm bảng CAPA...",
        "sources_title": "NGUỒN DỮ KIỆN BẮT BUỘC",
        "sources_empty_text": "Bắt buộc ≥ 1 tệp: Excel, CSV, Word, PDF, PPTX, code hoặc .zip",
        "requires_pptx": False,
        "requires_files": True,
    },
    "create_from_text": {
        "id": "create_from_text",
        "title": "Tạo báo cáo từ mô tả",
        "badge": "CONCEPT",
        "short_desc": "Không bắt buộc file; điền mục tiêu, đối tượng, số slide và tông. Mọi số ước tính được gắn thẻ [GIẢ ĐỊNH].",
        "steps_hint": "1. Điền mục tiêu, đối tượng, số slide & tông · 2. File tham chiếu tùy chọn · 3. Tạo báo cáo",
        "run_label": "Tạo từ mô tả",
        "prompt_placeholder": "Mô tả chi tiết ý tưởng báo cáo — vd: đề xuất đầu tư robot đóng gói xưởng B, so sánh 2 phương án ROI...",
        "sources_title": "THAM CHIẾU (TÙY CHỌN)",
        "sources_empty_text": "Không bắt buộc — thêm tài liệu/ảnh/ZIP nếu muốn gợi ý thêm",
        "requires_pptx": False,
        "requires_files": False,
    },
    "translate_pptx": {
        "id": "translate_pptx",
        "title": "Dịch tài liệu PPTX",
        "badge": "TRANSLATE",
        "short_desc": "Bắt buộc PPTX gốc (hoặc ZIP chứa 1 PPTX), chọn ngôn ngữ đích, cấu hình Glossary & danh sách Không dịch.",
        "steps_hint": "1. Nạp PPTX/ZIP gốc · 2. Chọn ngôn ngữ đích & Glossary/Không dịch · 3. Dịch & duyệt Diff",
        "run_label": "Dịch PPTX",
        "prompt_placeholder": "Hướng dẫn dịch tùy chọn — vd: giữ nguyên mã thiết bị CNC-04, văn phong kỹ thuật chuẩn ISO...",
        "sources_title": "TÀI LIỆU THAM KHẢO THUẬT NGỮ",
        "sources_empty_text": "Tùy chọn — thêm bảng thuật ngữ, SOP hoặc .zip đối chiếu",
        "requires_pptx": True,
        "requires_files": False,
    },
    "create_video": {
        "id": "create_video",
        "title": "Video kỹ thuật 3D",
        "badge": "VIDEO 30s",
        "short_desc": "Video 30 giây từ mô tả (+ tham chiếu tùy chọn): mô phỏng 3D dây chuyền/camera AI Vision/máy móc, dashboard realtime. AI chỉ viết JSON cảnh, app render local.",
        "steps_hint": "1. Mô tả video · 2. Tham chiếu tùy chọn · 3. Tạo video MP4",
        "run_label": "Tạo video 30s",
        "prompt_placeholder": "Mô tả video — vd: camera AI Vision kiểm tra lỗi trên dây chuyền, giảm tỉ lệ lỗi...",
        "sources_title": "THAM CHIẾU (TÙY CHỌN)",
        "sources_empty_text": "Không bắt buộc — thêm tài liệu/số liệu/ảnh nếu muốn bám dữ kiện",
        "requires_pptx": False,
        "requires_files": False,
    },
}


class StudioBridge(QObject):
    """Đối tượng điều phối trạng thái giữa QML và core engine Python (không chứa logic UI cứng)."""

    uiThemeChanged = Signal()
    configChanged = Signal()
    projectsChanged = Signal()
    currentProjectChanged = Signal()
    slidesChanged = Signal()
    selectedSlideChanged = Signal()
    referencesChanged = Signal()
    settingsChanged = Signal()
    presetsChanged = Signal()
    tokenEstimateChanged = Signal()
    budgetChanged = Signal()
    undoRedoChanged = Signal()
    runStateChanged = Signal()
    liveDataChanged = Signal()
    snapshotsChanged = Signal()
    skillsChanged = Signal()
    styleRefChanged = Signal()
    promptPresetsChanged = Signal()
    statusChanged = Signal()
    aiLogChanged = Signal()
    chatChanged = Signal()
    _aiLogEntryReceived = Signal(str)
    toastEmitted = Signal(str, str)  # (level: info|ok|warn|error, message)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._config = load_config()
        self._ui_theme: str = self._config.ui_theme or "dark"
        self._ui_sans_font: str = "Be Vietnam Pro"
        self._ui_mono_font: str = "JetBrains Mono"
        self._available_models: list[str] = list(SUGGESTED_MODELS)
        if self._config.model and self._config.model not in self._available_models:
            self._available_models.insert(0, self._config.model)

        raw_budget = dict(self._config.budget or {})
        if "max_output_tokens" not in raw_budget:
            raw_budget["max_output_tokens"] = self._config.max_tokens
        self._budget_cfg = BudgetConfig.from_dict(raw_budget)
        self._mock_transport: Optional[httpx.AsyncBaseTransport] = None

        # Trạng thái worker
        self._pipeline_worker: Optional[PipelineWorker] = None
        self._translate_worker: Optional[TranslateWorker] = None
        self._video_worker: Optional[VideoWorker] = None
        self._quiz_worker: Optional[QuizWorker] = None
        self._style_worker: Optional[StyleReferenceWorker] = None
        self._api_worker: Optional[ApiActionWorker] = None
        self._chat_worker: Optional[ChatWorker] = None
        self._ingest_worker: Optional[IngestWorker] = None
        self._export_worker: Optional[ExportWorker] = None

        # Nhật ký AI dùng chung & Chat AI (test API)
        self._ai_log_filter: str = "all"
        self._ai_log_entries: list[dict[str, Any]] = get_ai_logger().list_entries(limit=250)
        self._active_ai_feature: str = ""
        self._active_ai_step: str = ""
        self._chat_messages: list[dict[str, Any]] = []
        self._is_chat_streaming: bool = False
        self._aiLogEntryReceived.connect(self._append_ai_log_entry_ui)
        self._ai_log_listener = self._make_ai_log_listener()
        get_ai_logger().subscribe(self._ai_log_listener)
        self.destroyed.connect(self._detach_ai_log_listener)

        # Undo / Redo stack
        self._undo_stack: list[dict[str, Any]] = []
        self._redo_stack: list[dict[str, Any]] = []
        self._max_undo = 45

        # Live view & Diff Accept/Reject state
        self._is_running: bool = False
        self._is_stopping: bool = False
        self._is_chat_stopping: bool = False
        self._current_step: str = ""
        self._current_processing_slide: int = -1
        self._live_stage_state: str = "idle"  # idle | analysis | building | stopping | stopped | done | error
        self._live_step_label: str = ""
        self._live_slide_summary: str = ""
        self._live_active_skill: str = ""
        self._pre_run_slide_plan: Optional[dict[str, Any]] = None
        self._slide_progress_delay: float = 0.02
        self._live_logs: list[dict[str, str]] = []
        self._scene_cache: dict[str, Any] = {}
        self._scene_revision: int = 0  # tăng mỗi lần đổi font/theme: ép live view vẽ lại
        self._live_diff: list[dict[str, Any]] = []
        self._live_partial: dict[str, Any] = {}
        self._live_changed_blocks: list[str] = []
        self._live_expected_total: int = 0
        self._live_draft_titles: list[str] = []
        self._live_stage_preview: str = ""
        self._live_cleared_demo: bool = False
        self._live_finalized_indices: set[int] = set()
        self._pending_before_plan: Optional[dict[str, Any]] = None
        self._pending_proposed_plan: Optional[dict[str, Any]] = None
        self._diff_decisions: dict[int, str] = {}
        self._last_translation_result: Optional[dict[str, Any]] = None
        self._extracted_style_result: dict[str, Any] = {}
        self._is_analyzing_style: bool = False
        self._theme_preview_slides: list[dict[str, Any]] = self._build_theme_preview_slides()
        self._live_usage: dict[str, Any] = {}
        self._qa_report: dict[str, Any] = {}
        self._outline_draft: str = ""
        self._awaiting_outline_approval: bool = False
        self._pending_outline_outputs: dict[str, Any] = {}
        self._run_project_id: str = ""
        self._run_mode: str = ""

        # Status
        self._status_message: str = "Sẵn sàng — Industrial Report Studio (PySide6/QML)"
        self._connection_status: str = "Chưa kiểm tra"
        self._last_export_info: str = ""
        self._last_api_error: dict[str, Any] = {}
        self._last_api_diagnostic: str = ""
        self._pending_api_save: Optional[dict[str, Any]] = None
        self._api_busy: bool = False

        # Nạp hoặc tạo project mặc định
        self._selected_slide_index: int = 0
        self._projects_list = list_projects()
        if self._projects_list:
            loaded = get_project(self._projects_list[0]["id"])
            self._project = loaded if loaded is not None else self._create_initial_project()
        else:
            self._project = self._create_initial_project()

        # Đảm bảo luôn có khung mẫu sẵn để user thấy preview ngay khi mở app
        if not isinstance(self._project.get("slide_plan"), dict) or not self._project["slide_plan"].get("slides"):
            demo = build_demo_slide_plan(
                template_id=self._project.get("template_id", "production"),
                theme=self._project.get("theme"),
            )
            self._project["slide_plan"] = demo
            save_project(self._project["id"], {"slide_plan": demo})

        self._token_estimate: dict[str, Any] = {}
        self._app_glossary_cache: Optional[tuple[dict[str, str], list[str]]] = None
        # Debounce autosave + ước tính token: chuyển menu/gõ prompt không còn
        # ghi toàn bộ project (JSON+SQLite) và quét references đồng bộ trên
        # UI thread mỗi thao tác — nguyên nhân chính của lag chuyển menu.
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setSingleShot(True)
        self._autosave_timer.setInterval(700)
        self._autosave_timer.timeout.connect(self._autosave)
        self._token_timer = QTimer(self)
        self._token_timer.setSingleShot(True)
        self._token_timer.setInterval(300)
        self._token_timer.timeout.connect(lambda: self._recompute_token_estimate(immediate=True))
        self._recompute_token_estimate(immediate=True)

    def _build_theme_preview_slides(self) -> list[dict[str, Any]]:
        """3 slide mẫu thật (KPI / Chart / Table) để xem trước trực tiếp theme trong Theme Studio."""
        demo = build_demo_slide_plan(template_id="production", slide_count=8)
        slides = demo.get("slides") or []
        picked: list[dict[str, Any]] = []
        for target_layout in ("kpi", "chart", "table"):
            match = next((copy.deepcopy(s) for s in slides if str(s.get("layout", "")).lower() == target_layout), None)
            if match is not None:
                picked.append(match)
        return picked

    def _compute_wcag_summary(self, theme: dict[str, Any]) -> dict[str, Any]:
        bg = str(theme.get("bg_color") or "#11151B")
        surf = str(theme.get("surface_color") or bg)
        txt = str(theme.get("text_color") or "#F1F5F9")
        muted = str(theme.get("muted_color") or "#94A3B8")
        accent = str(theme.get("accent_color") or "#F07822")
        r_text_bg = contrast_ratio(txt, bg)
        r_text_surf = contrast_ratio(txt, surf)
        r_muted_surf = contrast_ratio(muted, surf)
        r_accent_bg = contrast_ratio(accent, bg)
        r_accent_surf = contrast_ratio(accent, surf)
        min_text = min(r_text_bg, r_text_surf)
        min_accent = min(r_accent_bg, r_accent_surf)
        passed = min_text >= 4.5 and r_muted_surf >= 4.5 and min_accent >= 4.5
        return {
            "passed": passed,
            "text_ratio": min_text,
            "muted_ratio": r_muted_surf,
            "accent_ratio": min_accent,
        }

    def _create_initial_project(self) -> dict[str, Any]:
        demo = build_demo_slide_plan(template_id="production")
        default_settings = ReportSettings.from_dict(self._config.default_report_settings).to_dict()
        prj = create_project(
            name="Báo cáo Sản xuất — Khung mẫu",
            mode="create_from_text",
            template_id="production",
            theme=default_settings.get("theme_id", "editorial-executive"),
            slide_plan=demo,
            report_meta={
                "title": "Báo cáo Hiệu suất Vận hành Xưởng A",
                "objective": "Tổng hợp OEE, phân tích nguyên nhân dừng máy và đề xuất kế hoạch cải tiến dây chuyền",
                "audience": "Ban Giám đốc & Quản lý vận hành",
                "tone": "Điều hành / Ngắn gọn",
                "slide_count": 8,
                "edit_instructions": "",
                "user_prompt": "",
                "selected_slide_indices": [],
                "slide_scope_expr": "",
                "edit_regions": ["title", "conclusion", "bullets", "kpis", "table", "chart", "notes"],
                "ai_permission": "layout",
                "deck_locks": {
                    "lock_logo": True,
                    "lock_footer": False,
                    "lock_header": False,
                    "lock_colors": False,
                    "lock_master": True,
                    "locked_slide_indices": [],
                },
                "translate_source_lang": "auto",
                "translate_target_lang": "en",
            },
            report_settings=default_settings,
            optimization_mode=self._config.optimization_mode,
        )
        self._projects_list = list_projects()
        return prj

    def set_mock_transport(self, transport: Optional[httpx.AsyncBaseTransport]) -> None:
        """Dành cho pytest & offscreen live-view QC (không ảnh hưởng production)."""
        self._mock_transport = transport

    def _build_ai_client(self) -> OpenAICompatibleClient:
        return OpenAICompatibleClient(
            base_url=self._config.base_url,
            api_key=self._config.api_key,
            timeout_seconds=self._config.timeout_seconds,
            calibration_factor=self._budget_cfg.calibration_factor,
            transport=self._mock_transport,
            proxy_mode=self._config.proxy_mode,
            proxy_url=self._config.proxy_url,
            no_proxy=self._config.no_proxy,
            ca_bundle_path=self._config.ca_bundle_path,
            verify_ssl=self._config.verify_ssl,
            extra_headers=self._config.extra_headers,
            context_window=self._config.context_window,
            reasoning_effort=self._config.reasoning_effort,
        )

    def _push_undo(self) -> None:
        plan = self._project.get("slide_plan")
        if isinstance(plan, dict):
            self._undo_stack.append(copy.deepcopy(plan))
            if len(self._undo_stack) > self._max_undo:
                self._undo_stack.pop(0)
            self._redo_stack.clear()
            self.undoRedoChanged.emit()

    def _autosave(self) -> None:
        timer = getattr(self, "_autosave_timer", None)
        if timer is not None and timer.isActive():
            timer.stop()
        try:
            save_project(
                self._project["id"],
                {
                    "name": self._project.get("name"),
                    "mode": self._project.get("mode"),
                    "template_id": self._project.get("template_id"),
                    "optimization_mode": self._project.get("optimization_mode"),
                    "theme": self._project.get("theme"),
                    "report_settings": self._project.get("report_settings"),
                    "report_meta": self._project.get("report_meta"),
                    "slide_plan": self._project.get("slide_plan"),
                    "references": self._project.get("references"),
                    "free_text": self._project.get("free_text"),
                    "source_pptx": self._project.get("source_pptx"),
                    "glossary": self._project.get("glossary") or {},
                    "do_not_translate": self._project.get("do_not_translate") or [],
                    "creativity_level": self._project.get("creativity_level"),
                    "last_qa": self._project.get("last_qa"),
                    "last_usage": self._project.get("last_usage") or {},
                    "usage_history": self._project.get("usage_history") or [],
                },
            )
            self._sync_projects_list_entry()
        except Exception:
            pass

    def _sync_projects_list_entry(self) -> None:
        """Cập nhật metadata project hiện tại trong danh sách tại chỗ, thay vì
        list_projects() parse lại mọi file JSON sau mỗi autosave. Chỉ emit
        projectsChanged khi thông tin hiển thị thật sự đổi (tránh reset
        model dropdown QML mỗi lần lưu)."""
        pid = str(self._project.get("id") or "")
        plan = self._project.get("slide_plan")
        entry = {
            "id": pid,
            "name": self._project.get("name", "Không tên"),
            "mode": self._project.get("mode", "create_from_text"),
            "template_id": self._project.get("template_id", "production"),
            "optimization_mode": self._project.get("optimization_mode", "balanced"),
            "slides_count": len(plan.get("slides", [])) if isinstance(plan, dict) and isinstance(plan.get("slides"), list) else 0,
            "references_count": len(self._project.get("references") or []),
            "snapshots_count": len(self._project.get("snapshots") or []),
            "created_at": self._project.get("created_at", ""),
            "updated_at": self._project.get("updated_at", ""),
        }
        for i, old in enumerate(self._projects_list):
            if str(old.get("id")) == pid:
                visible_keys = ("name", "mode", "template_id", "optimization_mode",
                                "slides_count", "references_count", "snapshots_count")
                changed = any(old.get(k) != entry.get(k) for k in visible_keys)
                merged = dict(old); merged.update(entry)
                self._projects_list[i] = merged
                if changed:
                    self.projectsChanged.emit()
                return
        self._projects_list.insert(0, entry)
        self.projectsChanged.emit()

    def _schedule_autosave(self) -> None:
        timer = getattr(self, "_autosave_timer", None)
        if timer is not None:
            timer.start()
        else:
            self._autosave()

    def _flush_autosave(self) -> None:
        timer = getattr(self, "_autosave_timer", None)
        if timer is not None and timer.isActive():
            timer.stop()
            self._autosave()

    def _guard_not_running(self, action: str = "thao tác này") -> bool:
        """Chặn đổi project/mode/sửa dữ liệu khi AI đang chạy để kết quả không đè dữ liệu khác."""
        if self._is_running or self._is_stopping:
            msg = f"AI đang chạy — hãy dừng hoặc chờ hoàn tất trước khi {action}."
            self._set_status(msg)
            self.toastEmitted.emit("warn", msg)
            return True
        return False

    def _run_origin_mismatch(self) -> bool:
        return bool(self._run_project_id and self._run_project_id != self._project.get("id"))

    def prepareShutdown(self) -> None:
        """Đóng app giữa chừng: lưu ngay project + slide đang dựng dở, không mất dữ liệu."""
        try:
            timer = getattr(self, "_autosave_timer", None)
            if timer is not None:
                timer.stop()
            self._autosave()
        except Exception:
            pass

    def _recompute_token_estimate(self, immediate: bool = False) -> None:
        # Ước tính token quét toàn bộ references (~200ms với file lớn):
        # debounce 300ms để chuyển menu/gõ chữ không đơ UI thread.
        if not immediate:
            timer = getattr(self, "_token_timer", None)
            if timer is not None:
                timer.start()
                return
        meta = self._project.get("report_meta") or {}
        settings = self._project.get("report_settings") or {}
        refs = self._project.get("references") or []
        free_text = str(self._project.get("free_text") or "")
        slide_count = int(settings.get("target_slide_count") or meta.get("slide_count") or 8)
        opt_mode = str(self._project.get("optimization_mode") or "balanced")

        extra_text = " ".join(
            str(meta.get(k) or "") for k in ("title", "objective", "audience", "edit_instructions")
        )
        ctx_warn = max(4096, int(self._config.context_window * 0.8))
        chunk_rep = build_reference_chunks(
            refs,
            free_text=free_text,
            context_warn_tokens=ctx_warn,
            prefer_compact_kpi=True,
        )
        est = estimate_run_tokens(
            references=refs,
            free_text=free_text,
            extra_prompt_text=extra_text,
            slide_count=slide_count,
            optimization_mode=opt_mode,
            budget=self._budget_cfg,
            context_window=self._config.context_window,
        )
        est["chunk_count"] = chunk_rep.chunk_count
        est["total_chars"] = chunk_rep.total_chars
        est["context_warning"] = chunk_rep.context_warning or ""
        self._token_estimate = est
        self.tokenEstimateChanged.emit()

    # ---------------------- PROPERTIES FOR QML ----------------------

    @Property(str, notify=uiThemeChanged)
    def uiTheme(self) -> str:
        return self._ui_theme

    @Property(str, notify=uiThemeChanged)
    def sansFont(self) -> str:
        return self._ui_sans_font

    @Property(bool, notify=uiThemeChanged)
    def reduceMotion(self) -> bool:
        import os
        return os.environ.get("IRS_REDUCE_MOTION", "").strip() in ("1", "true", "yes")

    @Property(str, notify=uiThemeChanged)
    def monoFont(self) -> str:
        return self._ui_mono_font

    @Property("QVariantList", constant=True)
    def fontFamilies(self) -> list[dict[str, Any]]:
        """Chỉ font cơ bản Windows có sẵn — không nhúng font vào PPTX
        (nhúng gây lỗi 'Cannot be installed' trên máy công ty)."""
        out = [{"id": "", "label": "Theo theme", "source": "theme"}]
        out += [{"id": f, "label": f + " · Windows có sẵn", "source": "windows"}
                for f in WINDOWS_SAFE_FONTS]
        return out

    @Property("QVariantList", constant=True)
    def installedFontFamilies(self) -> list[str]:
        """Font máy đang có (gồm font đóng gói đã nạp) cho canvas live view:
        Qt Canvas từ chối cả chuỗi font nếu family chưa cài, chữ rơi về
        mặc định 10px — QML phải thay bằng font gần nhất đã có."""
        cached = getattr(self, "_installed_font_families", None)
        if cached is None:
            try:
                cached = sorted({f.strip() for f in QFontDatabase.families()
                                 if f and f.strip()})
            except Exception:
                cached = []
            self._installed_font_families = cached
        return cached

    @Slot(str, result=str)
    def previewCanvasFamily(self, font_name: str) -> str:
        """Family canvas live view vẽ được: font thật nếu máy có (Windows
        có đủ font an toàn), thiếu thì ưu tiên Liberation metric-matched trên
        Linux rồi mới tới font đóng gói gần nhất. Qt Canvas từ chối cả chuỗi
        font nếu family chưa cài, chữ rơi về 10px."""
        name = safe_font_name(font_name)
        installed = self.installedFontFamilies
        if name in installed:
            return name
        for alt in {
            "Calibri": ("Inter", "Liberation Sans", "Be Vietnam Pro"),
            "Arial": ("Liberation Sans", "Inter", "Be Vietnam Pro"),
            "Segoe UI": ("Inter", "Liberation Sans", "Be Vietnam Pro"),
            "Tahoma": ("Inter", "Liberation Sans", "Be Vietnam Pro"),
            "Verdana": ("Inter", "Liberation Sans", "Be Vietnam Pro"),
            "Times New Roman": ("Liberation Serif", "Inter", "Be Vietnam Pro"),
            "Consolas": ("Liberation Mono", "JetBrains Mono"),
            "Courier New": ("Liberation Mono", "JetBrains Mono"),
        }.get(name, ("Inter",)):
            if alt in installed:
                return alt
        return "Inter"

    @Slot()
    def resetFontSettings(self) -> None:
        """Khôi phục font/cỡ chữ về mặc định theme (giữ nguyên cài đặt khác)."""
        self.updateReportSettings(json.dumps({
            "font_family": "", "title_font_family": "", "mono_font": "",
            "base_font_size": 0, "slide_font_scale": 1.0}))

    @Slot(str, result=str)
    def resolvePreviewFont(self, font_name: str) -> str:
        """Font preview = đúng font Windows an toàn sẽ ghi vào PPTX."""
        return safe_font_name(font_name)

    def setResolvedFonts(self, sans: str, mono: str) -> None:
        self._ui_sans_font = sans or self._ui_sans_font
        self._ui_mono_font = mono or self._ui_mono_font
        self.uiThemeChanged.emit()

    @Property("QVariantMap", notify=uiThemeChanged)
    def palette(self) -> dict[str, str]:
        return UI_PALETTES.get(self._ui_theme, UI_PALETTES["dark"])

    @Property("QVariantMap", notify=configChanged)
    def appConfig(self) -> dict[str, Any]:
        return self._config.to_public_dict()

    @Property("QVariantList", notify=configChanged)
    def availableModels(self) -> list[str]:
        return list(self._available_models)

    @Property("QVariantList", notify=projectsChanged)
    def projectsList(self) -> list[dict[str, Any]]:
        return list(self._projects_list)

    @Property("QVariantMap", notify=currentProjectChanged)
    def currentProject(self) -> dict[str, Any]:
        return dict(self._project)

    @Property("QVariantMap", notify=currentProjectChanged)
    def projectMeta(self) -> dict[str, Any]:
        """Bản nhẹ cho QML: chỉ report_meta/source_pptx/glossary. Trước đây
        QML đọc studio.currentProject.* ở ~25 binding, mỗi lần currentProjectChanged
        lại chuyển đổi QVariant toàn bộ project (references chứa text trích
        xuất + slide_plan + snapshots, vài MB) — binding storm gây lag."""
        return {
            "id": self._project.get("id", ""),
            "name": self._project.get("name", ""),
            "mode": self._project.get("mode", ""),
            "report_meta": self._project.get("report_meta") or {},
            "source_pptx": self._project.get("source_pptx") or {},
            "glossary": self._project.get("glossary") or {},
            "do_not_translate": self._project.get("do_not_translate") or [],
        }

    @Property(str, notify=currentProjectChanged)
    def currentProjectId(self) -> str:
        return str(self._project.get("id", ""))

    @Property(str, notify=currentProjectChanged)
    def currentProjectName(self) -> str:
        return str(self._project.get("name", ""))

    @Property(str, notify=currentProjectChanged)
    def reportMode(self) -> str:
        m = str(self._project.get("mode", "create_from_text"))
        return "create_from_text" if m == "create" else m

    @Property(str, notify=currentProjectChanged)
    def optimizationMode(self) -> str:
        return str(self._project.get("optimization_mode", "balanced"))

    @Property(str, notify=currentProjectChanged)
    def creativityLevel(self) -> str:
        return str(self._project.get("creativity_level") or self._config.creativity_level or "balanced")

    @Property(str, notify=currentProjectChanged)
    def userPrompt(self) -> str:
        meta = self._project.get("report_meta") or {}
        return str(meta.get("user_prompt") or meta.get("edit_instructions") or "")

    @Property("QVariantList", constant=True)
    def supportedLanguages(self) -> list[dict[str, str]]:
        return list(SUPPORTED_LANGUAGES)

    @Property("QVariantList", constant=True)
    def sourceRolesList(self) -> list[dict[str, str]]:
        return [{"id": k, "label": v} for k, v in SOURCE_ROLES.items()]

    @Property("QVariantList", constant=True)
    def referenceFileFilters(self) -> list[str]:
        return build_reference_file_filters()

    @Property("QVariantList", constant=True)
    def pptxOrZipFileFilters(self) -> list[str]:
        return build_pptx_or_zip_file_filters()

    @Property("QVariantList", constant=True)
    def styleRefFileFilters(self) -> list[str]:
        return build_style_ref_file_filters()

    @Property(str, constant=True)
    def corporateZipHint(self) -> str:
        return CORPORATE_ZIP_HINT

    @Property("QVariantMap", notify=currentProjectChanged)
    def modeMeta(self) -> dict[str, Any]:
        return dict(MODE_SPECS.get(self.reportMode, MODE_SPECS["create_from_text"]))

    @Property("QVariantMap", notify=currentProjectChanged)
    def modeValidation(self) -> dict[str, Any]:
        return self.validateCurrentMode()

    @Slot(str, result=str)
    def getModeRoleLabel(self, role: str) -> str:
        return get_mode_role_label(role, mode=self.reportMode)

    @Slot(str, str, result=str)
    def getModeRoleLabelForMode(self, role: str, mode: str) -> str:
        return get_mode_role_label(role, mode=mode or self.reportMode)

    @Slot(result="QVariantMap")
    def validateCurrentMode(self) -> dict[str, Any]:
        """Kiểm tra điều kiện đầu vào riêng cho từng chế độ và trả thông báo tiếng Việt rõ ràng nếu thiếu."""
        mode = self.reportMode
        meta = self._project.get("report_meta") or {}
        refs = list(self._project.get("references") or [])
        src_pptx = self._project.get("source_pptx")
        has_pptx, pptx_err, pptx_name = check_source_pptx_status(src_pptx)

        factual_refs = [
            r for r in refs if isinstance(r, dict) and r.get("enabled", True) is not False and r.get("role") != "style_reference"
        ]
        enabled_refs = [r for r in refs if isinstance(r, dict) and r.get("enabled", True) is not False]
        missing: list[str] = []

        if mode == "edit_pptx":
            if not has_pptx:
                missing.append(pptx_err or "Chưa nạp file PPTX gốc (hoặc file .zip chứa 1 PPTX).")
            else:
                total_slides = self.slideCount
                sel = list(meta.get("selected_slide_indices") or [])
                scope_expr = str(meta.get("slide_scope_expr") or "").strip()
                resolved_scope = parse_slide_scope(scope_expr, total_slides) if (scope_expr and total_slides > 0) else []
                if total_slides > 0 and not sel and not resolved_scope:
                    missing.append("Chưa chọn ít nhất 1 slide đích cần sửa (hoặc nhập phạm vi slide như 1,3-5 / all).")
            ready_summary = (
                f"Sẵn sàng sửa '{pptx_name}' ({len(meta.get('selected_slide_indices') or [])} slide đích)"
                if not missing
                else missing[0]
            )
        elif mode == "create_from_files":
            if not factual_refs:
                missing.append(
                    "Chế độ Tạo từ file bắt buộc ít nhất 1 nguồn dữ kiện đang bật (Excel, CSV, Word, PDF, PPTX, code hoặc .zip)."
                )
            ready_summary = (
                f"Sẵn sàng dựng báo cáo từ {len(factual_refs)} nguồn dữ kiện có trích dẫn [Nguồn: tên]"
                if not missing
                else missing[0]
            )
        elif mode == "create_video":
            has_brief = any(str(x or "").strip() for x in (
                meta.get("objective"), meta.get("title"), meta.get("user_prompt"),
                self._project.get("free_text"))) or bool(enabled_refs)
            if not has_brief:
                missing.append("Chưa mô tả video (tham chiếu không bắt buộc).")
            ready_summary = (f"Sẵn sàng tạo video 30s · {len(enabled_refs)} tham chiếu"
                             if not missing else missing[0])
        elif mode == "translate_pptx":
            if not has_pptx:
                missing.append(pptx_err or "Chưa nạp file PPTX gốc (hoặc file .zip chứa 1 PPTX) để dịch.")
            tgt = str(meta.get("translate_target_lang") or "").strip()
            if not tgt:
                missing.append("Chưa chọn ngôn ngữ đích (VD: en, vi, ja, zh).")
            ready_summary = (
                f"Sẵn sàng dịch '{pptx_name}' → {str(meta.get('translate_target_lang') or 'en').upper()}"
                if not missing
                else missing[0]
            )
        else:
            # create_from_text: KHÔNG bắt buộc file; cần có mục tiêu/tiêu đề/mô tả
            has_brief = any(
                str(x or "").strip()
                for x in (
                    meta.get("objective"),
                    meta.get("title"),
                    meta.get("user_prompt"),
                    self._project.get("free_text"),
                )
            )
            if not has_brief:
                missing.append("Chưa nhập Mục tiêu / Chủ đề báo cáo hoặc mô tả yêu cầu (không cần nạp file).")
            ready_summary = (
                f"Sẵn sàng tạo từ mô tả ({int((self._project.get('report_settings') or {}).get('target_slide_count') or meta.get('slide_count') or 8)} slide · {len(enabled_refs)} tham chiếu phụ · gắn thẻ [GIẢ ĐỊNH])"
                if not missing
                else missing[0]
            )

        return {
            "mode": mode,
            "valid": len(missing) == 0,
            "missing": missing,
            "message": " ".join(missing),
            "ready_summary": ready_summary,
            "has_pptx": has_pptx,
            "pptx_name": pptx_name,
            "factual_sources_count": len(factual_refs),
            "enabled_sources_count": len(enabled_refs),
        }

    @Property("QVariantList", notify=skillsChanged)
    def skillsList(self) -> list[dict[str, Any]]:
        """Progressive disclosure: chỉ nạp metadata skill (name + description + token)."""
        return list_skills_metadata()

    @Property("QVariantList", notify=skillsChanged)
    def skillSlots(self) -> list[dict[str, Any]]:
        """5 khe chọn kỹ năng gọn theo loại slide / chức năng trong UI."""
        return list_skill_slots_with_selection(self._config.skill_assignments)

    @Property("QVariantMap", notify=skillsChanged)
    def skillAssignments(self) -> dict[str, str]:
        merged = dict(DEFAULT_SKILL_ASSIGNMENTS)
        merged.update(self._config.skill_assignments or {})
        return merged

    @Property(int, notify=skillsChanged)
    def enabledSkillsCount(self) -> int:
        return sum(1 for sk in list_skills_metadata() if sk.get("enabled", True))

    @Property("QVariantList", notify=promptPresetsChanged)
    def promptPresetsList(self) -> list[dict[str, Any]]:
        return list_prompt_presets()

    @Property("QVariantMap", notify=styleRefChanged)
    def extractedStyle(self) -> dict[str, Any]:
        return dict(self._extracted_style_result)

    @Property(bool, notify=styleRefChanged)
    def isAnalyzingStyle(self) -> bool:
        return self._is_analyzing_style

    @Property("QVariantList", constant=True)
    def themePreviewSlides(self) -> list[dict[str, Any]]:
        return list(self._theme_preview_slides)

    @Property("QVariantMap", notify=liveDataChanged)
    def diffDecisions(self) -> dict[str, str]:
        return {str(k): v for k, v in self._diff_decisions.items()}

    @Property(str, notify=currentProjectChanged)
    def templateId(self) -> str:
        return str(self._project.get("template_id", "production"))

    @Property("QVariantMap", notify=settingsChanged)
    def reportSettings(self) -> dict[str, Any]:
        cfg = ReportSettings.from_dict(self._project.get("report_settings"))
        data = cfg.to_dict()
        slide_w, slide_h = cfg.get_slide_dimensions_inches()
        data["slide_width_inches"] = slide_w
        data["slide_height_inches"] = slide_h
        data["slide_aspect_ratio"] = slide_w / slide_h if slide_h else 16.0 / 9.0
        return data

    @Property("QVariantMap", notify=settingsChanged)
    def activeSlideTheme(self) -> dict[str, Any]:
        plan_theme = (self._project.get("slide_plan") or {}).get("theme") or self._project.get("theme")
        return apply_settings_to_theme(resolve_theme(plan_theme), self._project.get("report_settings"))

    @Property("QVariantList", notify=presetsChanged)
    def presetsList(self) -> list[dict[str, Any]]:
        return list_presets()

    @Property("QVariantList", notify=settingsChanged)
    def themesList(self) -> list[dict[str, Any]]:
        return list_all_themes()

    @Property("QVariantList", notify=settingsChanged)
    def builtinThemesList(self) -> list[dict[str, Any]]:
        return [t for t in list_all_themes() if not t.get("custom")]

    @Property("QVariantList", notify=settingsChanged)
    def customThemesList(self) -> list[dict[str, Any]]:
        return list_custom_themes()

    @Property("QVariantList", constant=True)
    def layoutsList(self) -> list[dict[str, str]]:
        return list_layouts()

    @Property("QVariantList", constant=True)
    def archetypesList(self) -> list[dict[str, Any]]:
        return [
            {
                "id": arch_id,
                "layout": spec["layout"],
                "label": spec["label"],
                "variants": list(spec["variants"]),
                "default_variant": spec["default_variant"],
            }
            for arch_id, spec in ARCHETYPE_MAP.items()
        ]

    @Property("QVariantList", constant=True)
    def templatesList(self) -> list[dict[str, Any]]:
        return list_templates()

    @Property("QVariantList", constant=True)
    def slideSizesList(self) -> list[dict[str, Any]]:
        return [{"id": k, "label": v["label"]} for k, v in SLIDE_SIZE_PRESETS.items()]

    def _raw_slides(self) -> list[Any]:
        plan = self._project.get("slide_plan")
        if isinstance(plan, dict) and isinstance(plan.get("slides"), list):
            return plan["slides"]
        return []

    @Property(int, notify=slidesChanged)
    def slideCount(self) -> int:
        """Số slide nhẹ cho QML — không biên dịch scene (chống đơ khi chuyển trang)."""
        return len(self._raw_slides())

    def _scene_for(self, slide: dict[str, Any], index: int, total: int,
                   theme: dict[str, Any], slide_w: float, slide_h: float, logo: str) -> Any:
        """Cache scene theo nội dung slide + theme + khổ: chuyển trang không biên dịch lại toàn bộ."""
        import hashlib
        key_src = json.dumps([slide, theme, slide_w, slide_h, logo, index, total],
                             ensure_ascii=False, sort_keys=True, default=str)
        key = hashlib.sha256(key_src.encode("utf-8")).hexdigest()
        if key not in self._scene_cache:
            if len(self._scene_cache) > 400:
                self._scene_cache.clear()
            self._scene_cache[key] = compile_scene(
                slide, theme, number=index + 1, total=total,
                slide_w_in=slide_w, slide_h_in=slide_h, logo_path=logo)
        return self._scene_cache[key]

    @Property("QVariantList", notify=slidesChanged)
    def slidesList(self) -> list[dict[str, Any]]:
        raw = self._raw_slides()
        if not raw:
            return []
        slides = [dict(s) if isinstance(s, dict) else s for s in raw]
        theme = self.activeSlideTheme
        slide_w, slide_h = ReportSettings.from_dict(
            self._project.get("report_settings")).get_slide_dimensions_inches()
        logo = str((self._project.get('report_settings') or {}).get('logo_path') or '')
        for i, s in enumerate(slides):
            if isinstance(s, dict):
                scene = self._scene_for(s, i, len(slides), theme, slide_w, slide_h, logo)
                if scene is not None:
                    s["scene"] = scene
                    s["scene_revision"] = self._scene_revision
        return slides

    @Property("QVariantList", notify=slidesChanged)
    def slidesMetaList(self) -> list[dict[str, Any]]:
        """Tiêu đề/layout cho filmstrip — không biên dịch scene (chống đơ).
        Đang dựng realtime: thêm ô chờ cho slide chưa tới để filmstrip lớn dần."""
        meta = [
            {"title": str(s.get("title") or f"Slide {i + 1}"),
             "layout": str(s.get("layout") or "agenda"), "pending": False}
            if isinstance(s, dict) and s else
            {"title": f"Slide {i + 1}", "layout": "agenda", "pending": True}
            for i, s in enumerate(self._raw_slides())
        ]
        if self._is_running and self._live_expected_total > len(meta):
            for i in range(len(meta), self._live_expected_total):
                meta.append({"title": f"Slide {i + 1} · đang chờ AI",
                             "layout": "pending", "pending": True})
        return meta

    @Property(int, notify=selectedSlideChanged)
    def selectedSlideIndex(self) -> int:
        return self._selected_slide_index

    @Property("QVariantMap", notify=selectedSlideChanged)
    def selectedSlide(self) -> dict[str, Any]:
        raw = self._raw_slides()
        i = self._selected_slide_index
        if 0 <= i < len(raw) and isinstance(raw[i], dict):
            slide = dict(raw[i])
            theme = self.activeSlideTheme
            slide_w, slide_h = ReportSettings.from_dict(
                self._project.get("report_settings")).get_slide_dimensions_inches()
            logo = str((self._project.get('report_settings') or {}).get('logo_path') or '')
            scene = self._scene_for(slide, i, len(raw), theme, slide_w, slide_h, logo)
            if scene is not None:
                slide["scene"] = scene
                slide["scene_revision"] = self._scene_revision
            return slide
        return {}

    @Property(str, notify=selectedSlideChanged)
    def selectedSlideJson(self) -> str:
        return json.dumps(self.selectedSlide, ensure_ascii=False, indent=2)

    @Property("QVariantList", notify=referencesChanged)
    def referencesList(self) -> list[dict[str, Any]]:
        # Chỉ metadata cho QML: bỏ content/text/tables nặng (text trích xuất
        # có thể hàng trăm KB/file) khỏi chuyển đổi QVariant mỗi binding.
        heavy = {"content", "text", "extracted_text", "tables", "preview", "data", "base64"}
        return [
            {k: v for k, v in r.items() if k not in heavy} if isinstance(r, dict) else r
            for r in (self._project.get("references") or [])
        ]

    @Property(str, notify=referencesChanged)
    def freeText(self) -> str:
        return str(self._project.get("free_text") or "")

    @Property("QVariantMap", notify=tokenEstimateChanged)
    def tokenEstimate(self) -> dict[str, Any]:
        return dict(self._token_estimate)

    @Property("QVariantMap", notify=budgetChanged)
    def budgetConfig(self) -> dict[str, Any]:
        return self._budget_cfg.to_dict()

    @Property(bool, notify=undoRedoChanged)
    def canUndo(self) -> bool:
        return len(self._undo_stack) > 0

    @Property(bool, notify=undoRedoChanged)
    def canRedo(self) -> bool:
        return len(self._redo_stack) > 0

    @Property(str, notify=currentProjectChanged)
    def glossaryText(self) -> str:
        merged: dict[str, Any] = {}
        try:
            app_g, _ = self._load_app_glossary_cached()
            merged.update(app_g or {})
        except Exception:
            pass
        merged.update(self._project.get("glossary") or {})
        return "\n".join(f"{k} = {v}" for k, v in merged.items())

    @Property(str, notify=currentProjectChanged)
    def doNotTranslateText(self) -> str:
        items: list[str] = []
        try:
            _, app_dnt = self._load_app_glossary_cached()
            items.extend(app_dnt or [])
        except Exception:
            pass
        items.extend(self._project.get("do_not_translate") or [])
        return "\n".join(dict.fromkeys(str(x) for x in items if str(x).strip()))

    def _load_app_glossary_cached(self) -> tuple[dict[str, str], list[str]]:
        # load_app_glossary mở SQLite mỗi lần; glossaryText/doNotTranslateText
        # là binding QML nên cache, chỉ nạp lại sau khi lưu glossary.
        if self._app_glossary_cache is None:
            self._app_glossary_cache = load_app_glossary()
        return self._app_glossary_cache

    @Property(bool, notify=runStateChanged)
    def isRunning(self) -> bool:
        return self._is_running

    @Property(bool, notify=runStateChanged)
    def isStopping(self) -> bool:
        return self._is_stopping

    @Property(str, notify=runStateChanged)
    def currentStep(self) -> str:
        return self._current_step

    @Property(int, notify=runStateChanged)
    def currentProcessingSlide(self) -> int:
        return self._current_processing_slide

    @Property(str, notify=runStateChanged)
    def liveStageState(self) -> str:
        return self._live_stage_state

    @Property(str, notify=runStateChanged)
    def liveStepLabel(self) -> str:
        return self._live_step_label

    @Property(str, notify=runStateChanged)
    def liveSlideSummary(self) -> str:
        return self._live_slide_summary

    @Property(str, notify=runStateChanged)
    def liveActiveSkill(self) -> str:
        return self._live_active_skill

    @Property("QVariantMap", notify=liveDataChanged)
    def livePartial(self) -> dict[str, Any]:
        return dict(self._live_partial)

    @Property("QVariantList", notify=liveDataChanged)
    def liveChangedBlocks(self) -> list[str]:
        return list(self._live_changed_blocks)

    @Property("QVariantList", notify=liveDataChanged)
    def liveDraftTitles(self) -> list[str]:
        return list(self._live_draft_titles)

    @Property(str, notify=liveDataChanged)
    def liveStagePreview(self) -> str:
        return self._live_stage_preview

    @Property("QVariantList", notify=liveDataChanged)
    def liveLogs(self) -> list[dict[str, str]]:
        return list(self._live_logs)

    @Property("QVariantList", notify=liveDataChanged)
    def liveDiff(self) -> list[dict[str, Any]]:
        return list(self._live_diff)

    @Property("QVariantMap", notify=liveDataChanged)
    def liveUsage(self) -> dict[str, Any]:
        return dict(self._live_usage)

    @Property("QVariantMap", notify=liveDataChanged)
    def qaReport(self) -> dict[str, Any]:
        return dict(self._qa_report)

    @Property(str, notify=liveDataChanged)
    def outlineDraft(self) -> str:
        return self._outline_draft

    @Property(bool, notify=liveDataChanged)
    def awaitingOutlineApproval(self) -> bool:
        return self._awaiting_outline_approval

    @Property("QVariantList", notify=snapshotsChanged)
    def snapshotsList(self) -> list[dict[str, Any]]:
        return list_snapshots(self._project["id"])

    @Property("QVariantList", notify=liveDataChanged)
    def usageHistory(self) -> list[dict[str, Any]]:
        return list(self._project.get("usage_history") or [])

    @Property(str, notify=statusChanged)
    def statusMessage(self) -> str:
        return self._status_message

    @Property(str, notify=statusChanged)
    def connectionStatus(self) -> str:
        return self._connection_status

    @Property(str, notify=statusChanged)
    def lastExportInfo(self) -> str:
        return self._last_export_info

    @Property("QVariantList", constant=True)
    def apiProviderPresets(self) -> list[dict[str, str]]:
        return [dict(p) for p in API_PROVIDER_PRESETS]

    @Property(str, constant=True)
    def privacyNotice(self) -> str:
        return PRIVACY_NOTICE

    @Property(str, notify=statusChanged)
    def apiDiagnostic(self) -> str:
        return self._last_api_diagnostic

    @Property("QVariantMap", notify=statusChanged)
    def apiLastError(self) -> dict[str, Any]:
        return dict(self._last_api_error)

    @Property(bool, notify=statusChanged)
    def isApiBusy(self) -> bool:
        return self._api_busy

    # ---------------------- PROPERTIES: NHẬT KÝ AI & CHAT AI ----------------------

    @Property("QVariantList", notify=aiLogChanged)
    def aiLogEntries(self) -> list[dict[str, Any]]:
        if not self._ai_log_filter or self._ai_log_filter == "all":
            return list(self._ai_log_entries)
        return [e for e in self._ai_log_entries if e.get("feature") == self._ai_log_filter]

    @Property(int, notify=aiLogChanged)
    def aiLogTotalCount(self) -> int:
        return len(self._ai_log_entries)

    @Property(str, notify=aiLogChanged)
    def aiLogFilter(self) -> str:
        return self._ai_log_filter

    @Property("QVariantList", constant=True)
    def aiLogFeatures(self) -> list[dict[str, str]]:
        return [{"id": "all", "label": "Tất cả"}] + [
            {"id": k, "label": v} for k, v in FEATURE_LABELS.items()
        ]

    @Property("QVariantMap", notify=aiLogChanged)
    def aiLogStats(self) -> dict[str, Any]:
        return get_ai_logger().get_stats()

    @Property(bool, notify=runStateChanged)
    def isAnyAiRunning(self) -> bool:
        return bool(
            self._is_running
            or self._is_chat_streaming
            or self._api_busy
            or self._is_analyzing_style
        )

    @Property(str, notify=runStateChanged)
    def activeAiFeatureLabel(self) -> str:
        return self._active_ai_feature

    @Property(str, notify=runStateChanged)
    def activeAiStepLabel(self) -> str:
        return self._active_ai_step

    @Property("QVariantList", notify=chatChanged)
    def chatMessages(self) -> list[dict[str, Any]]:
        return list(self._chat_messages)

    @Property(bool, notify=chatChanged)
    def isChatStreaming(self) -> bool:
        return self._is_chat_streaming

    @Property(bool, notify=chatChanged)
    def isChatStopping(self) -> bool:
        return self._is_chat_stopping

    @Property(str, notify=configChanged)
    def chatEndpointSummary(self) -> str:
        return scrub_url(
            self._config.base_url,
            self._config.api_key,
            proxy_url=self._config.proxy_url,
            extra_headers=self._config.extra_headers,
        )

    # ---------------------- SLOTS: THEME & CONFIG ----------------------

    @Slot(str)
    def setUiTheme(self, theme: str) -> None:
        norm = "light" if str(theme).lower() == "light" else "dark"
        if norm != self._ui_theme:
            self._ui_theme = norm
            self._config = save_config(ui_theme=norm)
            self.uiThemeChanged.emit()
            self.configChanged.emit()

    @Slot()
    def toggleUiTheme(self) -> None:
        self.setUiTheme("light" if self._ui_theme == "dark" else "dark")

    @Slot("QVariant", result=str)
    def normalizeLocalFilePath(self, raw_url: Any) -> str:
        """Chuyển QUrl/file URL từ QML FileDialog về đường dẫn hệ thống sạch (QML truyền thẳng QUrl, không String())."""
        return _url_to_local_path(raw_url)

    def _resolve_live_api_inputs(
        self,
        base_url: str = "",
        api_key: str = "",
        model: str = "",
        *,
        cheap_model: Optional[str] = None,
        proxy_mode: Optional[str] = None,
        proxy_url: Optional[str] = None,
        no_proxy: Optional[str] = None,
        ca_bundle_path: Optional[str] = None,
        verify_ssl: Optional[bool] = None,
        extra_headers_json: Optional[str] = None,
        context_window: Optional[Any] = None,
        reasoning_effort: Optional[str] = None,
    ) -> tuple[OpenAICompatibleClient, dict[str, Any]]:
        """Tạo client từ giá trị người dùng đang gõ trên UI (fallback về cấu hình đã lưu khi trống/mask)."""
        raw_base = (base_url or "").strip() or self._config.base_url
        trimmed_key = (api_key or "").strip()
        if not trimmed_key or trimmed_key.startswith("••••"):
            effective_key = self._config.api_key
            save_key: Optional[str] = None
        else:
            effective_key = trimmed_key
            save_key = trimmed_key

        raw_model = (model or "").strip()
        eff_proxy_mode = (
            str(proxy_mode).strip().lower()
            if proxy_mode is not None and str(proxy_mode).strip()
            else self._config.proxy_mode
        )

        if proxy_url is None:
            eff_proxy_url = self._config.proxy_url
            save_proxy_url: Optional[str] = None
        else:
            trimmed_proxy = str(proxy_url).strip()
            if (
                trimmed_proxy
                and "••••" in trimmed_proxy
                and self._config.proxy_url
                and trimmed_proxy == mask_proxy_url(self._config.proxy_url)
            ):
                eff_proxy_url = self._config.proxy_url
                save_proxy_url = None
            else:
                eff_proxy_url = trimmed_proxy
                save_proxy_url = trimmed_proxy

        eff_no_proxy = self._config.no_proxy if no_proxy is None else str(no_proxy).strip()
        eff_ca_bundle = (
            self._config.ca_bundle_path
            if ca_bundle_path is None
            else _url_to_local_path(str(ca_bundle_path)).strip()
        )
        eff_verify_ssl = self._config.verify_ssl if verify_ssl is None else bool(verify_ssl)

        if extra_headers_json is None:
            eff_extra_headers = dict(self._config.extra_headers)
            save_extra_headers: Optional[dict[str, str]] = None
        else:
            trimmed_hdrs = str(extra_headers_json).strip()
            if not trimmed_hdrs:
                eff_extra_headers = dict(self._config.extra_headers)
                save_extra_headers = None
            else:
                try:
                    eff_extra_headers = validate_extra_headers(trimmed_hdrs)
                except ValueError as exc:
                    raise AIClientError(
                        code="INVALID_EXTRA_HEADERS",
                        message=str(exc),
                        hint='Nhập JSON object hợp lệ (vd {"X-Api-Version":"2024-10"}), cấm Authorization/Host/Content-Length.',
                    ) from exc
                save_extra_headers = dict(eff_extra_headers)

        if context_window is None or str(context_window).strip() == "":
            eff_context_window = self._config.context_window
            save_context_window: Optional[int] = None
        else:
            try:
                eff_context_window = max(MIN_CONTEXT_WINDOW, min(MAX_CONTEXT_WINDOW, int(context_window)))
            except (TypeError, ValueError):
                eff_context_window = self._config.context_window
            save_context_window = eff_context_window

        if reasoning_effort is None or not str(reasoning_effort).strip():
            eff_reasoning_effort = self._config.reasoning_effort
            save_reasoning_effort: Optional[str] = None
        else:
            re_clean = str(reasoning_effort).strip().lower()
            eff_reasoning_effort = re_clean if re_clean in VALID_REASONING_EFFORTS else self._config.reasoning_effort
            save_reasoning_effort = eff_reasoning_effort

        client = OpenAICompatibleClient(
            base_url=raw_base,
            api_key=effective_key,
            timeout_seconds=self._config.timeout_seconds,
            calibration_factor=self._budget_cfg.calibration_factor,
            transport=self._mock_transport,
            proxy_mode=eff_proxy_mode,
            proxy_url=eff_proxy_url,
            no_proxy=eff_no_proxy,
            ca_bundle_path=eff_ca_bundle,
            verify_ssl=eff_verify_ssl,
            extra_headers=eff_extra_headers,
            context_window=eff_context_window,
            reasoning_effort=eff_reasoning_effort,
        )
        pending: dict[str, Any] = {
            "base_url": client.base_url,
            "api_key": save_key,
            "model": raw_model,
            "cheap_model": cheap_model if cheap_model is not None else None,
            "context_window": save_context_window,
            "reasoning_effort": save_reasoning_effort,
            "proxy_mode": eff_proxy_mode,
            "proxy_url": save_proxy_url,
            "effective_proxy_url": eff_proxy_url,
            "no_proxy": eff_no_proxy if no_proxy is not None else None,
            "ca_bundle_path": eff_ca_bundle if ca_bundle_path is not None else None,
            "verify_ssl": eff_verify_ssl if verify_ssl is not None else None,
            "extra_headers": save_extra_headers,
            "effective_extra_headers": eff_extra_headers,
        }
        return client, pending

    @Slot(str)
    def saveFullApiConfig(self, payload_json: str) -> None:
        """Lưu toàn bộ cấu hình API gồm endpoint, key, model, proxy, CA nội bộ, SSL và header phụ."""
        try:
            raw = json.loads(payload_json or "{}")
            if not isinstance(raw, dict):
                raise ValueError("Payload cấu hình API không hợp lệ.")
        except Exception as exc:
            self.toastEmitted.emit("error", f"Lỗi đọc cấu hình API: {exc}")
            return

        try:
            cleaned_base = str(raw.get("base_url") or "").strip()
            if cleaned_base:
                cleaned_base = normalize_base_url(cleaned_base)

            proxy_mode = str(raw.get("proxy_mode") or self._config.proxy_mode).strip().lower()
            proxy_url_raw = raw.get("proxy_url")
            proxy_url_str = "" if proxy_url_raw is None else str(proxy_url_raw).strip()
            # Kiểm định proxy URL ngay khi chọn chế độ thủ công
            if proxy_mode == "manual":
                check_proxy = proxy_url_str
                if (
                    check_proxy
                    and "••••" in check_proxy
                    and self._config.proxy_url
                    and check_proxy == mask_proxy_url(self._config.proxy_url)
                ):
                    check_proxy = self._config.proxy_url
                normalize_proxy_url(check_proxy)

            ca_path_raw = raw.get("ca_bundle_path")
            ca_path_clean = (
                None if ca_path_raw is None else _url_to_local_path(str(ca_path_raw)).strip()
            )
            verify_ssl_val = (
                self._config.verify_ssl
                if raw.get("verify_ssl") is None
                else bool(raw.get("verify_ssl"))
            )
            if verify_ssl_val and ca_path_clean:
                resolve_ssl_verify(ca_bundle_path=ca_path_clean, verify_ssl=True)

            extra_hdrs_raw = raw.get("extra_headers_json")
            parsed_extra: Optional[dict[str, str]] = None
            if extra_hdrs_raw is not None:
                trimmed_h = str(extra_hdrs_raw).strip()
                if trimmed_h:
                    try:
                        parsed_extra = validate_extra_headers(trimmed_h)
                    except ValueError as exc:
                        raise AIClientError(
                            code="INVALID_EXTRA_HEADERS",
                            message=str(exc),
                            hint='Nhập JSON object hợp lệ (vd {"X-Api-Version":"2024-10"}), cấm Authorization/Host/Content-Length.',
                        ) from exc

            self._config = save_config(
                base_url=cleaned_base or None,
                api_key=raw.get("api_key"),
                model=raw.get("model"),
                cheap_model=raw.get("cheap_model"),
                temperature=raw.get("temperature"),
                max_tokens=raw.get("max_tokens"),
                context_window=raw.get("context_window"),
                reasoning_effort=raw.get("reasoning_effort"),
                proxy_mode=proxy_mode,
                proxy_url=proxy_url_raw if proxy_url_raw is not None else None,
                no_proxy=raw.get("no_proxy"),
                ca_bundle_path=ca_path_clean,
                verify_ssl=verify_ssl_val,
                extra_headers=parsed_extra,
            )
        except AIClientError as err:
            self._on_api_action_failed("save_config", json.dumps(err.to_dict(), ensure_ascii=False))
            return
        except Exception as exc:
            err = AIClientError(code="CONFIG_ERROR", message=str(exc))
            self._on_api_action_failed("save_config", json.dumps(err.to_dict(), ensure_ascii=False))
            return

        self._last_api_error = {}
        self._last_api_diagnostic = ""
        if raw.get("max_tokens") is not None:
            self._budget_cfg.max_output_tokens = self._config.max_tokens
            self.budgetChanged.emit()
        if self._config.model and self._config.model not in self._available_models:
            self._available_models.insert(0, self._config.model)
        self.configChanged.emit()
        self._recompute_token_estimate()
        self._set_status("Đã lưu cấu hình API, Context Window, Reasoning Effort, Proxy, CA/SSL và Header phụ ngoài repo (chmod 600).")
        self.toastEmitted.emit("ok", "Đã lưu cấu hình API & mạng cục bộ.")

    @Slot()
    def clearExtraHeaders(self) -> None:
        self._config = save_config(clear_extra_headers=True)
        self.configChanged.emit()
        self._set_status("Đã xóa toàn bộ header phụ đã lưu.")
        self.toastEmitted.emit("info", "Đã xóa header phụ đã lưu.")

    @Slot(str)
    def testApiConnectionWithConfig(self, payload_json: str) -> None:
        if self._api_worker and self._api_worker.isRunning():
            return
        self._start_api_action_from_json("test_connection", payload_json)

    @Slot(str)
    def fetchModelsWithConfig(self, payload_json: str) -> None:
        if self._api_worker and self._api_worker.isRunning():
            return
        self._start_api_action_from_json("list_models", payload_json)

    def _start_api_action_from_json(self, action: str, payload_json: str) -> None:
        try:
            raw = json.loads(payload_json or "{}")
            if not isinstance(raw, dict):
                raise ValueError("Payload API không hợp lệ.")
            client, pending = self._resolve_live_api_inputs(
                str(raw.get("base_url") or ""),
                str(raw.get("api_key") or ""),
                str(raw.get("model") or ""),
                cheap_model=raw.get("cheap_model"),
                proxy_mode=raw.get("proxy_mode"),
                proxy_url=raw.get("proxy_url"),
                no_proxy=raw.get("no_proxy"),
                ca_bundle_path=raw.get("ca_bundle_path"),
                verify_ssl=raw.get("verify_ssl"),
                extra_headers_json=raw.get("extra_headers_json"),
                context_window=raw.get("context_window"),
                reasoning_effort=raw.get("reasoning_effort"),
            )
        except AIClientError as err:
            self._on_api_action_failed(action, json.dumps(err.to_dict(), ensure_ascii=False))
            return
        except Exception as exc:
            err = AIClientError(code="API_CONFIG_ERROR", message=str(exc))
            self._on_api_action_failed(action, json.dumps(err.to_dict(), ensure_ascii=False))
            return

        self._last_api_error = {}
        self._last_api_diagnostic = ""
        self._pending_api_save = pending
        self._api_busy = True
        target_model = pending.get("model") or self._config.model or DEFAULT_MODEL
        self._set_active_ai(
            "Kết nối",
            "Kiểm tra kết nối API (/models / chat ping)" if action == "test_connection" else "Tải danh sách model (/models)",
        )
        if action == "test_connection":
            self._connection_status = "Đang kiểm tra..."
            self.statusChanged.emit()
        else:
            self._connection_status = "Đang tải danh sách model..."
            self._set_status("Đang tải danh sách model từ /models (tự fallback chat ping nếu /models bị chặn)...")
        self._api_worker = ApiActionWorker(action, client, target_model, self)
        self._api_worker.finishedOk.connect(self._on_api_action_ok)
        self._api_worker.failed.connect(self._on_api_action_failed)
        self._api_worker.start()

    @Slot(str, str, str, float, int)
    def saveApiConfig(
        self,
        base_url: str,
        api_key: str,
        model: str,
        temperature: float,
        max_tokens: int,
    ) -> None:
        cleaned_base = (base_url or "").strip()
        if cleaned_base:
            try:
                cleaned_base = normalize_base_url(cleaned_base)
            except AIClientError as err:
                self._on_api_action_failed("save_config", json.dumps(err.to_dict(), ensure_ascii=False))
                return
        self._config = save_config(
            base_url=cleaned_base,
            api_key=api_key,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        self._last_api_error = {}
        self._last_api_diagnostic = ""
        if self._config.model and self._config.model not in self._available_models:
            self._available_models.insert(0, self._config.model)
        self.configChanged.emit()
        self._set_status("Đã lưu cấu hình API an toàn ngoài repo (chmod 600).")
        self.toastEmitted.emit("ok", "Đã lưu cấu hình API cục bộ.")

    @Slot()
    def clearApiKey(self) -> None:
        self._config = save_config(clear_api_key=True)
        self.configChanged.emit()
        self._set_status("Đã xóa API key khỏi file cấu hình cục bộ.")
        self.toastEmitted.emit("info", "Đã xóa API key đã lưu.")

    @Slot(str)
    def saveBudgetConfig(self, budget_json: str) -> None:
        try:
            raw = json.loads(budget_json)
            merged = self._budget_cfg.to_dict()
            if isinstance(raw, dict):
                merged.update(raw)
            self._budget_cfg = BudgetConfig.from_dict(merged)
            self._config = save_config(
                max_tokens=self._budget_cfg.max_output_tokens,
                budget=self._budget_cfg.to_dict(),
            )
            self.budgetChanged.emit()
            self.configChanged.emit()
            self._recompute_token_estimate()
            self._set_status(
                f"Đã lưu cấu hình Token (Đầu ra/lượt: {self._budget_cfg.max_output_tokens:,} · "
                f"Ngân sách tổng: {self._budget_cfg.total_budget_tokens:,})."
            )
            self.toastEmitted.emit("ok", "Đã lưu giới hạn Token & Ngân sách tổng.")
        except Exception as exc:
            self.toastEmitted.emit("error", f"Lỗi lưu ngân sách: {exc}")

    @Slot()
    @Slot(str, str, str)
    def testApiConnection(self, base_url: str = "", api_key: str = "", model: str = "") -> None:
        if self._api_worker and self._api_worker.isRunning():
            return
        try:
            client, pending = self._resolve_live_api_inputs(base_url, api_key, model)
        except AIClientError as err:
            self._on_api_action_failed("test_connection", json.dumps(err.to_dict(), ensure_ascii=False))
            return

        self._last_api_error = {}
        self._last_api_diagnostic = ""
        self._pending_api_save = pending
        self._api_busy = True
        self._set_active_ai("Kết nối", "Kiểm tra kết nối API")
        self._connection_status = "Đang kiểm tra..."
        self.statusChanged.emit()
        self._api_worker = ApiActionWorker(
            "test_connection",
            client,
            pending.get("model") or self._config.model,
            self,
        )
        self._api_worker.finishedOk.connect(self._on_api_action_ok)
        self._api_worker.failed.connect(self._on_api_action_failed)
        self._api_worker.start()

    @Slot()
    @Slot(str, str, str)
    def fetchModels(self, base_url: str = "", api_key: str = "", model: str = "") -> None:
        if self._api_worker and self._api_worker.isRunning():
            return
        try:
            client, pending = self._resolve_live_api_inputs(base_url, api_key, model)
        except AIClientError as err:
            self._on_api_action_failed("list_models", json.dumps(err.to_dict(), ensure_ascii=False))
            return

        self._last_api_error = {}
        self._last_api_diagnostic = ""
        self._pending_api_save = pending
        self._api_busy = True
        self._set_active_ai("Kết nối", "Tải danh sách model (/models)")
        self._connection_status = "Đang tải danh sách model..."
        self._set_status("Đang tải danh sách model từ /models...")
        self._api_worker = ApiActionWorker(
            "list_models",
            client,
            pending.get("model") or self._config.model or DEFAULT_MODEL,
            self,
        )
        self._api_worker.finishedOk.connect(self._on_api_action_ok)
        self._api_worker.failed.connect(self._on_api_action_failed)
        self._api_worker.start()

    @Slot(result=bool)
    def copyApiDiagnostic(self) -> bool:
        """Sao chép chẩn đoán lỗi API (đã scrub toàn bộ key, mật khẩu proxy, giá trị header phụ) vào clipboard."""
        if not self._last_api_diagnostic:
            return False
        safe_text = scrub_secret(
            self._last_api_diagnostic,
            self._config.api_key,
            proxy_url=self._config.proxy_url,
            extra_headers=self._config.extra_headers,
        )
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(safe_text)
        self._set_status("Đã sao chép chẩn đoán API (đã ẩn toàn bộ key, mật khẩu proxy & giá trị header phụ).")
        self.toastEmitted.emit("info", "Đã sao chép chẩn đoán API (đã ẩn mọi bí mật).")
        return True

    def _on_api_action_ok(self, action: str, payload_json: str) -> None:
        self._api_busy = False
        self._clear_active_ai_if_idle()
        data = json.loads(payload_json)
        pending = self._pending_api_save or {}
        self._pending_api_save = None

        resolved_base = str(
            data.get("base_url")
            or data.get("resolved_base_url")
            or pending.get("base_url")
            or self._config.base_url
        )
        models = [str(m) for m in (data.get("models") or data.get("models_preview") or []) if str(m).strip()]
        models_fallback = bool(data.get("models_fallback", False))

        # Tự lưu cấu hình với endpoint chuẩn hóa + proxy/CA/SSL/headers/context/reasoning đã thành công
        chosen_model = str(pending.get("model") or "").strip()
        if not chosen_model:
            if models_fallback and data.get("selected_model"):
                chosen_model = str(data["selected_model"]).strip()
            elif self._config.model and (not models or self._config.model in models):
                chosen_model = self._config.model
            elif models:
                chosen_model = models[0]
            else:
                chosen_model = self._config.model or DEFAULT_MODEL

        self._config = save_config(
            base_url=resolved_base,
            api_key=pending.get("api_key"),
            model=chosen_model or None,
            cheap_model=pending.get("cheap_model"),
            context_window=pending.get("context_window"),
            reasoning_effort=pending.get("reasoning_effort"),
            proxy_mode=pending.get("proxy_mode"),
            proxy_url=pending.get("proxy_url"),
            no_proxy=pending.get("no_proxy"),
            ca_bundle_path=pending.get("ca_bundle_path"),
            verify_ssl=pending.get("verify_ssl"),
            extra_headers=pending.get("extra_headers"),
        )
        self._last_api_error = {}
        self._last_api_diagnostic = ""

        if models_fallback:
            keep_list = [m for m in ([self._config.model] + models + list(self._available_models)) if m]
            self._available_models = list(dict.fromkeys(keep_list))
        elif models:
            merged = list(dict.fromkeys(([self._config.model] if self._config.model in models else []) + models))
            if self._config.model and self._config.model not in merged:
                merged.insert(0, self._config.model)
            self._available_models = [m for m in merged if m]

        self._recompute_token_estimate()

        if action == "test_connection":
            if models_fallback:
                self._connection_status = f"Đã kết nối (chat ping · {data.get('latency_ms', 0)} ms)"
            else:
                self._connection_status = f"Đã kết nối ({data.get('latency_ms', 0)} ms · {len(models)} model)"
            self.configChanged.emit()
            msg = str(data.get("message") or "Kết nối thành công.")
            self._set_status(f"{msg} Endpoint: {resolved_base}")
            self.toastEmitted.emit("ok", msg)
        elif action == "list_models":
            if models_fallback:
                self._connection_status = f"Đã kết nối (chat ping · {data.get('latency_ms', 0)} ms)"
                self.configChanged.emit()
                msg = str(data.get("message") or "Endpoint /models không dùng được nhưng chat chạy.")
                self._set_status(f"{msg} Endpoint: {resolved_base}")
                self.toastEmitted.emit("ok", msg)
            else:
                self._connection_status = f"Đã tải {len(models)} model ({data.get('latency_ms', 0)} ms)"
                self.configChanged.emit()
                self._set_status(f"Đã tải {len(models)} model từ {resolved_base} (đã tự lưu cấu hình).")
                self.toastEmitted.emit("ok", f"Tải thành công {len(models)} model và đã tự lưu cấu hình.")

    def _on_api_action_failed(self, action: str, error_json: str) -> None:
        self._api_busy = False
        self._clear_active_ai_if_idle()
        pending = self._pending_api_save or {}
        self._pending_api_save = None
        entered_key = str(pending.get("api_key") or "")
        entered_proxy = str(pending.get("effective_proxy_url") or pending.get("proxy_url") or "")
        entered_headers = pending.get("effective_extra_headers") or pending.get("extra_headers") or {}

        err = json.loads(error_json)

        def _double_scrub(val: str) -> str:
            out = scrub_secret(
                val,
                entered_key,
                proxy_url=entered_proxy,
                extra_headers=entered_headers if isinstance(entered_headers, dict) else None,
            )
            return scrub_secret(
                out,
                self._config.api_key,
                proxy_url=self._config.proxy_url,
                extra_headers=self._config.extra_headers,
            )

        # Double-scrub phòng vệ với cả bí mật mới gõ lẫn bí mật đã lưu
        for k in ("message", "hint", "url", "server_detail", "diagnostic"):
            if k in err and isinstance(err[k], str):
                err[k] = _double_scrub(err[k])
        if isinstance(err.get("attempts"), list):
            for item in err["attempts"]:
                if isinstance(item, dict):
                    for ak in ("url", "detail"):
                        if ak in item and isinstance(item[ak], str):
                            item[ak] = _double_scrub(item[ak])
        if isinstance(err.get("response_headers"), dict):
            err["response_headers"] = {
                str(hk): _double_scrub(str(hv))
                for hk, hv in err["response_headers"].items()
            }
        if isinstance(err.get("network_info"), dict):
            for nk, nv in list(err["network_info"].items()):
                if isinstance(nv, str):
                    err["network_info"][nk] = _double_scrub(nv)

        self._last_api_error = err
        self._last_api_diagnostic = str(
            err.get("diagnostic") or f"{err.get('code', 'ERR')}: {err.get('message', 'Lỗi API')}"
        )
        status_code = err.get("status_code")
        self._connection_status = (
            f"Lỗi HTTP {status_code}" if status_code else f"Lỗi ({err.get('code', 'ERR')})"
        )
        msg = str(err.get("message") or "Lỗi API").strip()
        self._set_status(msg)
        self.toastEmitted.emit("error", msg)

    # ---------------------- SLOTS: PROJECTS & SNAPSHOTS ----------------------

    @Slot(str)
    def createNewProject(self, name: str) -> None:
        if self._guard_not_running("tạo project mới"):
            return
        self._autosave()
        clean = (name or "").strip() or "Báo cáo công nghiệp mới"
        demo = build_demo_slide_plan(template_id=self.templateId)
        default_settings = ReportSettings.from_dict(self._config.default_report_settings).to_dict()
        self._project = create_project(
            name=clean,
            mode=self.reportMode,
            template_id=self.templateId,
            theme=default_settings.get("theme_id", "editorial-executive"),
            slide_plan=demo,
            report_settings=default_settings,
            optimization_mode=self.optimizationMode,
        )
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._selected_slide_index = 0
        self._projects_list = list_projects()
        self._emit_all_project_signals()
        self._set_status(f"Đã tạo project mới: {clean}")

    @Slot(str)
    def openProject(self, project_id: str) -> None:
        if self._guard_not_running("đổi project"):
            return
        self._autosave()
        loaded = get_project(project_id)
        if loaded is None:
            self.toastEmitted.emit("error", "Không tìm thấy project để mở.")
            return
        self._project = loaded
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._selected_slide_index = 0
        self._qa_report = dict(loaded.get("last_qa") or {})
        self._live_usage = dict(loaded.get("last_usage") or {})
        self._emit_all_project_signals()
        self._set_status(f"Đã mở project: {loaded.get('name')}")

    @Slot(bool)
    def saveCurrentProject(self, silent: bool = False) -> None:
        self._autosave()  # _autosave tự hủy hẹn giờ debounce đang chờ
        if not silent:
            self._set_status(f"Đã lưu project '{self._project.get('name')}' (Ctrl+S).")
            self.toastEmitted.emit("ok", "Đã lưu project thành công.")

    @Slot(str)
    def renameCurrentProject(self, new_name: str) -> None:
        if self._guard_not_running("đổi tên project"):
            return
        try:
            self._project = rename_project(self._project["id"], new_name)
            self._projects_list = list_projects()
            self.projectsChanged.emit()
            self.currentProjectChanged.emit()
            self._set_status(f"Đã đổi tên project thành '{self._project['name']}'.")
        except ValueError as exc:
            self.toastEmitted.emit("warn", str(exc))

    @Slot(str)
    def deleteCurrentProject(self, project_id: str) -> None:
        if self._guard_not_running("xóa project"):
            return
        target_id = project_id or self._project["id"]
        delete_project(target_id)
        self._projects_list = list_projects()
        if target_id == self._project["id"]:
            if self._projects_list:
                self.openProject(self._projects_list[0]["id"])
            else:
                self._project = self._create_initial_project()
                self._emit_all_project_signals()
        else:
            self.projectsChanged.emit()
        self._set_status("Đã xóa project.")

    @Slot(str)
    def saveCurrentSnapshot(self, label: str) -> None:
        if self._guard_not_running("lưu phiên bản"):
            return
        self._autosave()
        snap = save_snapshot(self._project["id"], label=label)
        reloaded = get_project(self._project["id"])
        if reloaded:
            self._project = reloaded
        self.snapshotsChanged.emit()
        self._set_status(f"Đã lưu phiên bản: {snap['label']}")
        self.toastEmitted.emit("ok", f"Đã lưu phiên bản '{snap['label']}'.")

    @Slot(str)
    def restoreProjectSnapshot(self, snapshot_id: str) -> None:
        if self._guard_not_running("khôi phục phiên bản"):
            return
        try:
            self._push_undo()
            restored = restore_snapshot(self._project["id"], snapshot_id)
            self._project = restored
            self._selected_slide_index = 0
            self._emit_all_project_signals()
            self._set_status("Đã khôi phục phiên bản trước (bản hiện tại đã được tự sao lưu).")
            self.toastEmitted.emit("ok", "Đã khôi phục phiên bản thành công.")
        except FileNotFoundError as exc:
            self.toastEmitted.emit("error", str(exc))

    # ---------------------- SLOTS: MODES, META, SETTINGS & PRESETS ----------------------

    @Slot(str)
    def setReportMode(self, mode: str) -> None:
        if self._guard_not_running("đổi chế độ"):
            return
        # MODE_SPECS là nguồn sự thật duy nhất: thiếu create_video ở đây từng
        # khiến bấm menu "Video 3D 30s" không mở được gì (nuốt im lặng).
        if mode in MODE_SPECS and mode != self.reportMode:
            self._project["mode"] = mode
            self._schedule_autosave()
            self.currentProjectChanged.emit()

    @Slot(str)
    def setCreativityLevel(self, level: str) -> None:
        if level in ("strict", "balanced", "creative"):
            self._project["creativity_level"] = level
            self._config = save_config(creativity_level=level)
            self._autosave()
            self.currentProjectChanged.emit()
            self.configChanged.emit()
            self._set_status(f"Mức sáng tạo: {CREATIVITY_LEVELS[level]['label']}.")

    @Property(int, notify=configChanged)
    def promptHeight(self) -> int:
        return int(getattr(self._config, "prompt_height", 42) or 42)

    @Slot(int)
    def setPromptHeight(self, height: int) -> None:
        h = max(38, min(240, int(height)))
        if h != self.promptHeight:
            self._config = save_config(prompt_height=h)
            self.configChanged.emit()

    @Slot(str)
    def copyTextToClipboard(self, text: str) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(str(text or ""))

    @Slot(str)
    def setUserPrompt(self, prompt_text: str) -> None:
        meta = dict(self._project.get("report_meta") or {})
        meta["user_prompt"] = prompt_text or ""
        if self.reportMode == "edit_pptx":
            meta["edit_instructions"] = prompt_text or ""
        self._project["report_meta"] = meta
        self._schedule_autosave()
        self.currentProjectChanged.emit()
        self._recompute_token_estimate()

    @Slot(str)
    def runWithPrompt(self, prompt_text: str) -> None:
        """Chạy tính năng hiện tại với prompt tự do (SPEC 19: trống = chạy mặc định không hỏi lại)."""
        if self._is_running or self._is_stopping:
            return
        self.setUserPrompt(prompt_text)
        if self.reportMode == "create_video":
            self.startVideo()
        elif self.reportMode == "translate_pptx":
            self.startTranslation()
        else:
            self.startPipeline(False, False)

    @Slot()
    def startVideo(self) -> None:
        """Tạo video kỹ thuật 30s từ prompt + tham chiếu tùy chọn, render local."""
        if self._is_running or self._is_stopping:
            return
        validation = self.validateCurrentMode()
        if not validation.get("valid"):
            msg = str(validation.get("message") or "Chưa mô tả video.")
            self._set_status(msg)
            self.toastEmitted.emit("warn", msg)
            return
        self._is_running = True
        self._is_stopping = False
        self.runStateChanged.emit()
        self._set_status("Đang tạo video kỹ thuật 30 giây…")
        self._video_worker = VideoWorker({
            "client": self._build_ai_client(), "model": self._config.model,
            "prompt": self.userPrompt,
            "references": list(self._project.get("references") or []),
        }, parent=self)
        self._video_worker.progress.connect(self._set_status)
        self._video_worker.finishedOk.connect(self._on_video_finished)
        self._video_worker.failed.connect(self._on_video_failed)
        self._video_worker.start()

    def _on_video_finished(self, result_json: str) -> None:
        self._is_running = False
        self._is_stopping = False
        self.runStateChanged.emit()
        try:
            res = json.loads(result_json)
        except ValueError:
            res = {}
        msg = f"Video xong ({res.get('format', '')}): {res.get('path', '')}"
        self._set_status(msg)
        self.toastEmitted.emit("ok", msg)

    def _on_video_failed(self, message: str) -> None:
        self._is_running = False
        self._is_stopping = False
        self.runStateChanged.emit()
        self._set_status(f"Tạo video thất bại: {message}")
        self.toastEmitted.emit("error", f"Tạo video thất bại: {message}")

    @Slot(str)
    def exportTrainingGame(self, prompt_text: str) -> None:
        """Xuất game huấn luyện HTML offline từ prompt + tham chiếu đã nạp."""
        if self._quiz_worker and self._quiz_worker.isRunning():
            return
        self._set_status("Đang tạo game huấn luyện…")
        self._quiz_worker = QuizWorker({
            "client": self._build_ai_client(), "model": self._config.model,
            "prompt": prompt_text or self.userPrompt,
            "references": list(self._project.get("references") or []),
        }, parent=self)
        self._quiz_worker.finishedOk.connect(self._on_quiz_finished)
        self._quiz_worker.failed.connect(
            lambda m: self.toastEmitted.emit("error", f"Tạo game thất bại: {m}"))
        self._quiz_worker.start()

    def _on_quiz_finished(self, result_json: str) -> None:
        try:
            res = json.loads(result_json)
        except ValueError:
            res = {}
        msg = f"Game huấn luyện xong ({res.get('questions', 0)} câu): {res.get('path', '')}"
        self._set_status(msg)
        self.toastEmitted.emit("ok", msg)

    @Slot(str, result=str)
    def inspectImageFile(self, path_text: str) -> str:
        """Sàng lọc lỗi bằng ảnh local; lưu ảnh chú thích, trả JSON báo cáo (không phán quyết)."""
        from app.config import get_config_dir
        from app.industrial_tools import inspect_image_file
        from app.ingest import normalize_local_path

        try:
            path = Path(normalize_local_path(path_text))
            report = inspect_image_file(path)
            out_dir = get_config_dir() / "inspections"
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / f"{path.stem}-annotated.png"
            out.write_bytes(report.pop("annotated_png"))
            report["annotated_path"] = str(out)
            msg = f"Kiểm tra ảnh: {report['verdict']} Ảnh chú thích: {out}"
            self._set_status(msg)
            self.toastEmitted.emit("ok" if not report["suspects"] else "warn", msg)
            return json.dumps(report, ensure_ascii=False)
        except Exception as exc:  # noqa: BLE001
            self.toastEmitted.emit("error", f"Kiểm tra ảnh thất bại: {exc}")
            return json.dumps({"error": str(exc)}, ensure_ascii=False)

    @Slot(str, str, str, str, float, int)
    def saveApiConfigEx(
        self,
        base_url: str,
        api_key: str,
        model: str,
        cheap_model: str,
        temperature: float,
        max_tokens: int,
    ) -> None:
        cleaned_base = (base_url or "").strip()
        if cleaned_base:
            try:
                cleaned_base = normalize_base_url(cleaned_base)
            except AIClientError as err:
                self._on_api_action_failed("save_config", json.dumps(err.to_dict(), ensure_ascii=False))
                return
        self._config = save_config(
            base_url=cleaned_base,
            api_key=api_key,
            model=model,
            cheap_model=cheap_model,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        self._last_api_error = {}
        self._last_api_diagnostic = ""
        if self._config.model and self._config.model not in self._available_models:
            self._available_models.insert(0, self._config.model)
        self.configChanged.emit()
        self._set_status("Đã lưu cấu hình API & Model routing (chmod 600).")
        self.toastEmitted.emit("ok", "Đã lưu cấu hình API & Model routing.")

    @Slot(str)
    def setOptimizationMode(self, opt_mode: str) -> None:
        if opt_mode in ("economy", "balanced", "quality"):
            self._project["optimization_mode"] = opt_mode
            self._config = save_config(optimization_mode=opt_mode)
            self._autosave()
            self.currentProjectChanged.emit()
            self.configChanged.emit()
            self._recompute_token_estimate()

    @Slot(str)
    def setTemplateId(self, template_id: str) -> None:
        if self._guard_not_running("đổi mẫu"):
            return
        self._project["template_id"] = template_id
        self._schedule_autosave()
        self.currentProjectChanged.emit()

    @Slot(str, str)
    def updateReportMetaField(self, key: str, value: str) -> None:
        if self._guard_not_running("sửa thông tin báo cáo"):
            return
        meta = dict(self._project.get("report_meta") or {})
        if key == "slide_count":
            try:
                cnt = max(3, min(30, int(value)))
                meta[key] = cnt
                cur_settings = dict(self._project.get("report_settings") or ReportSettings().to_dict())
                cur_settings["target_slide_count"] = cnt
                self._project["report_settings"] = ReportSettings.from_dict(cur_settings).to_dict()
                self.settingsChanged.emit()
            except ValueError:
                return
        else:
            meta[key] = value
        self._project["report_meta"] = meta
        self._schedule_autosave()
        self.currentProjectChanged.emit()
        self._recompute_token_estimate()

    @Slot(str)
    def updateReportSettings(self, patch_json: str) -> None:
        if self._guard_not_running("sửa cài đặt báo cáo"):
            return
        try:
            patch = json.loads(patch_json)
        except json.JSONDecodeError:
            return
        cur = dict(self._project.get("report_settings") or ReportSettings().to_dict())
        cur.update(patch)
        normalized = ReportSettings.from_dict(cur).to_dict()
        self._project["report_settings"] = normalized
        if "theme_id" in patch and patch["theme_id"]:
            self._project["theme"] = resolve_theme(patch["theme_id"])
            if isinstance(self._project.get("slide_plan"), dict):
                self._project["slide_plan"]["theme"] = self._project["theme"]
        # Ghi nhớ lựa chọn export_format & setting làm mặc định toàn app
        self._config = save_config(default_report_settings=normalized)
        # Đổi font/cỡ/theme phải thấy ngay trên live view: xóa cache scene
        # và tăng revision để canvas QML vẽ lại, không giữ bản cũ.
        self._scene_cache.clear()
        self._scene_revision += 1
        self._autosave()
        self.settingsChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._recompute_token_estimate()

    @Slot(str)
    def selectTheme(self, theme_id: str) -> None:
        if self._guard_not_running("đổi theme"):
            return
        resolved = resolve_theme(theme_id)
        self._project["theme"] = resolved
        if isinstance(self._project.get("slide_plan"), dict):
            self._project["slide_plan"]["theme"] = resolved
        settings = dict(self._project.get("report_settings") or ReportSettings().to_dict())
        settings["theme_id"] = resolved["id"]
        settings["accent_color"] = ""
        settings["bg_color"] = ""
        # Giữ nguyên lựa chọn font/cỡ chữ user đã chốt trong Cài đặt.
        self._project["report_settings"] = ReportSettings.from_dict(settings).to_dict()
        self._scene_cache.clear()
        self._scene_revision += 1
        self._autosave()
        self.settingsChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status(f"Đã áp dụng theme: {resolved['name']}")

    @Slot(str)
    def applyPreset(self, preset_id: str) -> None:
        if self._guard_not_running("nạp preset"):
            return
        preset = get_preset(preset_id)
        if not preset:
            return
        self.updateReportSettings(json.dumps(preset["settings"], ensure_ascii=False))
        self._set_status(f"Đã nạp preset: {preset['name']}")
        self.toastEmitted.emit("ok", f"Đã áp dụng preset '{preset['name']}'.")

    @Slot(str)
    def saveCurrentAsPreset(self, name: str) -> None:
        try:
            item = save_preset(name, self._project.get("report_settings") or {})
            self.presetsChanged.emit()
            self._set_status(f"Đã lưu preset mới: {item['name']}")
            self.toastEmitted.emit("ok", f"Đã lưu preset '{item['name']}'.")
        except ValueError as exc:
            self.toastEmitted.emit("warn", str(exc))

    @Slot(str, str)
    def renameCustomPreset(self, preset_id: str, new_name: str) -> None:
        try:
            item = rename_preset(preset_id, new_name)
            self.presetsChanged.emit()
            self._set_status(f"Đã đổi tên preset thành '{item['name']}'.")
        except (ValueError, FileNotFoundError) as exc:
            self.toastEmitted.emit("warn", str(exc))

    @Slot(str)
    def deleteCustomPreset(self, preset_id: str) -> None:
        if delete_preset(preset_id):
            self.presetsChanged.emit()
            self._set_status("Đã xóa preset tùy biến.")

    # ---------------------- SLOTS: REFERENCES & PPTX LOAD ----------------------

    @Slot("QVariantList")
    def addReferenceFiles(self, raw_paths: list[Any]) -> None:
        if self._guard_not_running("thêm tài liệu tham chiếu"):
            return
        paths = _url_list_to_local_paths(raw_paths)
        if not paths:
            return
        self._set_status(f"Đang đọc {len(paths)} tệp tham chiếu...")
        self._ingest_worker = IngestWorker(paths, purpose="references", parent=self)
        self._ingest_worker.finishedOk.connect(self._on_ingest_ok)
        self._ingest_worker.failed.connect(self._on_ingest_failed)
        self._ingest_worker.start()

    @Slot(str)
    def loadExistingPptx(self, raw_path: str) -> None:
        if self._guard_not_running("nạp PPTX gốc"):
            return
        path = _url_to_local_path(raw_path)
        if not path:
            return
        self._set_status("Đang phân tích cấu trúc tệp PPTX / ZIP chứa PPTX...")
        self._ingest_worker = IngestWorker([path], purpose="edit_pptx", parent=self)
        self._ingest_worker.finishedOk.connect(self._on_ingest_ok)
        self._ingest_worker.failed.connect(self._on_ingest_failed)
        self._ingest_worker.start()

    @Slot("QVariantList")
    def handleDroppedUrls(self, raw_urls: list[Any]) -> None:
        """Xử lý kéo thả 1 hoặc nhiều tệp (tài liệu, Excel, code, ảnh, PPTX, ZIP) trực tiếp vào cửa sổ."""
        paths = _url_list_to_local_paths(raw_urls)
        if not paths:
            return
        # Nếu đang ở Sửa slide hoặc Dịch tài liệu, chưa có PPTX gốc và thả 1 file .pptx hoặc .zip chứa đúng 1 .pptx -> nạp làm PPTX gốc
        val = self.validateCurrentMode()
        if self.reportMode in ("edit_pptx", "translate_pptx") and not val.get("has_pptx") and len(paths) == 1:
            single = paths[0]
            ext = Path(single).suffix.lower()
            if ext == ".pptx":
                self.loadExistingPptx(single)
                return
            if ext == ".zip":
                try:
                    dname, content, _p = read_file_bytes_safe(single)
                    extract_single_pptx_from_bytes(dname, content)
                    self.loadExistingPptx(single)
                    return
                except IngestError:
                    # ZIP chứa tài liệu thường (không phải 1 PPTX đơn) -> nạp làm nguồn tham chiếu bình thường
                    pass
        self.addReferenceFiles(paths)

    def _on_ingest_ok(self, purpose: str, results_json: str) -> None:
        data = json.loads(results_json)
        files = data.get("files") or []
        errors = data.get("errors") or []
        warnings = data.get("warnings") or []

        if purpose == "edit_pptx" and files:
            first = files[0]
            parsed_plan = first.get("parsed_pptx")
            if not parsed_plan:
                self.toastEmitted.emit("error", "Tệp đã chọn không phải file .pptx (hoặc .zip chứa 1 PPTX) hợp lệ.")
                return
            self._push_undo()
            # Giữ nguyên chế độ Dịch nếu đang ở Dịch tài liệu; ngược lại chuyển sang Sửa slide
            if self.reportMode != "translate_pptx":
                self._project["mode"] = "edit_pptx"
            self._project["slide_plan"] = parsed_plan
            self._project["source_pptx"] = {
                "source_id": first.get("source_id", ""),
                "sha256": first.get("sha256", ""),
                "source_path": str(first.get("source_path") or ""),
                "archive_path": str(first.get("archive_path") or ""),
                "inner_path": str(first.get("inner_path") or ""),
                "filename": first.get("filename", ""),
                "original_filename": first.get("original_filename", first.get("filename", "")),
                "from_zip": bool(first.get("from_zip", False)),
                "archive_name": str(first.get("archive_name") or ""),
                "origin_label": str(first.get("origin_label") or ""),
            }
            meta = dict(self._project.get("report_meta") or {})
            meta["selected_slide_indices"] = [0] if parsed_plan.get("slides") else []
            self._project["report_meta"] = meta
            self._selected_slide_index = 0
            self._autosave()
            self._emit_all_project_signals()
            zip_tag = f" ({first.get('origin_label')})" if first.get("from_zip") else ""
            self._set_status(
                f"Đã nạp PPTX gốc '{first.get('filename')}' ({len(parsed_plan.get('slides', []))} slide){zip_tag} — đọc tại chỗ / trong RAM (không copy tệp gốc)."
            )
            self.toastEmitted.emit("ok", f"Đã nạp {len(parsed_plan.get('slides', []))} slide từ PPTX gốc.")
            return

        refs = list(self._project.get("references") or [])
        cache_hits = 0
        from_zip_count = 0
        for f in files:
            if f.get("cache_hit"):
                cache_hits += 1
            if f.get("from_zip"):
                from_zip_count += 1
            entry = normalize_source_entry(
                {
                    "source_id": f.get("source_id", ""),
                    "source_path": str(f.get("source_path") or ""),
                    "archive_path": str(f.get("archive_path") or ""),
                    "name": f.get("filename", "source"),
                    "original_filename": f.get("original_filename", f.get("filename", "source")),
                    "extension": f.get("extension", ""),
                    "kind": f.get("kind", "document"),
                    "role": f.get("role", ""),
                    "code_language": f.get("code_language", ""),
                    "chars": f.get("chars", 0),
                    "estimated_tokens": f.get("estimated_tokens", 0),
                    "content": f.get("text", ""),
                    "compact_digest": f.get("compact_digest", ""),
                    "sha256": f.get("sha256", ""),
                    "cache_hit": bool(f.get("cache_hit", False)),
                    "used_compact_kpi": bool(f.get("compact_digest")),
                    "from_zip": bool(f.get("from_zip", False)),
                    "archive_name": str(f.get("archive_name") or ""),
                    "inner_path": str(f.get("inner_path") or ""),
                    "origin_label": str(f.get("origin_label") or ""),
                    "enabled": True,
                    "priority": 2,
                    "note": "",
                },
                len(refs),
            )
            refs.append(entry)
        self._project["references"] = refs
        self._autosave()
        self.referencesChanged.emit()
        self.currentProjectChanged.emit()
        self._recompute_token_estimate()
        tags = []
        if from_zip_count:
            tags.append(f"{from_zip_count} từ ZIP trong RAM")
        if cache_hits:
            tags.append(f"{cache_hits} CACHE HIT")
        tag_msg = f" ({' · '.join(tags)})" if tags else ""
        self._set_status(f"Đã thêm {len(files)} nguồn tham chiếu{tag_msg}.")
        if errors:
            self.toastEmitted.emit("warn", "Một số tệp lỗi: " + "; ".join(errors))
        elif warnings:
            self.toastEmitted.emit("info", f"Đã nạp {len(files)} nguồn{tag_msg}. {warnings[0]}")
        else:
            self.toastEmitted.emit("ok", f"Đã nạp {len(files)} nguồn tham chiếu{tag_msg}.")

    def _on_ingest_failed(self, msg: str) -> None:
        self._set_status(msg)
        self.toastEmitted.emit("error", msg)

    @Slot(int)
    def toggleReference(self, index: int) -> None:
        refs = list(self._project.get("references") or [])
        if 0 <= index < len(refs):
            refs[index]["enabled"] = not bool(refs[index].get("enabled", True))
            self._project["references"] = refs
            self._schedule_autosave()
            self.referencesChanged.emit()
            self.currentProjectChanged.emit()
            self._recompute_token_estimate()

    @Slot(int, int)
    def setReferencePriority(self, index: int, priority: int) -> None:
        refs = list(self._project.get("references") or [])
        if 0 <= index < len(refs):
            refs[index]["priority"] = max(1, min(3, int(priority)))
            self._project["references"] = refs
            self._schedule_autosave()
            self.referencesChanged.emit()
            self._recompute_token_estimate()

    @Slot(int, str)
    def setReferenceRole(self, index: int, role: str) -> None:
        refs = list(self._project.get("references") or [])
        if 0 <= index < len(refs) and role in SOURCE_ROLES:
            refs[index]["role"] = role
            refs[index]["role_label"] = SOURCE_ROLES[role]
            self._project["references"] = refs
            self._schedule_autosave()
            self.referencesChanged.emit()
            self.currentProjectChanged.emit()
            self._recompute_token_estimate()

    @Slot(int)
    def cycleReferenceRole(self, index: int) -> None:
        """Xoay vòng nhanh vai trò của 1 nguồn tham chiếu ngay trên cột trái."""
        refs = list(self._project.get("references") or [])
        if 0 <= index < len(refs):
            order = list(SOURCE_ROLES.keys())
            cur = str(refs[index].get("role") or "primary")
            nxt = order[(order.index(cur) + 1) % len(order)] if cur in order else "primary"
            self.setReferenceRole(index, nxt)

    @Slot(int)
    def removeReference(self, index: int) -> None:
        if self._guard_not_running("xóa tài liệu tham chiếu"):
            return
        refs = list(self._project.get("references") or [])
        if 0 <= index < len(refs):
            refs.pop(index)
            self._project["references"] = refs
            self._autosave()
            self.referencesChanged.emit()
            self.currentProjectChanged.emit()
            self._recompute_token_estimate()

    @Slot(str)
    def setFreeText(self, text: str) -> None:
        if self._guard_not_running("sửa văn bản nguồn"):
            return
        self._project["free_text"] = text
        self._autosave()
        self.referencesChanged.emit()
        self.currentProjectChanged.emit()
        self._recompute_token_estimate()

    # ---------------------- SLOTS: SLIDE EDITING, D&D, UNDO/REDO ----------------------

    @Slot(int)
    def selectSlide(self, index: int) -> None:
        count = self.slideCount
        if not count:
            self._selected_slide_index = 0
        else:
            self._selected_slide_index = max(0, min(count - 1, int(index)))
        self.selectedSlideChanged.emit()

    @Slot(str, "QVariant")
    def updateCurrentSlideField(self, field: str, value: Any) -> None:
        if self._guard_not_running("sửa slide"):
            return
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict) or not isinstance(plan.get("slides"), list):
            return
        slides = plan["slides"]
        if not (0 <= self._selected_slide_index < len(slides)):
            return

        self._push_undo()
        slide = slides[self._selected_slide_index]
        if field == "bullets_text":
            slide["bullets"] = [ln.strip() for ln in str(value or "").splitlines() if ln.strip()]
        else:
            slide[field] = value
        slide["edited"] = True
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()

    @Slot(str)
    def updateCurrentSlideJson(self, json_text: str) -> None:
        if self._guard_not_running("sửa slide"):
            return
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict) or not isinstance(plan.get("slides"), list):
            return
        if not (0 <= self._selected_slide_index < len(plan["slides"])):
            return
        try:
            parsed = json.loads(json_text)
            if not isinstance(parsed, dict):
                raise ValueError("JSON của slide phải là đối tượng {...}.")
        except Exception as exc:
            self.toastEmitted.emit("error", f"JSON slide không hợp lệ: {exc}")
            return
        self._push_undo()
        parsed["edited"] = True
        plan["slides"][self._selected_slide_index] = parsed
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status(f"Đã cập nhật JSON cho Slide {self._selected_slide_index + 1}.")

    @Slot(str)
    def addSlide(self, layout: str = "two-col") -> None:
        if self._guard_not_running("thêm slide"):
            return
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict):
            plan = {"title": self._project.get("name", "Báo cáo"), "subtitle": "", "theme": self._project.get("theme"), "slides": []}
            self._project["slide_plan"] = plan
        self._push_undo()
        new_slide: dict[str, Any] = {
            "layout": layout or "two-col",
            "title": f"Slide mới ({layout})",
            "conclusion": "Tóm tắt 1 câu kết luận chính của slide này.",
            "bullets": ["Điểm phân tích số 1", "Điểm phân tích số 2"],
            "notes": "Ghi chú trình bày cho diễn giả.",
            "source": "Nguồn: Nội bộ",
            "edited": True,
        }
        if layout == "kpi":
            new_slide["kpis"] = [
                {"label": "KPI 1", "value": "85.0", "unit": "%", "delta": "+1.5đ%", "rag": "green"},
                {"label": "KPI 2", "value": "12.4", "unit": "h", "delta": "+2.0h", "rag": "amber"},
            ]
        elif layout == "process":
            new_slide["steps"] = [
                {"step": "01", "title": "Tiếp nhận", "detail": "Kiểm tra thông số đầu vào", "input": "Yêu cầu / Tín hiệu", "output": "Phiếu kiểm tra", "duration": "5 phút", "owner": "Vận hành", "rag": "green"},
                {"step": "02", "title": "Xử lý", "detail": "Hiệu chuẩn thiết bị", "input": "Phiếu kiểm tra", "output": "Thông số hiệu chuẩn", "duration": "15 phút", "owner": "Bảo trì", "rag": "amber"},
                {"step": "03", "title": "Nghiệm thu", "detail": "Đo kiểm đạt chuẩn", "input": "Mẫu đo thử", "output": "Biên bản QA", "duration": "10 phút", "owner": "QA", "rag": "green"},
            ]
        elif layout == "spec-sheet":
            new_slide["spec_meta"] = {"model": "HP-250T-CNC", "standard": "ISO 16092-3", "power": "37 kW · 380V"}
            new_slide["spec_groups"] = [
                {
                    "group": "Cơ khí & Lực ép",
                    "items": [
                        {"name": "Lực ép danh định", "value": "2,500", "unit": "kN", "note": "±1.5%"},
                        {"name": "Hành trình trượt", "value": "600", "unit": "mm", "note": "Thước quang 5µm"},
                    ],
                },
                {
                    "group": "Thủy lực & Điều khiển",
                    "items": [
                        {"name": "Áp suất làm việc", "value": "250", "unit": "bar", "note": "Max 280 bar"},
                        {"name": "Bộ điều khiển PLC", "value": "S7-1515F", "unit": "", "note": "Chu kỳ PID 2ms"},
                    ],
                },
            ]
        elif layout == "system-diagram":
            new_slide["diagram"] = {
                "title": "Sơ đồ khối điều khiển vòng kín",
                "nodes": [
                    {"id": "N1", "code": "PUMP-01", "label": "Trạm bơm", "sub": "250 bar · 37 kW", "group": "power", "rag": "green", "row": 0, "col": 0},
                    {"id": "N2", "code": "VALVE-02", "label": "Van tỷ lệ", "sub": "4–20 mA", "group": "actuator", "rag": "amber", "row": 0, "col": 1},
                    {"id": "N3", "code": "CYL-03", "label": "Xi-lanh 250T", "sub": "Hành trình 600mm", "group": "actuator", "rag": "green", "row": 0, "col": 2},
                ],
                "edges": [
                    {"from": "N1", "to": "N2", "label": "250 bar", "signal": "hydraulic"},
                    {"from": "N2", "to": "N3", "label": "Q(t)", "signal": "hydraulic"},
                ],
            }
        elif layout == "measurement":
            new_slide["measurements"] = [
                {"name": "Áp suất giữ tải", "value": 248.5, "unit": "bar", "nominal": 250.0, "lsl": 245.0, "usl": 255.0, "status": "ĐẠT", "rag": "green", "note": "Giữ 300s"},
                {"name": "Độ rung bơm chính", "value": 3.4, "unit": "mm/s", "nominal": 2.0, "lsl": 0.0, "usl": 3.5, "status": "CẢNH BÁO", "rag": "amber", "note": "ISO 10816-3"},
            ]
        elif layout == "tolerance-table":
            new_slide["tolerances"] = [
                {"code": "D1", "feature": "Độ song song bàn ép", "nominal": "0.000", "lsl": "0.000", "usl": "0.040", "actual": "0.032", "deviation": "+0.032", "unit": "mm/m", "status": "ĐẠT", "rag": "green"},
            ]
        elif layout == "fmea":
            new_slide["fmea_items"] = [
                {"id": "FM-01", "failure": "Tụt áp giữ tải", "cause": "Mòn phớt xi-lanh", "severity": "Cao (RPN 160)", "rag": "red", "mitigation": "Thay phớt Viton & test 260 bar", "owner": "Bảo trì"},
            ]
        elif layout == "tech-conclusion":
            new_slide["tech_verdict"] = {
                "status": "ĐẠT CÓ ĐIỀU KIỆN",
                "rag": "amber",
                "score_label": "11/12 hạng mục đạt",
                "summary": "Thiết bị đạt yêu cầu nghiệm thu cơ bản sau khi căn chỉnh dung sai bàn ép.",
            }
            new_slide["recommendations"] = ["Căn chỉnh song song bàn ép về ≤0.040 mm/m trước khi chạy 100% tải."]
            new_slide["limitations"] = ["Giới hạn tải tối đa 2,500 kN; nhiệt độ dầu vận hành ≤58°C."]
        elif layout == "timeline":
            new_slide["milestones"] = [
                {"date": "Tuần 1", "title": "Khảo sát", "detail": "Chốt phạm vi kỹ thuật", "rag": "green"},
                {"date": "Tuần 2", "title": "Triển khai", "detail": "Lắp đặt & chạy thử", "rag": "amber"},
                {"date": "Tuần 3", "title": "Bàn giao", "detail": "Nghiệm thu & SOP", "rag": "green"},
            ]
        elif layout == "table":
            new_slide["table"] = {
                "headers": ["Hạng mục", "Kế hoạch", "Thực tế", "Trạng thái"],
                "rows": [["Chuyền 1", "82%", "84%", "ĐẠT"], ["Chuyền 2", "82%", "74%", "NGUY CƠ"]],
            }
        elif layout == "chart":
            new_slide["chart"] = {
                "type": "column",
                "title": "Biểu đồ hiệu suất (%)",
                "categories": ["T1", "T2", "T3"],
                "series": [{"name": "Thực tế", "values": [80.0, 82.5, 84.1]}],
            }
        elif layout == "risk-action":
            new_slide["risks"] = [
                {"risk": "Dừng máy lặp lại", "impact": "Giảm sản lượng", "rag": "red", "action": "Thay cảm biến", "owner": "Bảo trì", "deadline": "Tuần +1"}
            ]

        insert_pos = min(len(plan["slides"]), self._selected_slide_index + 1)
        plan["slides"].insert(insert_pos, new_slide)
        self._selected_slide_index = insert_pos
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()

    @Slot(int)
    def duplicateSlide(self, index: int) -> None:
        if self._guard_not_running("nhân bản slide"):
            return
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict) or not (0 <= index < len(plan.get("slides") or [])):
            return
        self._push_undo()
        cloned = copy.deepcopy(plan["slides"][index])
        cloned.pop("original_slide_index", None)
        cloned["title"] = f"{cloned.get('title', 'Slide')} (Bản sao)"
        cloned["edited"] = True
        plan["slides"].insert(index + 1, cloned)
        self._selected_slide_index = index + 1
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()

    @Slot(int)
    def deleteSlide(self, index: int) -> None:
        if self._guard_not_running("xóa slide"):
            return
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict) or len(plan.get("slides") or []) <= 1:
            self.toastEmitted.emit("warn", "Bộ báo cáo cần ít nhất 1 slide.")
            return
        if not (0 <= index < len(plan["slides"])):
            return
        self._push_undo()
        plan["slides"].pop(index)
        self._selected_slide_index = min(self._selected_slide_index, len(plan["slides"]) - 1)
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()

    @Slot(int, int)
    def moveSlide(self, from_index: int, to_index: int) -> None:
        if self._guard_not_running("đổi thứ tự slide"):
            return
        """Đổi thứ tự slide bằng kéo thả (drag-and-drop) hoặc nút lên/xuống."""
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict):
            return
        slides = plan.get("slides") or []
        if not (0 <= from_index < len(slides)) or not (0 <= to_index < len(slides)) or from_index == to_index:
            return
        self._push_undo()
        item = slides.pop(from_index)
        slides.insert(to_index, item)
        self._selected_slide_index = to_index
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()

    @Slot()
    def undo(self) -> None:
        if self._guard_not_running("hoàn tác"):
            return
        if not self._undo_stack:
            return
        cur = self._project.get("slide_plan")
        if isinstance(cur, dict):
            self._redo_stack.append(copy.deepcopy(cur))
        prev = self._undo_stack.pop()
        self._project["slide_plan"] = prev
        self._selected_slide_index = min(self._selected_slide_index, max(0, len(prev.get("slides") or []) - 1))
        self._autosave()
        self.undoRedoChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status("Đã hoàn tác (Ctrl+Z).")

    @Slot()
    def redo(self) -> None:
        if self._guard_not_running("làm lại"):
            return
        if not self._redo_stack:
            return
        cur = self._project.get("slide_plan")
        if isinstance(cur, dict):
            self._undo_stack.append(copy.deepcopy(cur))
        nxt = self._redo_stack.pop()
        self._project["slide_plan"] = nxt
        self._selected_slide_index = min(self._selected_slide_index, max(0, len(nxt.get("slides") or []) - 1))
        self._autosave()
        self.undoRedoChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status("Đã làm lại (Ctrl+Y).")

    # ---- Trình sửa slide trực tiếp trên live view (scene duy nhất) ----
    def _scene_slide(self, index: int):
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict):
            return None
        slides = plan.get("slides") or []
        return slides[index] if 0 <= index < len(slides) and isinstance(slides[index], dict) else None

    @Slot(int, str, str)
    def updateScenePrimitive(self, index: int, prim_id: str, patch_json: str) -> None:
        if self._guard_not_running("sửa khối trên slide"):
            return
        slide = self._scene_slide(index)
        if slide is None or not prim_id:
            return
        try:
            patch = json.loads(patch_json or "{}")
        except Exception:
            return
        if not isinstance(patch, dict):
            return
        self._push_undo()
        if prim_id.startswith("u"):
            for raw in slide.get("scene_added") or []:
                if isinstance(raw, dict) and str(raw.get("id")) == prim_id:
                    raw.update(patch)
                    break
        else:
            ov = dict(slide.get("scene_overrides") or {})
            cur = dict(ov.get(prim_id) or {})
            cur.update(patch)
            ov[prim_id] = cur
            slide["scene_overrides"] = ov
        slide["edited"] = True
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()

    @Slot(int, str, result=str)
    def addScenePrimitive(self, index: int, kind: str) -> str:
        if self._guard_not_running("thêm khối vào slide"):
            return ""
        slide = self._scene_slide(index)
        if slide is None:
            return ""
        import time as _time
        prim_id = f"u{int(_time.time() * 1000)}"
        theme = self.activeSlideTheme
        presets = {
            "text": {"type": "text", "x": 560, "y": 400, "w": 480, "h": 70,
                     "text": "Chữ mới — bấm đúp để sửa", "font_size": 24, "bold": True,
                     "color": theme.get("text_color") or "#111111"},
            "rect": {"type": "round_rect", "x": 560, "y": 380, "w": 480, "h": 160,
                     "fill": theme.get("accent_color") or "#B5381A", "radius": 18,
                     "text": "Khối mới", "color": "#FFFFFF", "font_size": 22, "bold": True},
            "ellipse": {"type": "ellipse", "x": 700, "y": 360, "w": 200, "h": 200,
                        "fill": theme.get("accent2_color") or "#1E4D5C",
                        "text": "●", "color": "#FFFFFF", "font_size": 28, "bold": True},
            "icon": {"type": "icon", "name": "check", "x": 740, "y": 380, "w": 120, "h": 120,
                     "line": theme.get("accent_color") or "#B5381A", "line_width": 3},
            "line": {"type": "line", "x": 480, "y": 470, "w": 640, "h": 2,
                     "points": [[480, 470], [1120, 470]],
                     "line": theme.get("accent_color") or "#B5381A", "line_width": 3},
        }
        raw = dict(presets.get(kind) or presets["text"])
        raw["id"] = prim_id
        raw["z"] = 500 + len(slide.get("scene_added") or [])
        self._push_undo()
        slide.setdefault("scene_added", []).append(raw)
        slide["edited"] = True
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        return prim_id

    @Slot(int, str, str, result=str)
    def duplicateScenePrimitive(self, index: int, prim_id: str, prim_json: str) -> str:
        if self._guard_not_running("nhân bản khối"):
            return ""
        slide = self._scene_slide(index)
        if slide is None:
            return ""
        try:
            raw = json.loads(prim_json or "{}")
        except Exception:
            return ""
        if not isinstance(raw, dict) or not raw.get("type"):
            return ""
        import time as _time
        new_id = f"u{int(_time.time() * 1000)}"
        raw = {k: v for k, v in raw.items() if k not in ("_lines", "font_substituted")}
        raw["id"] = new_id
        raw["x"] = float(raw.get("x") or 0) + 36
        raw["y"] = float(raw.get("y") or 0) + 36
        if raw.get("points"):
            raw["points"] = [[q[0] + 36, q[1] + 36] for q in raw["points"]]
        raw["z"] = float(raw.get("z") or 0) + 1
        self._push_undo()
        slide.setdefault("scene_added", []).append(raw)
        slide["edited"] = True
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        return new_id

    @Slot(int)
    def toggleSlideEditSelection(self, index: int) -> None:
        meta = dict(self._project.get("report_meta") or {})
        sel = list(meta.get("selected_slide_indices") or [])
        if index in sel:
            sel.remove(index)
        else:
            sel.append(index)
        meta["selected_slide_indices"] = sorted(set(sel))
        self._project["report_meta"] = meta
        self._autosave()
        self.currentProjectChanged.emit()

    @Slot()
    def selectAllSlidesForEdit(self) -> None:
        meta = dict(self._project.get("report_meta") or {})
        meta["selected_slide_indices"] = list(range(len(self.slidesList)))
        meta["slide_scope_expr"] = "all"
        self._project["report_meta"] = meta
        self._autosave()
        self.currentProjectChanged.emit()

    @Slot()
    def selectOnlyCurrentSlideForEdit(self) -> None:
        meta = dict(self._project.get("report_meta") or {})
        if self.slidesList:
            meta["selected_slide_indices"] = [self._selected_slide_index]
            meta["slide_scope_expr"] = str(self._selected_slide_index + 1)
        else:
            meta["selected_slide_indices"] = []
            meta["slide_scope_expr"] = ""
        self._project["report_meta"] = meta
        self._autosave()
        self.currentProjectChanged.emit()

    @Slot(str)
    def setAiPermission(self, perm: str) -> None:
        norm = normalize_permission(perm)
        meta = dict(self._project.get("report_meta") or {})
        meta["ai_permission"] = norm
        self._project["report_meta"] = meta
        self._autosave()
        self.currentProjectChanged.emit()

    @Slot(str, bool)
    def setDeckLock(self, lock_key: str, locked: bool) -> None:
        meta = dict(self._project.get("report_meta") or {})
        locks = normalize_locks(meta.get("deck_locks"))
        if lock_key in ("lock_logo", "lock_footer", "lock_header", "lock_colors", "lock_master"):
            locks[lock_key] = bool(locked)
            meta["deck_locks"] = locks
            self._project["report_meta"] = meta
            self._autosave()
            self.currentProjectChanged.emit()

    @Slot(int)
    def mergeSlideWithNext(self, index: int) -> None:
        if self._guard_not_running("gộp slide"):
            return
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict) or index + 1 >= len(plan.get("slides") or []):
            return
        self._push_undo()
        self._project["slide_plan"] = merge_slides(plan, index, index + 1)
        self._selected_slide_index = min(index, len(self._project["slide_plan"]["slides"]) - 1)
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status(f"Đã gộp Slide {index + 1} & {index + 2}.")

    @Slot(int)
    def splitCurrentSlide(self, index: int) -> None:
        if self._guard_not_running("tách slide"):
            return
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict) or not (0 <= index < len(plan.get("slides") or [])):
            return
        self._push_undo()
        self._project["slide_plan"] = split_slide(plan, index)
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status(f"Đã tách Slide {index + 1} thành 2 slide.")

    @Slot(int, str)
    def setSlideDiffDecision(self, slide_index: int, decision: str) -> None:
        if self._guard_not_running("duyệt diff"):
            return
        """Accept / Reject từng slide sau lượt chạy AI / Dịch (SPEC 14 & 15)."""
        if self._pending_before_plan is None or self._pending_proposed_plan is None:
            return
        dec = "reject" if str(decision).lower() == "reject" else "accept"
        self._diff_decisions[int(slide_index)] = dec
        self._push_undo()
        merged = apply_slide_diff_decisions(
            self._pending_before_plan, self._pending_proposed_plan, self._diff_decisions
        )
        self._project["slide_plan"] = merged
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self.liveDataChanged.emit()
        lbl = "Chấp nhận" if dec == "accept" else "Từ chối (giữ bản cũ)"
        self._set_status(f"Slide {slide_index + 1}: {lbl}.")

    @Slot(str)
    def decideAllSlideDiffs(self, decision: str) -> None:
        if self._guard_not_running("duyệt diff"):
            return
        if self._pending_before_plan is None or self._pending_proposed_plan is None:
            return
        dec = "reject" if str(decision).lower() == "reject" else "accept"
        total = len(self._pending_proposed_plan.get("slides") or [])
        for i in range(total):
            self._diff_decisions[i] = dec
        self._push_undo()
        self._project["slide_plan"] = apply_slide_diff_decisions(
            self._pending_before_plan, self._pending_proposed_plan, self._diff_decisions
        )
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self.liveDataChanged.emit()
        self._set_status("Đã áp dụng quyết định cho toàn bộ slide.")

    # ---------------------- SLOTS: DỊCH PPTX (SPEC 15) ----------------------

    @Slot(str, str)
    def setTranslateLanguages(self, source_lang: str, target_lang: str) -> None:
        if self._guard_not_running("đổi ngôn ngữ dịch"):
            return
        meta = dict(self._project.get("report_meta") or {})
        meta["translate_source_lang"] = (source_lang or "auto").strip().lower()
        meta["translate_target_lang"] = (target_lang or "").strip().lower()
        self._project["report_meta"] = meta
        self._autosave()
        self.currentProjectChanged.emit()

    @Slot(str, str, bool)
    def saveGlossaryConfig(self, glossary_lines: str, dnt_lines: str, save_global: bool = True) -> None:
        if self._guard_not_running("sửa Glossary"):
            return
        glossary: dict[str, str] = {}
        for ln in (glossary_lines or "").splitlines():
            if "=" in ln:
                k, v = ln.split("=", 1)
                if k.strip() and v.strip():
                    glossary[k.strip()] = v.strip()
        dnt = [ln.strip() for ln in (dnt_lines or "").splitlines() if ln.strip()]
        self._project["glossary"] = glossary
        self._project["do_not_translate"] = dnt
        self._autosave()
        if save_global:
            save_app_glossary(glossary, dnt)
            self._app_glossary_cache = None
        self.currentProjectChanged.emit()
        self._set_status(f"Đã lưu Glossary ({len(glossary)} thuật ngữ, {len(dnt)} cụm không dịch).")
        self.toastEmitted.emit("ok", "Đã lưu Glossary & danh sách không dịch.")

    @Slot()
    def startTranslation(self) -> None:
        if self._is_running or self._is_stopping:
            return
        validation = self.validateCurrentMode()
        if not validation.get("valid"):
            msg = str(validation.get("message") or "Thiếu thông tin bắt buộc cho chế độ Dịch tài liệu.")
            self._set_status(msg)
            self.toastEmitted.emit("warn", msg)
            return
        src_pptx = self._project.get("source_pptx")
        pptx_bytes, err_msg = resolve_source_pptx_bytes(src_pptx)
        if pptx_bytes is None:
            msg = err_msg or "Hãy mở một file .pptx (hoặc .zip chứa 1 PPTX) trước khi chạy Dịch tài liệu."
            self._set_status(msg)
            self.toastEmitted.emit("warn", msg)
            self.currentProjectChanged.emit()
            return
        meta = self._project.get("report_meta") or {}
        app_g, app_dnt = load_app_glossary()
        merged_g = dict(app_g)
        merged_g.update(self._project.get("glossary") or {})
        merged_dnt = list(dict.fromkeys(list(app_dnt) + list(self._project.get("do_not_translate") or [])))

        self._pre_run_slide_plan = copy.deepcopy(self._project.get("slide_plan"))
        self._run_project_id = str(self._project.get("id") or "")
        self._run_mode = "translate_pptx"
        self._is_running = True
        self._is_stopping = False
        self._current_step = "translate"
        self._live_stage_state = "building"
        self._live_step_label = f"Đang dịch {src_pptx.get('filename', 'deck.pptx')} → {str(meta.get('translate_target_lang') or 'en').upper()}"
        self._live_slide_summary = self._live_step_label
        self._live_active_skill = "Dịch PPTX"
        self._set_active_ai("Dịch", self._live_step_label)
        self._live_logs = [{"step": "translate", "message": f"Bắt đầu dịch PPTX: {src_pptx.get('filename', 'deck.pptx')}"}]
        self.runStateChanged.emit()
        self.liveDataChanged.emit()

        params = {
            "pptx_bytes": pptx_bytes,
            "filename": str(src_pptx.get("filename") or "deck.pptx"),
            "client": self._build_ai_client(),
            "model": self._config.model,
            "source_lang": str(meta.get("translate_source_lang") or "auto"),
            "target_lang": str(meta.get("translate_target_lang") or "en"),
            "selected_slide_indices": list(meta.get("selected_slide_indices") or []) or None,
            "scope_expr": str(meta.get("slide_scope_expr") or ""),
            "glossary": merged_g,
            "do_not_translate": merged_dnt,
            "user_prompt": self.userPrompt,
            "budget_config": copy.deepcopy(self._budget_cfg),
            "use_cache": True,
        }
        self._translate_worker = TranslateWorker(params, parent=self)
        self._translate_worker.logEmitted.connect(self._on_worker_log)
        self._translate_worker.finishedOk.connect(self._on_translate_ok)
        self._translate_worker.failed.connect(self._on_worker_failed)
        self._translate_worker.cancelled.connect(self._on_worker_cancelled)
        self._translate_worker.start()

    def _on_translate_ok(self, res: dict[str, Any]) -> None:
        if self._run_origin_mismatch():
            origin_id = self._run_project_id
            self._is_running = False
            self._is_stopping = False
            self._run_project_id = ""
            if isinstance(res.get("after_plan"), dict):
                try:
                    save_project(origin_id, {"slide_plan": res["after_plan"], "last_usage": res.get("usage") or {}})
                except Exception:
                    pass
            self.runStateChanged.emit()
            self._set_status("Dịch hoàn tất cho project gốc — đã lưu vào đúng project đó.")
            return
        self._is_running = False
        self._is_stopping = False
        self._current_step = "done"
        self._live_stage_state = "done"
        self._live_step_label = "Dịch hoàn tất"
        self._live_slide_summary = ""
        self._clear_active_ai_if_idle()
        self._last_translation_result = res
        self._pending_before_plan = copy.deepcopy(res.get("before_plan"))
        self._pending_proposed_plan = copy.deepcopy(res.get("after_plan"))
        self._diff_decisions = {}
        self._live_diff = list(res.get("diff") or [])
        self._live_usage = dict(res.get("usage") or {})

        if res.get("after_plan"):
            self._push_undo()
            self._project["slide_plan"] = res["after_plan"]
        warns = res.get("overflow_warnings") or []
        for w in warns:
            self._live_logs.append({"step": "overflow", "message": str(w.get("message") or "")})
        self._qa_report = {
            "engine": "translate_qc",
            "passed": len(warns) == 0,
            "score": max(65, 100 - len(warns) * 8),
            "summary": f"Dịch {res.get('source_lang', '').upper()}→{res.get('target_lang', '').upper()} hoàn tất ({res.get('cache_hits', 0)} cache hit, {len(warns)} cảnh báo tràn).",
            "issues": warns,
        }
        self._autosave()
        self.runStateChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self.liveDataChanged.emit()
        self._set_status(self._qa_report["summary"])
        self.toastEmitted.emit("ok", self._qa_report["summary"])

    # ---------------------- SLOTS: STYLE REFERENCE & CUSTOM THEME TỪ PPTX (SPEC 16) ----------------------

    @Slot(str, str, str)
    def analyzeThemeFromPptx(self, pptx_path_raw: str, custom_prompt: str = "", similarity: str = "strict") -> None:
        """Luồng chính Tạo theme tùy chỉnh từ file PPTX (hoặc ZIP chứa 1 PPTX) + prompt tùy chọn (0 file Office ghi ra đĩa)."""
        try:
            display_name, raw_bytes, _p = read_file_bytes_safe(_url_to_local_path(pptx_path_raw))
            ext = Path(display_name).suffix.lower()
            if ext == ".zip":
                pptx_display, pptx_bytes, _meta = extract_single_pptx_from_bytes(display_name, raw_bytes)
                target_files = [(str(_meta.get("original_filename") or "theme.pptx"), pptx_bytes)]
                is_pptx = True
                label_name = pptx_display
            else:
                target_files = [(display_name, raw_bytes)]
                is_pptx = ext == ".pptx"
                label_name = display_name
        except IngestError as exc:
            self.toastEmitted.emit("warn", exc.message)
            return

        clean_prompt = (custom_prompt or "").strip()
        use_ai = bool(clean_prompt) and bool(self._config.api_key or self._mock_transport is not None)
        self._is_analyzing_style = True
        self._set_active_ai(
            "Theme",
            f"Trích xuất & tinh chỉnh theme từ {label_name}" if use_ai else f"Trích xuất theme từ {label_name} (0 token)",
        )
        self.styleRefChanged.emit()
        self._set_status(
            f"Đang trích xuất theme từ '{label_name}' + tinh chỉnh theo prompt..."
            if (is_pptx and use_ai)
            else f"Đang trích xuất theme tất định từ '{label_name}' (0 token)..."
        )
        params = {
            "files": target_files,
            "similarity": similarity or "strict",
            "user_prompt": clean_prompt,
            "client": self._build_ai_client() if (use_ai or (not is_pptx and self._config.api_key)) else None,
            "model": self._config.model,
            "use_vision": (not is_pptx) and bool(self._config.api_key),
            "use_cache": True,
        }
        self._style_worker = StyleReferenceWorker(params, parent=self)
        self._style_worker.finishedOk.connect(self._on_style_ok)
        self._style_worker.failed.connect(self._on_style_failed)
        self._style_worker.start()

    @Slot("QVariantList", str)
    def analyzeStyleReferenceFiles(self, raw_paths: list[Any], similarity: str = "inspired") -> None:
        files: list[tuple[str, bytes]] = []
        errors: list[str] = []
        for raw in raw_paths:
            try:
                dname, raw_bytes, _p = read_file_bytes_safe(_url_to_local_path(raw))
                files.append((dname, raw_bytes))
            except IngestError as exc:
                errors.append(exc.message)
        if not files:
            self.toastEmitted.emit("warn", "; ".join(errors) if errors else "Chưa chọn ảnh, PPTX hoặc ZIP mẫu hợp lệ.")
            return
        self._is_analyzing_style = True
        self._set_active_ai("Style", "Phân tích Style Reference (Pillow / Vision)")
        self.styleRefChanged.emit()
        self._set_status("Đang phân tích Style Reference (Theme XML / Pillow / ZIP trong RAM)...")
        params = {
            "files": files,
            "similarity": similarity or "inspired",
            "user_prompt": self.userPrompt,
            "client": self._build_ai_client() if (self._config.api_key or self._mock_transport is not None) else None,
            "model": self._config.model,
            "use_vision": bool(self._config.api_key),
            "use_cache": True,
        }
        self._style_worker = StyleReferenceWorker(params, parent=self)
        self._style_worker.finishedOk.connect(self._on_style_ok)
        self._style_worker.failed.connect(self._on_style_failed)
        self._style_worker.start()

    def _on_style_ok(self, res_json: str) -> None:
        self._is_analyzing_style = False
        self._clear_active_ai_if_idle()
        data = json.loads(res_json)
        if isinstance(data.get("theme"), dict):
            data["wcag_summary"] = self._compute_wcag_summary(data["theme"])
        self._extracted_style_result = data

        # Cộng dồn token vào bộ đếm hiện có nếu có gọi AI (không phải cache hit)
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        tot_tok = int(usage.get("total_tokens") or 0)
        if tot_tok > 0 and not data.get("cache_hit"):
            prompt_tok = int(usage.get("prompt_tokens") or 0)
            comp_tok = int(usage.get("completion_tokens") or 0)
            prev = dict(self._live_usage or {})
            self._live_usage = {
                "prompt_tokens": int(prev.get("prompt_tokens") or 0) + prompt_tok,
                "completion_tokens": int(prev.get("completion_tokens") or 0) + comp_tok,
                "total_tokens": int(prev.get("total_tokens") or 0) + tot_tok,
                "is_estimated": bool(usage.get("is_estimated", False)),
                "usage_label": "API thực tế" if not usage.get("is_estimated") else "Ước lượng",
                "mode": "custom_theme_pptx",
            }
            updated_prj = append_usage_history(
                self._project["id"],
                {
                    "prompt_tokens": prompt_tok,
                    "completion_tokens": comp_tok,
                    "total_tokens": tot_tok,
                    "mode": "custom_theme_pptx",
                    "model": self._config.model,
                    "usage_label": self._live_usage["usage_label"],
                },
            )
            self._project["usage_history"] = updated_prj.get("usage_history", [])
            self._project["last_usage"] = self._live_usage
            self.liveDataChanged.emit()

        self.styleRefChanged.emit()
        cache_tag = " [CACHE HIT]" if data.get("cache_hit") else ""
        notice = str(data.get("vision_notice") or "Đã trích xuất theme mẫu.")
        self._set_status(f"Theme từ PPTX/Style{cache_tag}: {notice}")
        self.toastEmitted.emit("ok", f"Đã phân tích theme{cache_tag}.")

    def _on_style_failed(self, err: str) -> None:
        self._is_analyzing_style = False
        self._clear_active_ai_if_idle()
        self.styleRefChanged.emit()
        self._set_status(f"Lỗi phân tích theme: {err}")
        self.toastEmitted.emit("error", err)

    @Slot(str, str)
    def updateExtractedStyleField(self, field: str, value: str) -> None:
        """Chỉnh sửa trực tiếp các token cơ bản (màu nền/bề mặt/chữ/accent/font/cỡ chữ/bo góc/tên) & cập nhật preview."""
        theme = self._extracted_style_result.get("theme")
        if not isinstance(theme, dict):
            return
        color_fields = (
            "bg_color",
            "surface_color",
            "surface_alt_color",
            "border_color",
            "text_color",
            "muted_color",
            "accent_color",
        )
        str_fields = ("name", "tagline", "font_family", "title_font_family", "mono_font", "footer_position", "logo_position")
        int_fields = {
            "base_font_size": (10, 18),
            "title_font_size": (14, 32),
            "corner_radius": (0, 16),
        }

        val = (value or "").strip()
        if field in color_fields:
            if not val:
                return
            if not val.startswith("#"):
                val = "#" + val
            if len(val) != 7:
                return
            try:
                int(val[1:], 16)
            except ValueError:
                return
            val = val.upper()
            old_accent = str(theme.get("accent_color") or "").upper()
            theme[field] = val
            if field == "bg_color":
                theme["is_light"] = relative_luminance(val) > 0.42
            if field == "accent_color":
                pal = list(theme.get("chart_palette") or [])
                if pal and pal[0].upper() == old_accent:
                    pal[0] = val
                    theme["chart_palette"] = pal
        elif field in str_fields:
            if field not in ("footer_position", "logo_position") and not val:
                return
            theme[field] = val
            if field == "font_family":
                theme["title_font_family"] = val
        elif field in int_fields:
            try:
                lo, hi = int_fields[field]
                theme[field] = max(lo, min(hi, int(round(float(val)))))
            except (TypeError, ValueError):
                return
        elif field == "is_light":
            theme["is_light"] = val.lower() in ("true", "1", "yes", "light")
        else:
            return

        before = self._extracted_style_result.get("before_theme")
        if isinstance(before, dict):
            self._extracted_style_result["token_diff"] = compute_theme_token_diff(before, theme)
        self._extracted_style_result["theme"] = theme
        self._extracted_style_result["theme_json"] = export_theme_json(theme)
        self._extracted_style_result["wcag_summary"] = self._compute_wcag_summary(theme)
        self.styleRefChanged.emit()

    @Slot()
    def autoFixExtractedContrast(self) -> None:
        """Kiểm tra và tự sửa cặp chữ/nền & accent fail WCAG AA cho theme đang chỉnh."""
        theme = self._extracted_style_result.get("theme")
        if not isinstance(theme, dict):
            return
        repaired, fixes = ensure_theme_wcag_contrast(theme)
        self._extracted_style_result["theme"] = repaired
        self._extracted_style_result["theme_json"] = export_theme_json(repaired)
        self._extracted_style_result["wcag_summary"] = self._compute_wcag_summary(repaired)
        before = self._extracted_style_result.get("before_theme")
        if isinstance(before, dict):
            self._extracted_style_result["token_diff"] = compute_theme_token_diff(before, repaired)
        self.styleRefChanged.emit()
        if fixes:
            self.toastEmitted.emit("ok", f"Đã tự sửa {len(fixes)} cặp màu đạt chuẩn WCAG AA (>= 4.5:1).")
        else:
            self.toastEmitted.emit("ok", "Tất cả cặp màu đều đã đạt chuẩn WCAG AA (>= 4.5:1).")

    @Slot(str)
    def loadThemeForEditing(self, theme_id: str) -> None:
        """Nạp 1 theme (tùy chỉnh hoặc tích hợp) vào trình chỉnh sửa & preview KPI/Chart/Table."""
        resolved = resolve_theme(theme_id)
        self._extracted_style_result = {
            "ok": True,
            "source_kind": resolved.get("source_kind", "custom"),
            "source_filename": resolved.get("source_filename", ""),
            "ai_refined": False,
            "vision_used": False,
            "vision_notice": f"Đang chỉnh sửa token của theme '{resolved.get('name', theme_id)}'.",
            "theme": copy.deepcopy(resolved),
            "before_theme": copy.deepcopy(resolved),
            "token_diff": [],
            "extraction_report": {"extracted": [], "missing": [], "contrast_fixes": []},
            "theme_json": export_theme_json(resolved),
            "wcag_summary": self._compute_wcag_summary(resolved),
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "is_estimated": False},
        }
        self.styleRefChanged.emit()

    @Slot()
    def applyExtractedStyle(self) -> None:
        theme = self._extracted_style_result.get("theme")
        if not isinstance(theme, dict):
            return
        repaired, _fixes = ensure_theme_wcag_contrast(theme)
        self._project["theme"] = copy.deepcopy(repaired)
        if isinstance(self._project.get("slide_plan"), dict):
            self._project["slide_plan"]["theme"] = copy.deepcopy(repaired)
        settings = dict(self._project.get("report_settings") or ReportSettings().to_dict())
        settings["theme_id"] = repaired.get("id", "custom-theme")
        settings["bg_color"] = ""
        settings["accent_color"] = ""
        self._project["report_settings"] = ReportSettings.from_dict(settings).to_dict()
        self._scene_cache.clear()
        self._scene_revision += 1
        self._autosave()
        self.settingsChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status(f"Đã áp dụng theme: {repaired.get('name', 'Theme tùy chỉnh')}")
        self.toastEmitted.emit("ok", f"Đã áp dụng theme '{repaired.get('name', 'Theme tùy chỉnh')}'.")

    @Slot(str)
    def saveExtractedStyleAsTheme(self, custom_name: str = "") -> None:
        theme = self._extracted_style_result.get("theme")
        if not isinstance(theme, dict):
            return
        to_save = copy.deepcopy(theme)
        clean_name = (custom_name or "").strip()
        if clean_name:
            to_save["name"] = clean_name
            if not to_save.get("custom"):
                slug = "".join(c if (c.isalnum() or c in "-_") else "_" for c in clean_name.lower()).strip("_-")[:36]
                if slug:
                    to_save["id"] = f"custom_{slug}"
        saved = save_custom_theme(to_save)
        self._extracted_style_result["theme"] = copy.deepcopy(saved)
        self._extracted_style_result["theme_json"] = export_theme_json(saved)
        self._extracted_style_result["wcag_summary"] = self._compute_wcag_summary(saved)
        self.styleRefChanged.emit()
        self.settingsChanged.emit()
        self._set_status(f"Đã lưu theme '{saved['name']}' vào thư viện theme tùy chỉnh.")
        self.toastEmitted.emit("ok", f"Đã lưu theme '{saved['name']}'.")

    @Slot(str)
    def duplicateThemeById(self, theme_id: str) -> None:
        try:
            cloned = duplicate_custom_theme(theme_id)
            self.settingsChanged.emit()
            self.loadThemeForEditing(cloned["id"])
            self._set_status(f"Đã nhân bản theme thành '{cloned['name']}'.")
            self.toastEmitted.emit("ok", f"Đã nhân bản theme '{cloned['name']}'.")
        except Exception as exc:
            self.toastEmitted.emit("error", f"Lỗi nhân bản theme: {exc}")

    @Slot(str)
    def deleteCustomThemeById(self, theme_id: str) -> None:
        if delete_custom_theme(theme_id):
            cur_id = str((self._project.get("theme") or {}).get("id") or "")
            if cur_id == theme_id:
                self.selectTheme("editorial-executive")
            ex_theme = self._extracted_style_result.get("theme")
            if isinstance(ex_theme, dict) and ex_theme.get("id") == theme_id:
                self._extracted_style_result = {}
                self.styleRefChanged.emit()
            self.settingsChanged.emit()
            self._set_status("Đã xóa theme tùy chỉnh.")
            self.toastEmitted.emit("info", "Đã xóa theme tùy chỉnh.")
        else:
            self.toastEmitted.emit("warn", "Chỉ xóa được theme tùy chỉnh (theme tích hợp luôn được giữ nguyên).")

    def _write_export_text(
        self, path_raw: Any, text: str, *, encoding: str = "utf-8", label: str = "tệp"
    ) -> Optional[Path]:
        """Ghi tệp xuất qua chuẩn hóa chung; lỗi nêu đường dẫn đã hiểu + nguyên nhân thật."""
        norm = _url_to_local_path(path_raw)
        if not norm:
            self.toastEmitted.emit("error", f"Chưa nhận được đường dẫn để xuất {label}.")
            return None
        target = Path(norm)
        try:
            if target.exists() and target.is_dir():
                raise IsADirectoryError(21, "Is a directory", norm)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding=encoding)
        except OSError as exc:
            msg = format_os_error_vi(exc, target.name or norm, action="ghi", path=norm)
            self._set_status(msg)
            self.toastEmitted.emit("error", msg)
            return None
        return target

    @Slot(str, str)
    def exportThemeByIdTo(self, theme_id: str, path_raw: str) -> None:
        if theme_id == "__extracted__" and isinstance(self._extracted_style_result.get("theme"), dict):
            src_theme = self._extracted_style_result["theme"]
        elif theme_id:
            src_theme = resolve_theme(theme_id)
        else:
            src_theme = self.activeSlideTheme
        target = self._write_export_text(path_raw, export_theme_json(src_theme), label="theme.json")
        if target is None:
            return
        self._set_status(f"Đã xuất theme.json: {target}")
        self.toastEmitted.emit("ok", f"Đã xuất {target.name}")

    @Slot(str)
    def exportCurrentThemeJsonTo(self, path_raw: str) -> None:
        self.exportThemeByIdTo("", path_raw)

    @Slot(str)
    def importThemeJsonFrom(self, path_raw: str) -> None:
        norm = _url_to_local_path(path_raw)
        src = Path(norm)
        try:
            _dname, raw_bytes, src = read_file_bytes_safe(norm)
            loaded = import_theme_json(raw_bytes.decode("utf-8-sig"))
            saved = save_custom_theme(loaded)
            self._extracted_style_result = {
                "ok": True,
                "source_kind": "theme_json",
                "source_filename": src.name,
                "ai_refined": False,
                "vision_used": False,
                "vision_notice": f"Đã nhập theme từ {src.name}.",
                "theme": copy.deepcopy(saved),
                "before_theme": copy.deepcopy(saved),
                "token_diff": [],
                "extraction_report": {"extracted": [f"Nhập toàn bộ token từ {src.name}"], "missing": [], "contrast_fixes": []},
                "theme_json": export_theme_json(saved),
                "wcag_summary": self._compute_wcag_summary(saved),
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "is_estimated": False},
            }
            self.applyExtractedStyle()
            self.styleRefChanged.emit()
        except IngestError as exc:
            self.toastEmitted.emit("error", f"Lỗi nhập theme.json: {exc.message}")
        except Exception as exc:
            self.toastEmitted.emit(
                "error", f"Lỗi nhập theme.json từ '{norm or path_raw}': {exc}"
            )

    # ---------------------- SLOTS: PROMPT PRESETS (SPEC 17) ----------------------

    @Slot(str, str)
    def saveCustomPromptPreset(self, name: str, prompt: str) -> None:
        try:
            save_prompt_preset(name, prompt, mode=self.reportMode)
            self.promptPresetsChanged.emit()
            self.toastEmitted.emit("ok", f"Đã lưu mẫu lệnh '{name}'.")
        except ValueError as exc:
            self.toastEmitted.emit("warn", str(exc))

    @Slot(str)
    def deleteCustomPromptPreset(self, preset_id: str) -> None:
        if delete_prompt_preset(preset_id):
            self.promptPresetsChanged.emit()

    # ---------------------- SLOTS: AGENT SKILLS MANAGER (SPEC 20) ----------------------

    @Slot("QVariantList")
    def importSkillPaths(self, raw_paths: list[Any]) -> None:
        paths = _url_list_to_local_paths(raw_paths)
        imported, errors = import_skill_files(paths)
        self.skillsChanged.emit()
        if imported:
            self._set_status(f"Đã import {len(imported)} skill .md vào thư mục người dùng.")
            self.toastEmitted.emit("ok", f"Import thành công {len(imported)} skill.")
        if errors:
            self.toastEmitted.emit("warn", "; ".join(errors))

    @Slot(str, bool)
    def toggleSkillEnabled(self, skill_id: str, enabled: bool) -> None:
        set_skill_enabled(skill_id, enabled)
        self.skillsChanged.emit()

    @Slot(str, str)
    def setSkillAssignment(self, slot_key: str, skill_id: str) -> None:
        """Chọn kỹ năng theo loại slide / chức năng và lưu bền vững vào config.json."""
        key = str(slot_key or "").strip().lower()
        sid = str(skill_id or "").strip()
        if key not in DEFAULT_SKILL_ASSIGNMENTS or not sid:
            return
        updated = dict(DEFAULT_SKILL_ASSIGNMENTS)
        updated.update(self._config.skill_assignments or {})
        updated[key] = sid
        self._config = save_config(skill_assignments=updated)
        self.skillsChanged.emit()
        self.configChanged.emit()
        self._set_status(f"Đã gán kỹ năng '{sid}' cho nhóm '{key}'.")

    @Slot()
    def resetSkillAssignments(self) -> None:
        """Khôi phục ánh xạ 5 kỹ năng mặc định theo từng bước/loại slide."""
        self._config = save_config(skill_assignments=dict(DEFAULT_SKILL_ASSIGNMENTS))
        self.skillsChanged.emit()
        self.configChanged.emit()
        self._set_status("Đã khôi phục 5 kỹ năng mặc định.")
        self.toastEmitted.emit("info", "Đã đặt lại 5 kỹ năng mặc định.")

    @Slot(str, int)
    def updateSkillPriority(self, skill_id: str, priority: int) -> None:
        set_skill_priority(skill_id, priority)
        self.skillsChanged.emit()

    @Slot(str, result=str)
    def getSkillRawMarkdown(self, skill_id: str) -> str:
        sk = get_skill_by_id(skill_id)
        return (sk.raw_markdown or sk.content) if sk else ""

    @Slot(str, str)
    def saveEditedSkill(self, skill_id: str, raw_markdown: str) -> None:
        try:
            save_skill_edit(skill_id, raw_markdown)
            self.skillsChanged.emit()
            self.toastEmitted.emit("ok", "Đã lưu chỉnh sửa skill.")
        except Exception as exc:
            self.toastEmitted.emit("error", str(exc))

    @Slot(str)
    def duplicateSkillById(self, skill_id: str) -> None:
        try:
            duplicate_skill(skill_id)
            self.skillsChanged.emit()
            self.toastEmitted.emit("ok", "Đã nhân bản skill.")
        except Exception as exc:
            self.toastEmitted.emit("error", str(exc))

    @Slot(str)
    def deleteUserSkillById(self, skill_id: str) -> None:
        if delete_skill(skill_id):
            self.skillsChanged.emit()
            self.toastEmitted.emit("info", "Đã xóa skill người dùng.")
        else:
            self.toastEmitted.emit("warn", "Chỉ xóa được skill do người dùng nạp (skill tích hợp chỉ bật/tắt).")

    @Slot(str, str)
    def exportSkillTo(self, skill_id: str, path_raw: str) -> None:
        try:
            _fname, raw_md = export_skill_markdown(skill_id)
        except Exception as exc:
            self.toastEmitted.emit("error", str(exc))
            return
        target = self._write_export_text(path_raw, raw_md, label="skill .md")
        if target is not None:
            self.toastEmitted.emit("ok", f"Đã xuất skill ra {target.name}")

    @Slot()
    def runLocalCodeQc(self) -> None:
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict):
            return
        refs = [str(r.get("content") or "") for r in (self._project.get("references") or []) if r.get("enabled", True)]
        if self._project.get("free_text"):
            refs.append(str(self._project["free_text"]))
        settings = ReportSettings.from_dict(self._project.get("report_settings"))
        rep = run_code_qc(plan, source_texts=refs, speaker_notes_enabled=settings.speaker_notes_enabled)
        self._push_undo()
        self._project["slide_plan"] = rep["revised_slide_plan"]
        self._qa_report = {k: v for k, v in rep.items() if k != "revised_slide_plan"}
        self._project["last_qa"] = self._qa_report
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self.liveDataChanged.emit()
        self._set_status(rep["summary"])
        self.toastEmitted.emit("ok", rep["summary"])

    # ---------------------- SLOTS: DEMO & PIPELINE LIVE VIEW ----------------------

    @Slot()
    def generateDemoPlan(self) -> None:
        if self._guard_not_running("tạo khung mẫu"):
            return
        self._push_undo()
        meta = self._project.get("report_meta") or {}
        settings = ReportSettings.from_dict(self._project.get("report_settings"))
        demo = build_demo_slide_plan(
            template_id=self.templateId,
            title=str(meta.get("title") or ""),
            objective=str(meta.get("objective") or ""),
            audience=str(meta.get("audience") or ""),
            slide_count=settings.target_slide_count,
            source_text=str(self._project.get("free_text") or ""),
            theme=self.activeSlideTheme,
        )
        self._project["slide_plan"] = demo
        self._selected_slide_index = 0
        self._autosave()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self._set_status("Đã tạo khung báo cáo DỮ LIỆU MẪU offline (0 token).")
        self.toastEmitted.emit("ok", "Đã tạo khung báo cáo DỮ LIỆU MẪU.")

    @Slot(bool, bool)
    def startPipeline(self, stop_after_outline: bool = False, allow_over_budget: bool = False) -> None:
        if self._is_running or self._is_stopping:
            return
        validation = self.validateCurrentMode()
        if not validation.get("valid"):
            msg = str(validation.get("message") or "Thiếu dữ liệu đầu vào cho chế độ hiện tại.")
            self._set_status(msg)
            self.toastEmitted.emit("warn", msg)
            return
        self._recompute_token_estimate()
        if self._token_estimate.get("exceeds_budget") and not allow_over_budget and not self._budget_cfg.allow_over_budget:
            warn_msg = " ".join(self._token_estimate.get("warnings") or ["Ước tính vượt trần ngân sách token."])
            self._set_status(f"Đã chặn an toàn: {warn_msg}")
            self.toastEmitted.emit("warn", warn_msg)
            return

        self._launch_pipeline_worker(
            stop_after_outline=stop_after_outline,
            approved_outline=None,
            allow_over_budget=allow_over_budget,
        )

    @Slot(str)
    def approveOutlineAndContinue(self, edited_outline: str) -> None:
        if self._is_running or self._is_stopping:
            return
        self._outline_draft = edited_outline
        self._awaiting_outline_approval = False
        self.liveDataChanged.emit()
        self._launch_pipeline_worker(
            stop_after_outline=False,
            approved_outline=edited_outline,
            allow_over_budget=self._budget_cfg.allow_over_budget,
        )

    def _launch_pipeline_worker(
        self,
        *,
        stop_after_outline: bool,
        approved_outline: Optional[str],
        allow_over_budget: bool,
    ) -> None:
        meta = self._project.get("report_meta") or {}
        settings = ReportSettings.from_dict(self._project.get("report_settings"))
        bcfg = copy.deepcopy(self._budget_cfg)
        bcfg.allow_over_budget = bool(allow_over_budget or self._budget_cfg.allow_over_budget)

        self._pre_run_slide_plan = copy.deepcopy(self._project.get("slide_plan"))
        self._run_project_id = str(self._project.get("id") or "")
        self._run_mode = self.reportMode
        self._is_running = True
        self._is_stopping = False
        self._current_step = "starting"
        self._current_processing_slide = -1
        self._live_stage_state = "analysis"
        self._live_step_label = "Phân tích yêu cầu & chuẩn bị ngữ cảnh"
        self._live_slide_summary = ""
        self._live_active_skill = ""
        self._live_partial = {}
        self._live_changed_blocks = []
        self._live_expected_total = 0
        self._live_draft_titles = []
        self._live_stage_preview = ""
        self._live_cleared_demo = False
        self._live_finalized_indices = set()
        self._set_active_ai(feature_label_for(self.reportMode), self._live_step_label)
        if not approved_outline:
            self._live_logs = []
            self._live_diff = []
        self._awaiting_outline_approval = False
        self.runStateChanged.emit()
        self.liveDataChanged.emit()
        self._set_status("Đang phân tích yêu cầu…")

        params = {
            "client": self._build_ai_client(),
            "model": self._config.model,
            "cheap_model": self._config.cheap_model,
            "temperature": self._config.temperature,
            "max_tokens": self._config.max_tokens,
            "mode": self.reportMode,
            "optimization_mode": self.optimizationMode,
            "creativity_level": self.creativityLevel,
            "template_id": self.templateId,
            "title": str(meta.get("title") or self._project.get("name") or ""),
            "objective": str(meta.get("objective") or ""),
            "audience": str(meta.get("audience") or ""),
            "tone": str(meta.get("tone") or ""),
            "slide_count": settings.target_slide_count,
            "theme": self.activeSlideTheme,
            "references": list(self._project.get("references") or []),
            "free_text": str(self._project.get("free_text") or ""),
            "user_prompt": self.userPrompt,
            "existing_slide_plan": copy.deepcopy(self._project.get("slide_plan"))
            if self.reportMode == "edit_pptx"
            else None,
            "selected_slide_indices": list(meta.get("selected_slide_indices") or [])
            if self.reportMode == "edit_pptx"
            else None,
            "scope_expr": str(meta.get("slide_scope_expr") or ""),
            "edit_instructions": str(meta.get("edit_instructions") or ""),
            "ai_permission": str(meta.get("ai_permission") or "layout"),
            "edit_regions": list(meta.get("edit_regions") or []) or None,
            "deck_locks": meta.get("deck_locks"),
            "stop_after_outline": stop_after_outline,
            "approved_outline": approved_outline,
            "prior_outputs": copy.deepcopy(self._pending_outline_outputs) if approved_outline else None,
            "budget_config": bcfg,
            "skill_assignments": dict(self._config.skill_assignments or {}),
            "slide_progress_delay": self._slide_progress_delay,
            "use_cache": True,
        }

        self._pipeline_worker = PipelineWorker(params, parent=self)
        self._pipeline_worker.logEmitted.connect(self._on_worker_log)
        self._pipeline_worker.stepStarted.connect(self._on_worker_step_started)
        self._pipeline_worker.stepCompleted.connect(self._on_worker_step_completed)
        self._pipeline_worker.slideProgress.connect(self._on_worker_slide_progress)
        self._pipeline_worker.livePartial.connect(self._on_worker_live_partial)
        self._pipeline_worker.diffReady.connect(self._on_worker_diff)
        self._pipeline_worker.usageUpdated.connect(self._on_worker_usage)
        self._pipeline_worker.outlineReady.connect(self._on_worker_outline_ready)
        self._pipeline_worker.budgetExceeded.connect(self._on_worker_budget_exceeded)
        self._pipeline_worker.finishedOk.connect(self._on_worker_finished)
        self._pipeline_worker.failed.connect(self._on_worker_failed)
        self._pipeline_worker.cancelled.connect(self._on_worker_cancelled)
        self._pipeline_worker.start()

    @Slot()
    def stopPipeline(self) -> None:
        if self._is_stopping:
            return
        stopped_any = False
        if self._pipeline_worker and self._pipeline_worker.isRunning():
            self._pipeline_worker.request_stop()
            stopped_any = True
        if self._translate_worker and self._translate_worker.isRunning():
            self._translate_worker.request_stop()
            stopped_any = True
        if self._video_worker and self._video_worker.isRunning():
            self._video_worker.request_stop()
            stopped_any = True
        if self._quiz_worker and self._quiz_worker.isRunning():
            self._quiz_worker.request_stop()
            stopped_any = True
        if stopped_any or self._is_running:
            self._is_stopping = True
            self._live_stage_state = "stopping"
            self._live_step_label = "Đang dừng…"
            self._active_ai_step = "Đang dừng…"
            self.runStateChanged.emit()
            self._set_status("Đang dừng…")

    def _on_worker_log(self, step: str, message: str) -> None:
        self._live_logs.append({"step": step, "message": message})
        if len(self._live_logs) > 250:
            self._live_logs = self._live_logs[-250:]
        self.liveDataChanged.emit()

    def _on_worker_step_started(self, step: str, payload_or_label: str) -> None:
        if self._is_stopping:
            return
        label = payload_or_label
        skill_name = ""
        phase = "building" if step in ("designer", "qa") else "analysis"
        try:
            parsed = json.loads(payload_or_label)
            if isinstance(parsed, dict):
                label = str(parsed.get("label") or step)
                skill_name = str(parsed.get("skill_name") or parsed.get("skill") or "")
                phase = str(parsed.get("phase") or phase)
        except (ValueError, TypeError):
            pass

        self._current_step = step
        self._live_stage_state = phase
        self._live_step_label = label or step
        self._live_active_skill = skill_name
        if phase == "analysis":
            self._current_processing_slide = -1
            self._live_slide_summary = ""
        step_banner = f"{self._live_step_label}" + (f" · {skill_name}" if skill_name else "")
        self._set_active_ai(feature_label_for(self.reportMode), step_banner)
        self.runStateChanged.emit()
        self._set_status(step_banner)

    def _on_worker_step_completed(self, step: str, payload_json: str) -> None:
        if self._is_stopping:
            return
        data = json.loads(payload_json)
        sp = data.get("slide_plan")
        if isinstance(sp, dict) and isinstance(sp.get("slides"), list) and len(sp["slides"]) > 0:
            self._push_undo()
            self._project["slide_plan"] = sp
            self._selected_slide_index = min(
                max(0, self._selected_slide_index), len(sp["slides"]) - 1
            )
            self._autosave()
            self.slidesChanged.emit()
            self.selectedSlideChanged.emit()

    def _on_worker_slide_progress(self, slide_index: int, total: int, payload_json: str) -> None:
        if self._is_stopping:
            return
        self._live_stage_state = "building"
        self._current_processing_slide = slide_index
        try:
            raw = json.loads(payload_json)
            if isinstance(raw, dict) and isinstance(raw.get("slide"), dict):
                slide_obj = raw["slide"]
                step_name = str(raw.get("step") or "designer")
                skill_label = str(raw.get("skill_label") or self._live_active_skill)
                summary = str(raw.get("summary") or "")
            else:
                slide_obj = raw if isinstance(raw, dict) else {}
                step_name = "designer"
                skill_label = self._live_active_skill
                summary = ""

            plan = self._project.get("slide_plan")
            if not isinstance(plan, dict):
                plan = {
                    "title": self._project.get("name", "Báo cáo"),
                    "subtitle": "",
                    "theme": self.activeSlideTheme,
                    "slides": [],
                }
                self._project["slide_plan"] = plan

            # Khi dựng mới bộ slide (Tạo từ mô tả / Tạo từ file), làm sạch danh sách demo cũ ngay từ Slide 1
            is_create = self.reportMode in ("create_from_text", "create_from_files")
            if is_create and step_name == "designer" and slide_index == 0 and not self._live_cleared_demo:
                plan["slides"] = [slide_obj]
                self._live_cleared_demo = True
            else:
                if not isinstance(plan.get("slides"), list):
                    plan["slides"] = []
                while len(plan["slides"]) <= slide_index:
                    plan["slides"].append({})
                plan["slides"][slide_index] = slide_obj
            if step_name == "designer":
                self._live_finalized_indices.add(slide_index)

            tot_eff = max(total, len(plan["slides"]))
            self._live_expected_total = max(self._live_expected_total, tot_eff)
            if isinstance(raw, dict) and raw.get("changed_blocks"):
                self._live_changed_blocks = list(raw["changed_blocks"])
            title_txt = str(slide_obj.get("title") or f"Slide {slide_index + 1}")
            layout_tag = str(slide_obj.get("layout") or "agenda").upper()
            verb = "Kiểm định" if step_name == "qa" else "Đang dựng"
            self._live_step_label = f"{verb} Slide {slide_index + 1}/{tot_eff} · {layout_tag}"
            self._live_slide_summary = summary or f"Slide {slide_index + 1}/{tot_eff} [{layout_tag}] {title_txt}"
            self._live_active_skill = skill_label
            self._set_active_ai(
                feature_label_for(self.reportMode),
                f"{self._live_slide_summary}" + (f" · {skill_label}" if skill_label else ""),
            )
            # Live View tự bám theo slide đang dựng/chỉnh sửa theo thời gian thực
            self._selected_slide_index = slide_index
            self._autosave()
            self.slidesChanged.emit()
            self.selectedSlideChanged.emit()
            self.runStateChanged.emit()
        except Exception:
            self.runStateChanged.emit()

    def _on_worker_live_partial(self, payload_json: str) -> None:
        """Tiến độ stream thời gian thực ở cả bước Phân tích/Viết lẫn bước Dựng slide."""
        if self._is_stopping:
            return
        try:
            data = json.loads(payload_json)
        except (ValueError, TypeError):
            return
        self._live_partial = data if isinstance(data, dict) else {}
        total = int(self._live_partial.get("total_slides") or 0)
        if total:
            self._live_expected_total = max(self._live_expected_total, total)
        idx = int(self._live_partial.get("slide_index", -1))
        step_name = str(self._live_partial.get("step") or "").lower()
        draft_titles = self._live_partial.get("draft_titles")
        if isinstance(draft_titles, list) and draft_titles:
            self._live_draft_titles = [str(t).strip() for t in draft_titles if str(t).strip()][:8]
        stage_preview = str(self._live_partial.get("stage_preview") or "").strip()
        if stage_preview:
            self._live_stage_preview = stage_preview
        elif self._live_partial.get("thinking"):
            rc = int(self._live_partial.get("reasoning_chars") or 0)
            self._live_stage_preview = f"AI đang suy luận cấu trúc ({rc:,} ký tự)…" if rc else "AI đang suy luận cấu trúc…"
        elif self._live_partial.get("chars"):
            ch = int(self._live_partial.get("chars") or 0)
            lbl_s = {"planner": "Đang lập dàn ý", "writer": "Đang viết nội dung", "designer": "Đang sinh bố cục"}.get(step_name, "Đang nhận dữ liệu")
            self._live_stage_preview = f"{lbl_s} ({ch:,} ký tự)…"

        if idx >= 0:
            self._live_stage_state = "building"
            self._current_processing_slide = idx
            title = str(self._live_partial.get("title") or "")
            layout = str(self._live_partial.get("layout") or "").upper()
            blocks = self._live_partial.get("blocks") or []
            self._live_step_label = (
                f"AI đang dựng Slide {idx + 1}/{max(total, idx + 1)}"
                + (f" · {layout}" if layout else ""))
            self._live_slide_summary = (
                (title + " · " if title else "")
                + ("khối đã thấy: " + ", ".join(blocks) if blocks else "đang nhận dữ liệu…"))
            self._live_changed_blocks = list(blocks)
            # Đẩy ngay draft_slide lên sân khấu Live View khi đang tạo mới (không hiện slide demo cũ!)
            draft_slide = self._live_partial.get("draft_slide")
            is_create = self.reportMode in ("create_from_text", "create_from_files")
            if is_create and isinstance(draft_slide, dict) and idx not in self._live_finalized_indices:
                plan = self._project.get("slide_plan")
                if not isinstance(plan, dict):
                    plan = {"title": self._project.get("name", "Báo cáo"), "subtitle": "", "theme": self.activeSlideTheme, "slides": []}
                    self._project["slide_plan"] = plan
                if not self._live_cleared_demo:
                    plan["slides"] = []
                    self._live_cleared_demo = True
                if not isinstance(plan.get("slides"), list):
                    plan["slides"] = []
                while len(plan["slides"]) <= idx:
                    plan["slides"].append({})
                plan["slides"][idx] = draft_slide
                self._selected_slide_index = idx
                self._scene_revision += 1
                self.selectedSlideChanged.emit()
        elif self._live_stage_state == "analysis":
            if self._live_draft_titles:
                self._live_slide_summary = f"Đã phác thảo {len(self._live_draft_titles)} mục: {self._live_draft_titles[-1]}"
            elif self._live_stage_preview:
                self._live_slide_summary = self._live_stage_preview
        self.liveDataChanged.emit()
        self.runStateChanged.emit()
        self.slidesChanged.emit()

    def _on_worker_diff(self, diff_json: str) -> None:
        try:
            self._live_diff = json.loads(diff_json)
            self.liveDataChanged.emit()
        except Exception:
            pass

    def _on_worker_usage(self, usage_json: str) -> None:
        try:
            self._live_usage = json.loads(usage_json)
            self.liveDataChanged.emit()
        except Exception:
            pass

    def _on_worker_outline_ready(self, outline: str) -> None:
        self._outline_draft = outline
        self._awaiting_outline_approval = True
        self.liveDataChanged.emit()

    def _on_worker_finished(self, result_json: str) -> None:
        result = json.loads(result_json)
        if self._run_origin_mismatch():
            # Kết quả thuộc project gốc: lưu vào đúng project đó, không đè project đang mở.
            origin_id = self._run_project_id
            self._is_running = False
            self._is_stopping = False
            self._run_project_id = ""
            plan = result.get("slide_plan")
            if isinstance(plan, dict) and plan.get("slides"):
                try:
                    save_project(origin_id, {"slide_plan": plan, "last_qa": result.get("qa"), "last_usage": result.get("usage") or {}})
                except Exception:
                    pass
            self.runStateChanged.emit()
            self._set_status("AI hoàn tất cho project gốc — đã lưu vào đúng project đó, không đè project đang mở.")
            return
        self._is_running = False
        self._is_stopping = False
        self._current_processing_slide = -1
        self._clear_active_ai_if_idle()

        if result.get("usage"):
            self._live_usage = result["usage"]
            # Cập nhật hệ số hiệu chỉnh heuristic nếu có
            cal = self._live_usage.get("calibration_factor")
            if isinstance(cal, (int, float)):
                self._budget_cfg.calibration_factor = float(cal)
                self._config = save_config(budget=self._budget_cfg.to_dict())
            updated_prj = append_usage_history(self._project["id"], self._live_usage)
            self._project["usage_history"] = updated_prj.get("usage_history", [])
            self._project["last_usage"] = self._live_usage

        if result.get("awaiting_outline_approval"):
            self._current_step = "outline_ready"
            self._live_stage_state = "idle"
            self._live_step_label = "Chờ duyệt dàn ý"
            self._pending_outline_outputs = result.get("outputs") or {}
            self._outline_draft = result.get("outline") or ""
            self._awaiting_outline_approval = True
            self.runStateChanged.emit()
            self.liveDataChanged.emit()
            self._set_status("Đã lập dàn ý xong — hãy duyệt hoặc chỉnh dàn ý rồi bấm Tiếp tục.")
            self.toastEmitted.emit("info", "Dàn ý đã sẵn sàng để duyệt trước khi viết chi tiết.")
            return

        plan = result.get("slide_plan")
        slides = (plan.get("slides") or []) if isinstance(plan, dict) else []
        if not isinstance(plan, dict) or len(slides) == 0:
            # TUYỆT ĐỐI KHÔNG báo hoàn tất khi chưa có slide (0 slide = lỗi rõ ràng)
            self._current_step = "error"
            self._live_stage_state = "error"
            self._live_step_label = "Lỗi: Không tạo được slide nào (0 slide)"
            self._live_slide_summary = ""
            if self._pre_run_slide_plan and not (self._project.get("slide_plan") or {}).get("slides"):
                self._project["slide_plan"] = copy.deepcopy(self._pre_run_slide_plan)
            err_msg = "Lỗi: AI không tạo được slide nào (0 slide). Không thể báo hoàn tất — hãy kiểm tra cấu hình token đầu ra hoặc thử lại."
            self._live_logs.append({"step": "error", "message": err_msg})
            self.runStateChanged.emit()
            self.slidesChanged.emit()
            self.selectedSlideChanged.emit()
            self.liveDataChanged.emit()
            self._set_status(err_msg)
            self.toastEmitted.emit("error", err_msg)
            return

        self._current_step = "done"
        self._live_stage_state = "done"
        self._live_step_label = f"Hoàn tất · {len(slides)} slide"
        self._live_slide_summary = ""
        self._pending_before_plan = copy.deepcopy(result.get("before_plan") or self._pre_run_slide_plan or self._project.get("slide_plan"))
        self._pending_proposed_plan = copy.deepcopy(plan)
        self._diff_decisions = {}
        self._push_undo()
        self._project["slide_plan"] = plan
        # Khi tạo mới xong, hiển thị ngay Slide 1 trên sân khấu live view + filmstrip đủ toàn bộ slide
        if self.reportMode in ("create_from_text", "create_from_files"):
            self._selected_slide_index = 0
        else:
            self._selected_slide_index = min(
                max(0, self._selected_slide_index), max(0, len(slides) - 1)
            )
        if result.get("qa"):
            self._qa_report = result["qa"]
            self._project["last_qa"] = self._qa_report

        self._pre_run_slide_plan = None
        self._autosave()
        self.runStateChanged.emit()
        self.currentProjectChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self.liveDataChanged.emit()
        tot = int(self._live_usage.get("total_tokens") or 0)
        done_msg = f"Hoàn tất — đã tạo {len(slides)} slide (tổng {tot:,} token)."
        self._set_status(done_msg)
        self.toastEmitted.emit("ok", done_msg)

    def _on_worker_budget_exceeded(self, err_json: str) -> None:
        err = json.loads(err_json)
        self._is_running = False
        self._is_stopping = False
        self._run_project_id = ""
        self._current_step = "budget_stopped"
        self._live_stage_state = "error"
        self._live_step_label = "Vượt ngân sách token"
        self._current_processing_slide = -1
        self._clear_active_ai_if_idle()
        self.runStateChanged.emit()
        msg = f"{err.get('message', 'Vượt trần ngân sách token.')} {err.get('hint', '')}".strip()
        self._live_logs.append({"step": "budget", "message": msg})
        self.liveDataChanged.emit()
        self._set_status(msg)
        self.toastEmitted.emit("warn", msg)

    def _on_worker_failed(self, err_json: str) -> None:
        err = json.loads(err_json)
        self._is_running = False
        self._is_stopping = False
        self._run_project_id = ""
        self._current_step = "error"
        self._live_stage_state = "error"
        self._live_step_label = "Lỗi xử lý AI"
        self._live_slide_summary = ""
        self._current_processing_slide = -1
        if self._pre_run_slide_plan and not (self._project.get("slide_plan") or {}).get("slides"):
            self._project["slide_plan"] = copy.deepcopy(self._pre_run_slide_plan)
            self.slidesChanged.emit()
            self.selectedSlideChanged.emit()
        self._clear_active_ai_if_idle()
        self.runStateChanged.emit()
        msg = f"{err.get('message', 'Lỗi pipeline')} {err.get('hint', '')}".strip()
        self._live_logs.append({"step": "error", "message": msg})
        self.liveDataChanged.emit()
        self._set_status(msg)
        self.toastEmitted.emit("error", msg)

    def _on_worker_cancelled(self, message: str) -> None:
        self._is_running = False
        self._is_stopping = False
        self._run_project_id = ""
        self._current_step = "cancelled"
        self._live_stage_state = "stopped"
        self._live_step_label = "Đã dừng"
        self._live_slide_summary = ""
        self._current_processing_slide = -1
        if self._pre_run_slide_plan and not (self._project.get("slide_plan") or {}).get("slides"):
            self._project["slide_plan"] = copy.deepcopy(self._pre_run_slide_plan)
            self.slidesChanged.emit()
            self.selectedSlideChanged.emit()
        self._clear_active_ai_if_idle()
        self.runStateChanged.emit()
        self._live_logs.append({"step": "cancel", "message": "Đã dừng"})
        self.liveDataChanged.emit()
        self._set_status("Đã dừng")
        self.toastEmitted.emit("info", "Đã dừng")

    # ---------------------- SLOTS: EXPORT ----------------------

    @Slot(str)
    def exportReport(self, output_dir_raw: str) -> None:
        out_dir = _url_to_local_path(output_dir_raw) or str(Path.home() / "IndustrialReportExports")
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict) or not plan.get("slides"):
            self.toastEmitted.emit("warn", "Chưa có slide nào để xuất.")
            return
        src_pptx_bytes: Optional[bytes] = None
        src_pptx = self._project.get("source_pptx")
        if self.reportMode in ("edit_pptx", "translate_pptx") and isinstance(src_pptx, dict) and src_pptx:
            src_pptx_bytes, err_msg = resolve_source_pptx_bytes(src_pptx)
            if src_pptx_bytes is None:
                msg = err_msg or "Không tìm thấy tệp PPTX gốc để xuất bản sửa/dịch. Vui lòng chọn lại tệp PPTX / ZIP gốc."
                self._set_status(msg)
                self.toastEmitted.emit("error", msg)
                self.currentProjectChanged.emit()
                return

        out_path_check = Path(out_dir)
        try:
            if out_path_check.exists() and not out_path_check.is_dir():
                raise NotADirectoryError(20, "Not a directory", out_dir)
            out_path_check.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            msg = format_os_error_vi(
                exc, out_path_check.name or out_dir, action="ghi vào thư mục xuất", path=out_dir
            )
            self._set_status(msg)
            self.toastEmitted.emit("error", msg)
            return

        manifest = build_export_manifest(
            slide_plan=plan,
            sources=list(self._project.get("references") or []),
            model=self._config.model,
            usage=self._live_usage,
            diff=self._live_diff,
            user_prompt=self.userPrompt,
            mode=self.reportMode,
            optimization_mode=self.optimizationMode,
            creativity_level=self.creativityLevel,
        )
        qa_md = format_qa_report_markdown(self._qa_report or None, plan)
        unresolved = count_unverified(plan)
        if unresolved:
            self.toastEmitted.emit(
                "warn", f"File xuất còn {unresolved} chỗ {UNVERIFIED} chưa có nguồn — cần điền trước khi gửi."
            )

        # Nếu đang ở chế độ Dịch PPTX và đã có bản dịch -> xuất trực tiếp bản dịch giữ nguyên layout + mã ngôn ngữ đích
        if self.reportMode == "translate_pptx" and self._last_translation_result and src_pptx_bytes is not None:
            tgt_lang = str(self._last_translation_result.get("target_lang") or "en")
            final_pptx = rebuild_translated_pptx_with_decisions(
                src_pptx_bytes, self._last_translation_result, self._diff_decisions
            )
            stem = ReportSettings.from_dict(self.reportSettings).format_output_stem(str(plan.get("title") or "deck"))
            out_path = Path(out_dir)
            fmt = str(self.reportSettings.get("export_format") or "zip").lower()
            written: list[str] = []
            try:
                if fmt in ("zip", "both"):
                    z_bytes, inner = export_translated_zip_bytes(
                        final_pptx, base_stem=stem, target_lang=tgt_lang, manifest=manifest, qa_report_md=qa_md
                    )
                    zp = free_path(out_path / f"{stem}_{tgt_lang}.zip")
                    zp.write_bytes(z_bytes)
                    written.append(str(zp))
                if fmt in ("pptx", "both"):
                    pp = free_path(out_path / f"{stem}_{tgt_lang}.pptx")
                    pp.write_bytes(final_pptx)
                    written.append(str(pp))
            except OSError as exc:
                msg = (
                    f"Không ghi được file xuất vào thư mục '{out_dir}': {exc}. "
                    "Máy công ty có thể chặn ghi đuôi Office — hãy chọn định dạng ZIP hoặc thư mục khác."
                )
                self._set_status(msg)
                self.toastEmitted.emit("error", msg)
                return
            self._on_export_ok(json.dumps({"format": fmt, "files": written}, ensure_ascii=False))
            return

        self._set_status(f"Đang xuất báo cáo ({self.reportSettings.get('export_format', 'zip').upper()})...")
        self._export_worker = ExportWorker(
            out_dir,
            copy.deepcopy(plan),
            dict(self.reportSettings),
            source_pptx_bytes=src_pptx_bytes,
            manifest=manifest,
            qa_report_md=qa_md,
            parent=self,
        )
        self._export_worker.finishedOk.connect(self._on_export_ok)
        self._export_worker.failed.connect(self._on_export_failed)
        self._export_worker.start()

    def _on_export_ok(self, res_json: str) -> None:
        data = json.loads(res_json)
        files = data.get("files") or []
        fmt = str(data.get("format", "pptx")).upper()
        note = " (PPTX dựng thuần RAM — 0 file .pptx trên đĩa)" if fmt == "ZIP" else ""
        summary = f"Xuất {fmt} thành công{note}: {', '.join(files)}"
        self._last_export_info = summary
        self._set_status(summary)
        self.toastEmitted.emit("ok", summary)

    def _on_export_failed(self, msg: str) -> None:
        self._set_status(msg)
        self.toastEmitted.emit("error", msg)

    @Slot(str)
    def exportMarkdownTo(self, path_raw: str) -> None:
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict):
            return
        target = self._write_export_text(path_raw, export_markdown(plan), label="Markdown")
        if target is None:
            return
        self._set_status(f"Đã xuất Markdown: {target}")
        self.toastEmitted.emit("ok", f"Đã lưu Markdown tại {target.name}")

    @Slot(str)
    def exportHtmlTo(self, path_raw: str) -> None:
        plan = self._project.get("slide_plan")
        if not isinstance(plan, dict):
            return
        target = self._write_export_text(path_raw, export_html(plan), label="HTML (in PDF)")
        if target is None:
            return
        self._set_status(f"Đã xuất HTML (in PDF): {target}")
        self.toastEmitted.emit("ok", f"Đã lưu HTML in PDF tại {target.name}")

    @Slot(str)
    def exportUsageCsvTo(self, path_raw: str) -> None:
        csv_text = export_usage_history_csv(
            self._project.get("usage_history") or [],
            project_name=str(self._project.get("name") or ""),
        )
        target = self._write_export_text(
            path_raw, csv_text, encoding="utf-8-sig", label="CSV lịch sử token"
        )
        if target is None:
            return
        self._set_status(f"Đã xuất CSV lịch sử token: {target}")
        self.toastEmitted.emit("ok", f"Đã xuất CSV usage tại {target.name}")

    # ---------------------- SLOTS: NHẬT KÝ AI & CHAT AI (TEST API) ----------------------

    def _make_ai_log_listener(self):
        def _listener(entry: dict[str, Any]) -> None:
            try:
                self._aiLogEntryReceived.emit(json.dumps(entry, ensure_ascii=False))
            except RuntimeError:
                pass
        return _listener

    def _detach_ai_log_listener(self) -> None:
        try:
            get_ai_logger().unsubscribe(self._ai_log_listener)
        except Exception:
            pass

    @Slot(str)
    def _append_ai_log_entry_ui(self, entry_json: str) -> None:
        try:
            entry = json.loads(entry_json)
            if not isinstance(entry, dict):
                return
        except json.JSONDecodeError:
            return
        self._ai_log_entries.insert(0, entry)
        if len(self._ai_log_entries) > 300:
            self._ai_log_entries = self._ai_log_entries[:300]
        self.aiLogChanged.emit()

    def _set_active_ai(self, feature_label: str, step_label: str) -> None:
        self._active_ai_feature = feature_label
        self._active_ai_step = step_label
        self.runStateChanged.emit()

    def _clear_active_ai_if_idle(self) -> None:
        if not self.isAnyAiRunning:
            self._active_ai_feature = ""
            self._active_ai_step = ""
        self.runStateChanged.emit()

    @Slot(str)
    def setAiLogFilter(self, feature: str) -> None:
        cleaned = (feature or "all").strip().lower()
        self._ai_log_filter = "all" if cleaned == "all" else normalize_feature_key(cleaned)
        self.aiLogChanged.emit()

    @Slot()
    def refreshAiLog(self) -> None:
        self._ai_log_entries = get_ai_logger().list_entries(limit=250)
        self.aiLogChanged.emit()

    @Slot()
    def clearAiLog(self) -> None:
        get_ai_logger().clear()
        self._ai_log_entries = []
        self.aiLogChanged.emit()
        self._set_status("Đã xóa toàn bộ Nhật ký AI cục bộ.")
        self.toastEmitted.emit("info", "Đã xóa Nhật ký AI.")

    @Slot()
    def stopAllAi(self) -> None:
        """Dừng mọi tác vụ AI đang chạy (Pipeline / Dịch / Chat)."""
        self.stopPipeline()
        self.stopChat()

    @Slot(str)
    def sendChatMessage(self, text: str) -> None:
        """Gửi câu hỏi trong mục Chat AI (test API streaming qua đúng Base URL/model/key đã cấu hình)."""
        prompt = (text or "").strip()
        if not prompt or self._is_chat_streaming or self._is_chat_stopping:
            return

        now_disp = datetime.now().astimezone().strftime("%H:%M:%S")
        user_msg = {
            "id": f"msg_{uuid.uuid4().hex[:8]}",
            "role": "user",
            "content": prompt,
            "model": "",
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "reasoning_tokens": 0,
            "total_tokens": 0,
            "duration_ms": 0,
            "finish_reason": "",
            "retry_count": 0,
            "is_streaming": False,
            "is_reasoning": False,
            "reasoning_chars": 0,
            "diagnostic": "",
            "error_code": "",
            "timestamp": now_disp,
        }
        assistant_msg = {
            "id": f"msg_{uuid.uuid4().hex[:8]}",
            "role": "assistant",
            "content": "",
            "model": self._config.model,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "reasoning_tokens": 0,
            "total_tokens": 0,
            "duration_ms": 0,
            "finish_reason": "",
            "retry_count": 0,
            "is_streaming": True,
            "is_reasoning": False,
            "reasoning_chars": 0,
            "diagnostic": "",
            "error_code": "",
            "timestamp": now_disp,
        }

        # Xây dựng lịch sử hội thoại trong phiên để gửi tới Base URL đã cấu hình
        api_messages: list[dict[str, str]] = [
            {
                "role": "system",
                "content": (
                    "Bạn là trợ lý kỹ thuật của Industrial Report Studio. "
                    "Trả lời ngắn gọn, chính xác, rõ ràng bằng tiếng Việt (hoặc theo ngôn ngữ câu hỏi)."
                ),
            }
        ]
        for prev in self._chat_messages[-16:]:
            r = prev.get("role")
            c = str(prev.get("content") or "").strip()
            if r in ("user", "assistant") and c:
                api_messages.append({"role": r, "content": c})
        api_messages.append({"role": "user", "content": prompt})

        self._chat_messages.append(user_msg)
        self._chat_messages.append(assistant_msg)
        self._is_chat_streaming = True
        self._is_chat_stopping = False
        self._set_active_ai("Chat", f"Đang nhận phản hồi streaming ({self._config.model})")
        self.chatChanged.emit()

        client = self._build_ai_client()
        max_tok = compute_artifact_max_tokens(
            "chat",
            count=1,
            user_cap=max(self._config.max_tokens, 4096),
            reasoning_effort=client.reasoning_effort,
        )
        self._chat_worker = ChatWorker(
            client=client,
            messages=api_messages,
            model=self._config.model,
            temperature=self._config.temperature,
            max_tokens=max_tok,
            parent=self,
        )
        self._chat_worker.chunkEmitted.connect(self._on_chat_chunk)
        self._chat_worker.reasoningEmitted.connect(self._on_chat_reasoning)
        self._chat_worker.retryEmitted.connect(self._on_chat_retry)
        self._chat_worker.resetEmitted.connect(self._on_chat_reset)
        self._chat_worker.finishedOk.connect(self._on_chat_ok)
        self._chat_worker.failed.connect(self._on_chat_failed)
        self._chat_worker.cancelled.connect(self._on_chat_cancelled)
        self._chat_worker.start()

    @Slot()
    def stopChat(self) -> None:
        if self._is_chat_stopping:
            return
        if self._chat_worker and self._chat_worker.isRunning():
            self._is_chat_stopping = True
            self._active_ai_step = "Đang dừng…"
            self.chatChanged.emit()
            self.runStateChanged.emit()
            self._set_status("Đang dừng…")
            self._chat_worker.request_stop()

    @Slot()
    def clearChatHistory(self) -> None:
        if self._is_chat_streaming:
            self.stopChat()
        self._chat_messages = []
        self.chatChanged.emit()
        self._set_status("Đã xóa lịch sử Chat AI trong phiên.")

    @Slot(str, result=bool)
    def copyChatDiagnostic(self, diagnostic: str) -> bool:
        if not (diagnostic or "").strip():
            return False
        safe = scrub_secret(
            diagnostic,
            self._config.api_key,
            proxy_url=self._config.proxy_url,
            extra_headers=self._config.extra_headers,
        )
        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(safe)
        self.toastEmitted.emit("info", "Đã sao chép chẩn đoán Chat AI (đã ẩn bí mật).")
        return True

    def _on_chat_chunk(self, piece: str) -> None:
        if not self._chat_messages:
            return
        last = dict(self._chat_messages[-1])
        last["content"] = str(last.get("content") or "") + piece
        last["is_reasoning"] = False
        self._chat_messages[-1] = last
        self.chatChanged.emit()

    def _on_chat_reasoning(self, piece: str) -> None:
        if not self._chat_messages:
            return
        last = dict(self._chat_messages[-1])
        last["is_reasoning"] = True
        last["reasoning_chars"] = int(last.get("reasoning_chars") or 0) + len(piece)
        self._chat_messages[-1] = last
        self._set_active_ai("Chat", f"Đang suy luận ({self._config.model})...")
        self.chatChanged.emit()

    def _on_chat_retry(self, info_json: str) -> None:
        try:
            info = json.loads(info_json)
            msg = str(info.get("message") or "Đang thử lại...")
        except json.JSONDecodeError:
            msg = "Đang thử lại Chat AI..."
        self._set_active_ai("Chat", msg)

    def _on_chat_reset(self) -> None:
        if not self._chat_messages:
            return
        last = dict(self._chat_messages[-1])
        last["content"] = ""
        self._chat_messages[-1] = last
        self.chatChanged.emit()

    def _on_chat_ok(self, res_json: str) -> None:
        data = json.loads(res_json)
        self._is_chat_streaming = False
        self._is_chat_stopping = False
        self._clear_active_ai_if_idle()
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        if self._chat_messages:
            last = dict(self._chat_messages[-1])
            last["content"] = str(data.get("content") or last.get("content") or "")
            last["model"] = str(data.get("model") or self._config.model)
            last["prompt_tokens"] = int(usage.get("prompt_tokens") or 0)
            last["completion_tokens"] = int(usage.get("completion_tokens") or 0)
            last["reasoning_tokens"] = int(usage.get("reasoning_tokens") or 0)
            last["total_tokens"] = int(usage.get("total_tokens") or 0)
            last["duration_ms"] = int(data.get("latency_ms") or 0)
            last["finish_reason"] = str(data.get("finish_reason") or "")
            last["retry_count"] = int(data.get("retry_count") or 0)
            last["is_streaming"] = False
            last["is_reasoning"] = False
            self._chat_messages[-1] = last
        self.chatChanged.emit()
        self._set_status(
            f"Chat AI xong ({int(usage.get('prompt_tokens') or 0):,} vào / "
            f"{int(usage.get('completion_tokens') or 0):,} ra · {int(data.get('latency_ms') or 0)} ms)."
        )

    def _on_chat_failed(self, err_json: str) -> None:
        err = json.loads(err_json)
        self._is_chat_streaming = False
        self._is_chat_stopping = False
        self._clear_active_ai_if_idle()

        def _scrub(s: str) -> str:
            return scrub_secret(
                s,
                self._config.api_key,
                proxy_url=self._config.proxy_url,
                extra_headers=self._config.extra_headers,
            )

        msg = _scrub(str(err.get("message") or "Lỗi Chat AI"))
        hint = _scrub(str(err.get("hint") or ""))
        diag = _scrub(str(err.get("diagnostic") or f"{err.get('code', 'CHAT_ERROR')}: {msg}"))
        if self._chat_messages:
            last = dict(self._chat_messages[-1])
            last["role"] = "error"
            last["content"] = msg + (f"\nGợi ý: {hint}" if hint else "")
            last["error_code"] = str(err.get("code") or "CHAT_ERROR")
            last["diagnostic"] = diag
            last["is_streaming"] = False
            last["is_reasoning"] = False
            self._chat_messages[-1] = last
        self.chatChanged.emit()
        self._set_status(msg)
        self.toastEmitted.emit("error", msg)

    def _on_chat_cancelled(self, message: str) -> None:
        self._is_chat_streaming = False
        self._is_chat_stopping = False
        self._clear_active_ai_if_idle()
        if self._chat_messages:
            last = dict(self._chat_messages[-1])
            last["is_streaming"] = False
            last["is_reasoning"] = False
            if not str(last.get("content") or "").strip():
                last["content"] = "(Đã dừng)"
            self._chat_messages[-1] = last
        self.chatChanged.emit()
        self._set_status("Đã dừng")

    # ---------------------- HELPERS ----------------------

    def _set_status(self, msg: str) -> None:
        self._status_message = msg
        self.statusChanged.emit()

    def _emit_all_project_signals(self) -> None:
        self.projectsChanged.emit()
        self.currentProjectChanged.emit()
        self.settingsChanged.emit()
        self.slidesChanged.emit()
        self.selectedSlideChanged.emit()
        self.referencesChanged.emit()
        self.undoRedoChanged.emit()
        self.snapshotsChanged.emit()
        self.liveDataChanged.emit()
        self._recompute_token_estimate()
