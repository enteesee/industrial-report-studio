"""Worker threads (QThread) chạy API, ingest, pipeline, dịch PPTX, Style Reference và export ngoài main thread."""

from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path
from typing import Any, Optional

from PySide6.QtCore import QThread, Signal

from app.ai_client import AIClientError, OpenAICompatibleClient, build_diagnostic_text
from app.ai_log import log_ai_event, normalize_feature_key
from app.config import scrub_secret
from app.ingest import (
    IngestError,
    extract_single_pptx_from_bytes,
    ingest_any,
    ingest_file,
    read_file_bytes_safe,
)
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
    """Chạy pipeline AI trên thread nền, phát signal cập nhật live view từng bước/slide & hỗ trợ dừng tức thì (hủy httpx)."""

    logEmitted = Signal(str, str)
    stepStarted = Signal(str, str)
    stepCompleted = Signal(str, str)
    slideProgress = Signal(int, int, str)
    livePartial = Signal(str)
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
        self._client: Optional[OpenAICompatibleClient] = params.get("client")
        self._cancel_event = threading.Event()
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._task: Optional[asyncio.Task[Any]] = None

    def request_stop(self) -> None:
        """Dừng ngay 1 phát: bật cancel_event + đóng httpx client/stream đang mở + cancel asyncio Task."""
        self._cancel_event.set()
        with self._lock:
            loop = self._loop
            task = self._task
            client = self._client
        if loop is not None and not loop.is_closed():
            def _abort_in_loop() -> None:
                if client is not None:
                    asyncio.ensure_future(client.aclose_active(), loop=loop)
                if task is not None and not task.done():
                    task.cancel()
            try:
                loop.call_soon_threadsafe(_abort_in_loop)
            except RuntimeError:
                pass

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        with self._lock:
            self._loop = loop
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
                        json.dumps(payload, ensure_ascii=False),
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
                        json.dumps(payload, ensure_ascii=False),
                    )
                elif event_type == "live_partial":
                    self.livePartial.emit(json.dumps(payload, ensure_ascii=False))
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

            async def _runner() -> dict[str, Any]:
                if self._cancel_event.is_set():
                    raise PipelineCancelledError("Người dùng đã dừng tác vụ pipeline.")
                return await run_pipeline(**call_kwargs)

            task = loop.create_task(_runner())
            with self._lock:
                self._task = task
            if self._cancel_event.is_set():
                task.cancel()
            result = loop.run_until_complete(task)
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
            else:
                self.finishedOk.emit(json.dumps(result, ensure_ascii=False))
        except (PipelineCancelledError, asyncio.CancelledError):
            feat = normalize_feature_key(str(self._params.get("mode") or "create_from_text"))
            log_ai_event(
                feature=feat,
                step="cancelled",
                model=str(self._params.get("model") or ""),
                status="cancelled",
                summary="Đã dừng tác vụ pipeline theo yêu cầu người dùng.",
            )
            self.cancelled.emit("Đã dừng")
        except BudgetExceededError as err:
            self.budgetExceeded.emit(json.dumps(err.to_dict(), ensure_ascii=False))
        except AIClientError as err:
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
            else:
                self.failed.emit(json.dumps(err.to_dict(), ensure_ascii=False))
        except PipelineParseError as err:
            self.failed.emit(
                json.dumps(
                    {
                        "code": "INVALID_PIPELINE_JSON",
                        "step": err.step,
                        "message": err.message,
                        "hint": "Thử chạy lại, giảm temperature xuống 0.1–0.2 hoặc tăng Token đầu ra tối đa mỗi lượt gọi.",
                    },
                    ensure_ascii=False,
                )
            )
        except Exception as exc:
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
            else:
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
            if self._client is not None:
                try:
                    loop.run_until_complete(self._client.aclose_active())
                except Exception:
                    pass
            with self._lock:
                self._task = None
                self._loop = None
            try:
                loop.close()
            except Exception:
                pass


