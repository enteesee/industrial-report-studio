"""Worker threads (QThread) chạy API, ingest, pipeline, dịch PPTX, Style Reference và export ngoài main thread."""

from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import QThread, Signal

from app.ai_client import AIClientError, OpenAICompatibleClient, build_diagnostic_text
from app.config import scrub_secret
from app.ingest import IngestError, ingest_file
from app.pipeline import (
    PipelineCancelledError,
    PipelineParseError,
    run_pipeline,
)
from app.pptx_export import export_report_to_disk
from app.style_reference import analyze_style_reference
from app.token_budget import BudgetExceededError
from app.translate import translate_pptx_deck


class PipelineWorker(QThread):
    """Chạy pipeline AI trên thread nền, phát signal cập nhật live view từng bước/slide & hỗ trợ dừng tức thì."""

    logEmitted = Signal(str, str)
    stepStarted = Signal(str, str)
    stepCompleted = Signal(str, str)
    slideProgress = Signal(int, int, str)
    diffReady = Signal(str)
    usageUpdated = Signal(str)
    outlineReady = Signal(str)
    budgetExceeded = Signal(str)
    finishedOk = Signal(str)
    failed = Signal(str)
    cancelled = Signal(str)

    def __init__(self, params: dict[str, Any], parent: Optional[Any] = None) -> None:
        super().__init__(parent)
        self._params = params
        self._cancel_event = threading.Event()

    def request_stop(self) -> None:
        self._cancel_event.set()

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            async def _emit_cb(event_type: str, payload: dict[str, Any]) -> None:
                if event_type == "log":
                    self.logEmitted.emit(
                        str(payload.get("step") or "pipeline"),
                        str(payload.get("message") or ""),
                    )
                elif event_type == "chunking":
                    self.logEmitted.emit("chunking", str(payload.get("message") or ""))
                elif event_type == "step_started":
                    self.stepStarted.emit(
                        str(payload.get("step") or ""),
                        str(payload.get("label") or ""),
                    )
                elif event_type == "step_completed":
                    self.stepCompleted.emit(
                        str(payload.get("step") or ""),
                        json.dumps(payload, ensure_ascii=False),
                    )
                elif event_type == "slide_progress":
                    self.slideProgress.emit(
                        int(payload.get("slide_index", 0)),
                        int(payload.get("total_slides", 0)),
                        json.dumps(payload.get("slide") or {}, ensure_ascii=False),
                    )
                elif event_type == "diff":
                    self.diffReady.emit(
                        json.dumps(payload.get("changes") or [], ensure_ascii=False)
                    )
                elif event_type == "usage":
                    self.usageUpdated.emit(
                        json.dumps(payload.get("total_usage") or {}, ensure_ascii=False)
                    )
                elif event_type == "outline_ready":
                    self.outlineReady.emit(str(payload.get("outline") or ""))

            call_kwargs = dict(self._params)
            call_kwargs["cancel_event"] = self._cancel_event
            call_kwargs["emit_cb"] = _emit_cb

            result = loop.run_until_complete(run_pipeline(**call_kwargs))
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng tác vụ theo yêu cầu người dùng.")
            else:
                self.finishedOk.emit(json.dumps(result, ensure_ascii=False))
        except PipelineCancelledError:
            self.cancelled.emit("Đã dừng tác vụ theo yêu cầu người dùng.")
        except BudgetExceededError as err:
            self.budgetExceeded.emit(json.dumps(err.to_dict(), ensure_ascii=False))
        except AIClientError as err:
            self.failed.emit(json.dumps(err.to_dict(), ensure_ascii=False))
        except PipelineParseError as err:
            self.failed.emit(
                json.dumps(
                    {
                        "code": "INVALID_PIPELINE_JSON",
                        "step": err.step,
                        "message": err.message,
                        "hint": "Thử chạy lại hoặc giảm temperature xuống 0.1–0.2.",
                    },
                    ensure_ascii=False,
                )
            )
        except Exception as exc:
            self.failed.emit(
                json.dumps(
                    {
                        "code": "PIPELINE_ERROR",
                        "message": str(exc),
                        "hint": "Kiểm tra lại dữ liệu đầu vào hoặc kết nối API.",
                    },
                    ensure_ascii=False,
                )
            )
        finally:
            try:
                loop.close()
            except Exception:
                pass


class TranslateWorker(QThread):
    """Chạy dịch PPTX ngoài main thread (SPEC 15)."""

    logEmitted = Signal(str, str)
    finishedOk = Signal(object)  # trả dict chứa translated_pptx_bytes + diff + warnings
    failed = Signal(str)

    def __init__(self, params: dict[str, Any], parent: Optional[Any] = None) -> None:
        super().__init__(parent)
        self._params = params

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            async def _emit(ev: str, payload: dict[str, Any]) -> None:
                if ev == "log":
                    self.logEmitted.emit(str(payload.get("step") or "translate"), str(payload.get("message") or ""))

            kwargs = dict(self._params)
            kwargs["emit_cb"] = _emit
            res = loop.run_until_complete(translate_pptx_deck(**kwargs))
            self.finishedOk.emit(res)
        except (AIClientError, BudgetExceededError) as err:
            self.failed.emit(json.dumps(err.to_dict(), ensure_ascii=False))
        except Exception as exc:
            self.failed.emit(json.dumps({"code": "TRANSLATE_ERROR", "message": str(exc)}, ensure_ascii=False))
        finally:
            try:
                loop.close()
            except Exception:
                pass