class TranslateWorker(QThread):
    """Chạy dịch PPTX ngoài main thread (SPEC 15), hỗ trợ dừng tức thì (hủy httpx)."""

    logEmitted = Signal(str, str)
    finishedOk = Signal(object)  # trả dict chứa translated_pptx_bytes + diff + warnings
    failed = Signal(str)
    cancelled = Signal(str)

    def __init__(self, params: dict[str, Any], parent: Optional[Any] = None) -> None:
        super().__init__(parent)
        self._params = params
        self._client: Optional[OpenAICompatibleClient] = params.get("client")
        self._cancel_event = threading.Event()
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._task: Optional[asyncio.Task[Any]] = None

    def request_stop(self) -> None:
        self._cancel_event.set()
        with self._lock:
            loop = self._loop
            task = self._task
            client = self._client
        if loop is not None and not loop.is_closed():
            def _abort_in_loop() -> None:
                if client is not None:
                    asyncio.ensure_future(client.aclose_active(), loop=loop)
                if task is not None and not task.done():
                    task.cancel()
            try:
                loop.call_soon_threadsafe(_abort_in_loop)
            except RuntimeError:
                pass

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        with self._lock:
            self._loop = loop
        try:
            async def _emit(ev: str, payload: dict[str, Any]) -> None:
                if ev == "log":
                    self.logEmitted.emit(str(payload.get("step") or "translate"), str(payload.get("message") or ""))

            kwargs = dict(self._params)
            kwargs["emit_cb"] = _emit
            kwargs["cancel_event"] = self._cancel_event
            task = loop.create_task(translate_pptx_deck(**kwargs))
            with self._lock:
                self._task = task
            if self._cancel_event.is_set():
                task.cancel()
            res = loop.run_until_complete(task)
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
            else:
                self.finishedOk.emit(res)
        except asyncio.CancelledError:
            self.cancelled.emit("Đã dừng")
        except (AIClientError, BudgetExceededError) as err:
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
            else:
                self.failed.emit(json.dumps(err.to_dict(), ensure_ascii=False))
        except Exception as exc:
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
            else:
                self.failed.emit(json.dumps({"code": "TRANSLATE_ERROR", "message": str(exc)}, ensure_ascii=False))
        finally:
            if self._client is not None:
                try:
                    loop.run_until_complete(self._client.aclose_active())
                except Exception:
                    pass
            with self._lock:
                self._task = None
                self._loop = None
            try:
                loop.close()
            except Exception:
                pass


class ChatWorker(QThread):
    """Worker streaming cho mục Chat AI (test API trực tiếp qua đúng Base URL/model/key đã cấu hình)."""

    chunkEmitted = Signal(str)
    reasoningEmitted = Signal(str)
    retryEmitted = Signal(str)
    resetEmitted = Signal()
    finishedOk = Signal(str)
    failed = Signal(str)
    cancelled = Signal(str)

    def __init__(
        self,
        *,
        client: OpenAICompatibleClient,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float = 0.25,
        max_tokens: int = 16384,
        parent: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)
        self._client = client
        self._messages = messages
        self._model = model
        self._temperature = temperature
        self._max_tokens = max_tokens
        self._cancel_event = threading.Event()
        self._lock = threading.Lock()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._task: Optional[asyncio.Task[Any]] = None

    def request_stop(self) -> None:
        self._cancel_event.set()
        with self._lock:
            loop = self._loop
            task = self._task
            client = self._client
        if loop is not None and not loop.is_closed():
            def _abort_in_loop() -> None:
                if client is not None:
                    asyncio.ensure_future(client.aclose_active(), loop=loop)
                if task is not None and not task.done():
                    task.cancel()
            try:
                loop.call_soon_threadsafe(_abort_in_loop)
            except RuntimeError:
                pass

    def run(self) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        with self._lock:
            self._loop = loop
        try:
            def _on_chunk(piece: str) -> None:
                self.chunkEmitted.emit(piece)

            def _on_reasoning(piece: str) -> None:
                self.reasoningEmitted.emit(piece)

            def _on_retry(info: dict[str, Any]) -> None:
                self.retryEmitted.emit(json.dumps(info, ensure_ascii=False))

            def _on_reset() -> None:
                self.resetEmitted.emit()

            task = loop.create_task(
                self._client.chat_completion(
                    messages=self._messages,
                    model=self._model,
                    temperature=self._temperature,
                    max_tokens=self._max_tokens,
                    stream=True,
                    on_chunk=_on_chunk,
                    on_reasoning_chunk=_on_reasoning,
                    on_retry=_on_retry,
                    on_reset=_on_reset,
                    cancel_event=self._cancel_event,
                    log_feature="chat",
                    log_step="chat_stream",
                )
            )
            with self._lock:
                self._task = task
            if self._cancel_event.is_set():
                task.cancel()
            res = loop.run_until_complete(task)
            if self._cancel_event.is_set():
                log_ai_event(
                    feature="chat",
                    step="chat_stream",
                    model=res.model,
                    status="cancelled",
                    duration_ms=res.latency_ms,
                    summary="Đã dừng phản hồi Chat AI theo yêu cầu người dùng.",
                    api_key=self._client.api_key,
                    proxy_url=self._client.proxy_url,
                    extra_headers=self._client.extra_headers,
                )
                self.cancelled.emit("Đã dừng")
                return

            log_ai_event(
                feature="chat",
                step="chat_stream",
                model=res.model,
                status="ok",
                prompt_tokens=int(res.usage.get("prompt_tokens") or 0),
                completion_tokens=int(res.usage.get("completion_tokens") or 0),
                reasoning_tokens=int(res.usage.get("reasoning_tokens") or 0),
                total_tokens=int(res.usage.get("total_tokens") or 0),
                duration_ms=res.latency_ms,
                finish_reason=res.finish_reason,
                attempt=res.retry_count + 1,
                summary=(
                    f"Phản hồi Chat AI thành công ({len(res.content):,} ký tự"
                    + (f", {res.retry_count} lần thử lại" if res.retry_count > 0 else "")
                    + ")."
                ),
                api_key=self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            self.finishedOk.emit(
                json.dumps(
                    {
                        "content": res.content,
                        "model": res.model,
                        "usage": res.usage,
                        "latency_ms": res.latency_ms,
                        "finish_reason": res.finish_reason,
                        "retry_count": res.retry_count,
                        "retry_log": res.retry_log,
                        "reasoning_chars": len(res.reasoning_content or ""),
                    },
                    ensure_ascii=False,
                )
            )
        except asyncio.CancelledError:
            log_ai_event(
                feature="chat",
                step="chat_stream",
                model=self._model,
                status="cancelled",
                summary="Đã dừng phản hồi Chat AI theo yêu cầu người dùng.",
                api_key=self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            self.cancelled.emit("Đã dừng")
        except AIClientError as err:
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
                return
            log_ai_event(
                feature="chat",
                step="chat_stream",
                model=self._model,
                status="error",
                error_code=err.code,
                summary=err.message,
                api_key=self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            self.failed.emit(json.dumps(err.to_dict(), ensure_ascii=False))
        except Exception as exc:
            if self._cancel_event.is_set():
                self.cancelled.emit("Đã dừng")
                return
            safe_msg = scrub_secret(
                str(exc),
                self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            diag = build_diagnostic_text(
                code="CHAT_ERROR",
                message=safe_msg,
                url=self._client.resolved_base_url,
                api_key=self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            log_ai_event(
                feature="chat",
                step="chat_stream",
                model=self._model,
                status="error",
                error_code="CHAT_ERROR",
                summary=safe_msg,
                api_key=self._client.api_key,
                proxy_url=self._client.proxy_url,
                extra_headers=self._client.extra_headers,
            )
            self.failed.emit(
                json.dumps(
                    {
                        "code": "CHAT_ERROR",
                        "message": safe_msg,
                        "hint": "Kiểm tra lại Base URL, API key, model hoặc kết nối mạng.",
                        "diagnostic": diag,
                    },
                    ensure_ascii=False,
                )
            )
        finally:
            try:
                loop.run_until_complete(self._client.aclose_active())
            except Exception:
                pass
            with self._lock:
                self._task = None
                self._loop = None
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
                res = loop.run_until_complete(self._client.fetch_models_with_fallback(model=self._model))
                self.finishedOk.emit(
                    self._action,
                    json.dumps(res, ensure_ascii=False),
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
        warnings: list[str] = []
        for raw_path in self._paths:
            try:
                display_name, content, resolved_p = read_file_bytes_safe(raw_path)
                if self._purpose == "edit_pptx":
                    pptx_display, pptx_bytes, meta = extract_single_pptx_from_bytes(display_name, content)
                    orig_name = str(meta.get("original_filename") or display_name)
                    is_zip = bool(meta.get("from_zip", False))
                    parsed = ingest_file(
                        orig_name,
                        pptx_bytes,
                        persist=False,
                        use_cache=True,
                        source_path="" if is_zip else str(resolved_p),
                        archive_path=str(resolved_p) if is_zip else "",
                        inner_path=str(meta.get("inner_path") or ""),
                    )
                    parsed["from_zip"] = is_zip
                    parsed["archive_name"] = str(meta.get("archive_name") or "")
                    parsed["archive_path"] = str(resolved_p) if is_zip else ""
                    parsed["source_path"] = "" if is_zip else str(resolved_p)
                    parsed["inner_path"] = str(meta.get("inner_path") or "")
                    parsed["origin_label"] = str(meta.get("origin_label") or "")
                    parsed["original_filename"] = orig_name
                    parsed["filename"] = pptx_display
                    if isinstance(parsed.get("parsed_pptx"), dict):
                        parsed["parsed_pptx"]["source_pptx_name"] = pptx_display
                    results.append(parsed)
                else:
                    out = ingest_any(
                        display_name,
                        content,
                        persist=False,
                        use_cache=True,
                        source_path=str(resolved_p),
                    )
                    results.extend(out.get("files") or [])
                    warnings.extend(out.get("warnings") or [])
            except (OSError, IngestError) as exc:
                msg = getattr(exc, "message", None) or str(exc)
                errors.append(msg)
        if results:
            self.finishedOk.emit(
                self._purpose,
                json.dumps({"files": results, "errors": errors, "warnings": warnings}, ensure_ascii=False),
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
        source_pptx_bytes: Optional[bytes] = None,
        manifest: Optional[dict[str, Any]] = None,
        qa_report_md: Optional[str] = None,
        parent: Optional[Any] = None,
    ) -> None:
        super().__init__(parent)
        self._output_dir = output_dir
        self._slide_plan = slide_plan
        self._settings = settings
        self._source_pptx_path = source_pptx_path
        self._source_pptx_bytes = source_pptx_bytes
        self._manifest = manifest
        self._qa_report_md = qa_report_md

    def run(self) -> None:
        try:
            res = export_report_to_disk(
                Path(self._output_dir),
                self._slide_plan,
                source_pptx_path=self._source_pptx_path,
                source_pptx_bytes=self._source_pptx_bytes,
                settings=self._settings,
                manifest=self._manifest,
                qa_report_md=self._qa_report_md,
            )
            self.finishedOk.emit(json.dumps(res, ensure_ascii=False))
        except Exception as exc:
            self.failed.emit(f"Xuất file thất bại: {exc}")


class VideoWorker(QThread):
    """Tạo video 30s: 1 lượt model lấy JSON cảnh (hoặc offline), render local MP4/GIF."""

    progress = Signal(str)
    finishedOk = Signal(str)
    failed = Signal(str)

    def __init__(self, params: dict[str, Any], parent: Optional[Any] = None) -> None:
        super().__init__(parent)
        self._params = params
        self._cancel = threading.Event()

    def request_stop(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        import re as _re
        from datetime import datetime as _dt

        from app.config import get_config_dir
        from app.video_studio import (
            VideoRenderError, fallback_storyboard, find_ffmpeg, generate_storyboard,
            render_gif, render_poster, render_video,
        )

        try:
            prompt = str(self._params.get("prompt") or "")
            refs = list(self._params.get("references") or [])
            client = self._params.get("client")
            model = str(self._params.get("model") or "")
            usage: dict[str, Any] = {}
            if client is not None and getattr(client, "api_key", "") and model:
                self.progress.emit("AI viết storyboard JSON (1 lượt, ít token)…")
                board, usage = asyncio.run(generate_storyboard(
                    client, model, prompt, refs, cancel_event=self._cancel))
            else:
                self.progress.emit("Chưa cấu hình API — dựng storyboard offline (0 token)…")
                from app.video_studio import reference_text_from_references
                board = fallback_storyboard(prompt, reference_text_from_references(refs))
            slug = _re.sub(r"[^a-z0-9]+", "-", board["title"].lower()).strip("-")[:40] or "video"
            stamp = _dt.now().strftime("%Y%m%d-%H%M%S")
            out_dir = get_config_dir() / "videos"
            out_dir.mkdir(parents=True, exist_ok=True)
            base = out_dir / f"{stamp}-{slug}"
            (base.with_suffix(".storyboard.json")).write_text(
                json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
            render_poster(board, base.with_suffix(".poster.png"))

            def _cb(done: int, total: int) -> None:
                self.progress.emit(f"Đang render video… {done * 100 // max(1, total)}%")

            if find_ffmpeg():
                out = render_video(board, base.with_suffix(".mp4"),
                                   progress_cb=_cb, cancel_event=self._cancel)
                fmt = "MP4"
            else:
                self.progress.emit("Máy chưa có ffmpeg — xuất GIF dự phòng…")
                out = render_gif(board, base.with_suffix(".gif"),
                                 progress_cb=_cb, cancel_event=self._cancel)
                fmt = "GIF (chưa có ffmpeg)"
            self.finishedOk.emit(json.dumps(
                {"path": str(out), "format": fmt, "title": board["title"],
                 "scenes": len(board["scenes"]), "usage": usage}, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001 - báo lỗi thật cho UI
            self.failed.emit(str(exc))


class QuizWorker(QThread):
    """Game huấn luyện HTML offline: AI sinh câu hỏi JSON hoặc bộ câu dự phòng."""

    finishedOk = Signal(str)
    failed = Signal(str)

    def __init__(self, params: dict[str, Any], parent: Optional[Any] = None) -> None:
        super().__init__(parent)
        self._params = params
        self._cancel = threading.Event()

    def request_stop(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        from datetime import datetime as _dt

        from app.config import get_config_dir
        from app.industrial_tools import build_training_game_html, fallback_quiz, generate_quiz

        try:
            prompt = str(self._params.get("prompt") or "")
            client = self._params.get("client")
            model = str(self._params.get("model") or "")
            if client is not None and getattr(client, "api_key", "") and model:
                quiz = asyncio.run(generate_quiz(
                    client, model, prompt, list(self._params.get("references") or []),
                    cancel_event=self._cancel))
            else:
                quiz = fallback_quiz(prompt)
            out_dir = get_config_dir() / "games"
            out_dir.mkdir(parents=True, exist_ok=True)
            out = out_dir / f"game-{_dt.now().strftime('%Y%m%d-%H%M%S')}.html"
            out.write_text(build_training_game_html(quiz), encoding="utf-8")
            self.finishedOk.emit(json.dumps(
                {"path": str(out), "title": quiz["title"],
                 "questions": len(quiz["questions"])}, ensure_ascii=False))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