class StyleReferenceWorker(QThread):
    """Phân tích Style Reference (ảnh Pillow/Vision hoặc PPTX mẫu) ngoài main thread (SPEC 16)."""

    finishedOk = Signal(str)
    failed = Signal(str)

    def __init__(self, params: dict[str, Any], parent: Optional[Any] = None) -> None:
        super().__init__(parent)
        self._params = params

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            res = loop.run_until_complete(analyze_style_reference(**self._params))
            self.finishedOk.emit(json.dumps(res, ensure_ascii=False))
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            try:
                loop.close()
            except Exception:
                pass


class ApiActionWorker(QThread):
    """Kiểm tra kết nối hoặc tải danh sách model từ endpoint OpenAI-compatible ngoài main thread."""

    finishedOk = Signal(str, str)
    failed = Signal(str, str)

    def __init__(
        self,
        action: str,
        client: OpenAICompatibleClient,
        model: str = "",
        parent: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)
        self._action = action
        self._client = client
        self._model = model

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            if self._action == "test_connection":
                res = loop.run_until_complete(self._client.test_connection(model=self._model))
                self.finishedOk.emit(self._action, json.dumps(res, ensure_ascii=False))
            elif self._action == "list_models":
                models, latency_ms = loop.run_until_complete(self._client.list_models())
                self.finishedOk.emit(
                    self._action,
                    json.dumps(
                        {
                            "models": models,
                            "latency_ms": latency_ms,
                            "base_url": self._client.resolved_base_url,
                            "resolved_base_url": self._client.resolved_base_url,
                        },
                        ensure_ascii=False,
                    ),
                )
        except AIClientError as err:
            self.failed.emit(self._action, json.dumps(err.to_dict(), ensure_ascii=False))
        except Exception as exc:
            safe_msg = scrub_secret(
                str(exc),
                self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            diag = build_diagnostic_text(
                code="API_ERROR",
                message=safe_msg,
                url=self._client.resolved_base_url,
                api_key=self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            self.failed.emit(
                self._action,
                json.dumps(
                    {
                        "code": "API_ERROR",
                        "message": safe_msg,
                        "url": self._client.resolved_base_url,
                        "attempts": [],
                        "diagnostic": diag,
                    },
                    ensure_ascii=False,
                ),
            )
        finally:
            try:
                loop.close()
            except Exception:
                pass


class IngestWorker(QThread):
    """Đọc nhiều file tham chiếu hoặc file PPTX gốc trên worker thread."""

    finishedOk = Signal(str, str)
    failed = Signal(str)

    def __init__(
        self,
        paths: list[str],
        purpose: str = "references",
        parent: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)
        self._paths = paths
        self._purpose = purpose

    def run(self) -> None:
        results: list[dict[str, Any]] = []
        errors: list[str] = []
        for raw_path in self._paths:
            p = Path(raw_path)
            try:
                content = p.read_bytes()
                parsed = ingest_file(p.name, content, persist=True, use_cache=True)
                results.append(parsed)
            except (OSError, IngestError) as exc:
                errors.append(f"{p.name}: {exc}")
        if results:
            self.finishedOk.emit(
                self._purpose,
                json.dumps({"files": results, "errors": errors}, ensure_ascii=False),
            )
        else:
            self.failed.emit("; ".join(errors) if errors else "Không đọc được tệp nào.")


class ExportWorker(QThread):
    """Xuất PPTX / ZIP-thuần-RAM (kèm manifest.json + qa_report.md) ngoài main thread."""

    finishedOk = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        output_dir: str,
        slide_plan: dict[str, Any],
        settings: dict[str, Any],
        source_pptx_path: Optional[Path] = None,
        manifest: Optional[dict[str, Any]] = None,
        qa_report_md: Optional[str] = None,
        parent: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)
        self._output_dir = output_dir
        self._slide_plan = slide_plan
        self._settings = settings
        self._source_pptx_path = source_pptx_path
        self._manifest = manifest
        self._qa_report_md = qa_report_md

    def run(self) -> None:
        try:
            res = export_report_to_disk(
                Path(self._output_dir),
                self._slide_plan,
                source_pptx_path=self._source_pptx_path,
                settings=self._settings,
                manifest=self._manifest,
                qa_report_md=self._qa_report_md,
            )
            self.finishedOk.emit(json.dumps(res, ensure_ascii=False))
        except Exception as exc:
            self.failed.emit(f"Xuất file thất bại: {exc}")
