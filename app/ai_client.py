"""OpenAI-compatible AI client (Qwen DashScope / OpenAI / proxy local) hỗ trợ streaming & usage chi tiết."""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import httpx

from app.config import scrub_secret
from app.token_budget import extract_usage_from_response


class AIClientError(Exception):
    """Lỗi có cấu trúc kèm mã lỗi và gợi ý khắc phục tiếng Việt."""

    def __init__(
        self,
        code: str,
        message: str,
        hint: str = "",
        status_code: Optional[int] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.status_code = status_code

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "status_code": self.status_code,
            "message": self.message,
            "hint": self.hint,
        }


@dataclass
class ChatResult:
    content: str
    model: str
    usage: dict[str, Any] = field(default_factory=dict)
    latency_ms: int = 0
    used_max_completion_tokens: bool = False
    used_streaming: bool = False
    stream_options_fallback: bool = False


def normalize_base_url(base_url: str) -> str:
    cleaned = (base_url or "").strip().rstrip("/")
    if not cleaned:
        raise AIClientError(
            code="INVALID_BASE_URL",
            message="Base URL đang trống.",
            hint="Nhập Base URL hợp lệ, ví dụ: https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise AIClientError(
            code="INVALID_BASE_URL",
            message=f"Base URL phải bắt đầu bằng http:// hoặc https:// ({cleaned}).",
            hint="Kiểm tra lại địa chỉ endpoint OpenAI-compatible của nhà cung cấp.",
        )
    return cleaned


def _extract_error_detail(response: httpx.Response, api_key: str) -> str:
    detail = ""
    try:
        body = response.json()
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict):
                detail = str(err.get("message") or err.get("code") or "")
            elif isinstance(err, str):
                detail = err
            elif body.get("message"):
                detail = str(body.get("message"))
    except Exception:
        try:
            detail = (response.text or "").strip()[:300]
        except Exception:
            detail = ""
    return scrub_secret(detail, api_key)


def _needs_max_completion_tokens(status_code: int, detail: str) -> bool:
    if status_code not in (400, 422):
        return False
    lowered = detail.lower()
    if "max_completion_tokens" in lowered:
        return True
    if "max_tokens" in lowered and any(
        kw in lowered
        for kw in ("unsupported", "not supported", "invalid", "deprecated", "use ", "instead")
    ):
        return True
    return False


def _rejects_stream_options(status_code: int, detail: str) -> bool:
    if status_code not in (400, 422):
        return False
    lowered = detail.lower()
    return "stream_options" in lowered or "include_usage" in lowered


def _map_http_error(
    status_code: int,
    detail: str,
    endpoint: str,
    model: str = "",
) -> AIClientError:
    suffix = f" Chi tiết từ server: {detail}" if detail else ""
    if status_code in (401, 403):
        return AIClientError(
            code=f"HTTP_{status_code}",
            status_code=status_code,
            message=f"Xác thực API thất bại ({status_code}).{suffix}",
            hint=(
                "Kiểm tra lại API key và vùng (region) của Base URL. "
                "Với Qwen DashScope, key tạo ở Singapore/Beijing chỉ dùng được đúng Base URL của region đó."
            ),
        )
    if status_code == 404:
        model_note = f" hoặc model '{model}' không tồn tại" if model else ""
        return AIClientError(
            code="HTTP_404",
            status_code=404,
            message=f"Không tìm thấy endpoint {endpoint}{model_note} (404).{suffix}",
            hint=(
                "Kiểm tra Base URL đã kết thúc bằng `/v1` hoặc `/compatible-mode/v1` chưa, "
                "và thử bấm 'Tải model' để kiểm tra tên model hợp lệ."
            ),
        )
    if status_code == 429:
        return AIClientError(
            code="HTTP_429",
            status_code=429,
            message=f"Vượt giới hạn tốc độ gọi API hoặc hết hạn mức (429).{suffix}",
            hint="Chờ vài giây rồi thử lại, giảm tần suất gọi hoặc kiểm tra quota tài khoản API.",
        )
    if status_code >= 500:
        return AIClientError(
            code=f"HTTP_{status_code}",
            status_code=status_code,
            message=f"Máy chủ AI đang gặp lỗi tạm thời ({status_code}).{suffix}",
            hint="Hệ thống đã thử lại tự động nhưng máy chủ vẫn lỗi. Thử lại sau ít phút.",
        )
    return AIClientError(
        code=f"HTTP_{status_code}",
        status_code=status_code,
        message=f"Yêu cầu API bị từ chối ({status_code}).{suffix}",
        hint="Kiểm tra lại tên model, tham số temperature/max_tokens hoặc tài liệu nhà cung cấp.",
    )


def _concat_messages_text(messages: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for m in messages:
        if not isinstance(m, dict):
            continue
        c = m.get("content")
        if isinstance(c, list):
            for p in c:
                if isinstance(p, dict) and p.get("type") == "text":
                    parts.append(str(p.get("text") or ""))
                elif isinstance(p, dict) and p.get("type") == "image_url":
                    parts.append("[IMAGE_INPUT]")
        else:
            parts.append(str(c or ""))
    return "\n".join(parts)


class OpenAICompatibleClient:
    """Client nhẹ gọi endpoint OpenAI-compatible với retry backoff, fallback tham số & streaming usage."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout_seconds: float = 90.0,
        max_retries: int = 2,
        backoff_base: float = 0.6,
        calibration_factor: float = 1.0,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ) -> None:
        self.base_url = normalize_base_url(base_url)
        self.api_key = (api_key or "").strip()
        self.timeout_seconds = float(timeout_seconds)
        self.max_retries = max(0, int(max_retries))
        self.backoff_base = max(0.0, float(backoff_base))
        self.calibration_factor = float(calibration_factor or 1.0)
        self._transport = transport

    def _headers(self, accept_sse: bool = False) -> dict[str, str]:
        headers = {
            "Accept": "text/event-stream" if accept_sse else "application/json",
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _build_client(self, accept_sse: bool = False) -> httpx.AsyncClient:
        kwargs: dict[str, Any] = {
            "timeout": httpx.Timeout(self.timeout_seconds),
            "headers": self._headers(accept_sse=accept_sse),
        }
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.AsyncClient(**kwargs)

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        json_body: Optional[dict[str, Any]] = None,
        *,
        accept_sse: bool = False,
    ) -> httpx.Response:
        last_exc: Optional[Exception] = None
        async with self._build_client(accept_sse=accept_sse) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    response = await client.request(method, url, json=json_body)
                except httpx.TimeoutException as exc:
                    last_exc = exc
                    if attempt < self.max_retries:
                        await asyncio.sleep(self.backoff_base * (2**attempt))
                        continue
                    raise AIClientError(
                        code="TIMEOUT",
                        message=f"Hết thời gian chờ phản hồi từ máy chủ AI sau {self.timeout_seconds:.0f}s.",
                        hint="Kiểm tra kết nối mạng, tăng timeout hoặc giảm số lượng slide / độ dài đầu vào.",
                    ) from exc
                except httpx.RequestError as exc:
                    last_exc = exc
                    if attempt < self.max_retries:
                        await asyncio.sleep(self.backoff_base * (2**attempt))
                        continue
                    safe_err = scrub_secret(str(exc), self.api_key)
                    raise AIClientError(
                        code="CONNECTION_ERROR",
                        message=f"Không thể kết nối tới máy chủ AI: {safe_err}",
                        hint="Kiểm tra Base URL, tường lửa công ty hoặc kết nối Internet.",
                    ) from exc

                if response.status_code in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                    retry_after = response.headers.get("Retry-After")
                    delay = self.backoff_base * (2**attempt)
                    if retry_after:
                        try:
                            delay = min(5.0, max(delay, float(retry_after)))
                        except ValueError:
                            pass
                    await asyncio.sleep(delay)
                    continue
                return response

        raise AIClientError(
            code="UNKNOWN_ERROR",
            message=f"Không thể hoàn tất yêu cầu API: {scrub_secret(str(last_exc), self.api_key)}",
            hint="Thử lại sau vài giây.",
        )

    async def list_models(self) -> tuple[list[str], int]:
        """Gọi GET {base}/models để lấy danh sách model ID khả dụng."""
        url = f"{self.base_url}/models"
        t0 = time.perf_counter()
        response = await self._request_with_retry("GET", url)
        latency_ms = int((time.perf_counter() - t0) * 1000)

        if response.status_code >= 400:
            detail = _extract_error_detail(response, self.api_key)
            raise _map_http_error(response.status_code, detail, "/models")

        try:
            payload = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise AIClientError(
                code="INVALID_JSON",
                status_code=response.status_code,
                message="Phản hồi từ /models không phải JSON hợp lệ.",
                hint="Kiểm tra lại Base URL — có thể URL đang trỏ tới trang HTML thay vì endpoint API.",
            ) from exc

        raw_models = payload.get("data") if isinstance(payload, dict) else payload
        if not isinstance(raw_models, list):
            raise AIClientError(
                code="INVALID_MODELS_RESPONSE",
                status_code=response.status_code,
                message="Phản hồi /models thiếu danh sách trường 'data'.",
                hint="Nhà cung cấp có thể không chuẩn OpenAI /models — bạn vẫn có thể nhập tay Model ID.",
            )

        model_ids: list[str] = []
        for item in raw_models:
            if isinstance(item, dict) and item.get("id"):
                model_ids.append(str(item["id"]))
            elif isinstance(item, str) and item.strip():
                model_ids.append(item.strip())

        unique_sorted = sorted(set(model_ids))
        return unique_sorted, latency_ms

    async def test_connection(self, model: str = "") -> dict[str, Any]:
        """Kiểm tra kết nối nhanh qua GET /models (fallback chat ping nếu 404)."""
        if not self.api_key:
            raise AIClientError(
                code="MISSING_API_KEY",
                message="Chưa nhập API key.",
                hint="Nhập API key vào ô cấu hình (hoặc thiết lập biến môi trường IRS_API_KEY) rồi thử lại.",
            )
        try:
            models, latency_ms = await self.list_models()
            model_found = (model in models) if (model and models) else None
            return {
                "ok": True,
                "method": "GET /models",
                "latency_ms": latency_ms,
                "models_count": len(models),
                "models_preview": models[:20],
                "selected_model_found": model_found,
                "message": f"Kết nối thành công ({latency_ms} ms, tìm thấy {len(models)} model).",
            }
        except AIClientError as err:
            if err.code == "HTTP_404" and model:
                res = await self.chat_completion(
                    messages=[{"role": "user", "content": "ping"}],
                    model=model,
                    temperature=0.0,
                    max_tokens=16,
                )
                return {
                    "ok": True,
                    "method": "POST /chat/completions",
                    "latency_ms": res.latency_ms,
                    "models_count": 0,
                    "models_preview": [],
                    "selected_model_found": True,
                    "message": (
                        f"Endpoint /models không bật, nhưng chat với '{model}' thành công ({res.latency_ms} ms)."
                    ),
                }
            raise

    async def chat_completion(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float = 0.25,
        max_tokens: int = 4096,
        response_format: Optional[dict[str, Any]] = None,
        stream: bool = False,
        on_chunk: Optional[Callable[[str], None]] = None,
    ) -> ChatResult:
        """
        Gọi POST {base}/chat/completions:
        - Tự fallback `max_tokens` -> `max_completion_tokens` khi provider yêu cầu.
        - Khi `stream=True`: gửi `stream_options: {"include_usage": True}`, đọc usage ở chunk cuối,
          và tự fallback không gửi `stream_options` nếu provider từ chối.
        - Nếu API không trả `usage`: ước tính token và đánh dấu `is_estimated=True` rõ ràng.
        """
        if not self.api_key:
            raise AIClientError(
                code="MISSING_API_KEY",
                message="Chưa cấu hình API key nên không thể gọi mô hình AI.",
                hint="Nhập API key và lưu cấu hình, hoặc dùng chế độ 'Tạo khung báo cáo mẫu' để thử nghiệm offline.",
            )
        selected_model = (model or "").strip()
        if not selected_model:
            raise AIClientError(
                code="MISSING_MODEL",
                message="Chưa chọn Model ID.",
                hint="Chọn model từ danh sách hoặc nhập tay (ví dụ: qwen3.8-flash).",
            )

        if stream:
            return await self._chat_completion_stream(
                messages=messages,
                model=selected_model,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                on_chunk=on_chunk,
            )

        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": selected_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": int(max_tokens),
        }
        if response_format:
            payload["response_format"] = response_format

        used_fallback = False
        t0 = time.perf_counter()
        response = await self._request_with_retry("POST", url, json_body=payload)

        if response.status_code >= 400:
            detail = _extract_error_detail(response, self.api_key)
            if _needs_max_completion_tokens(response.status_code, detail):
                used_fallback = True
                retry_payload = dict(payload)
                retry_payload.pop("max_tokens", None)
                retry_payload["max_completion_tokens"] = int(max_tokens)
                response = await self._request_with_retry("POST", url, json_body=retry_payload)

        if response.status_code in (400, 422) and "response_format" in payload:
            detail_rf = _extract_error_detail(response, self.api_key)
            if "response_format" in detail_rf.lower():
                retry_payload = dict(payload)
                retry_payload.pop("response_format", None)
                if used_fallback:
                    retry_payload.pop("max_tokens", None)
                    retry_payload["max_completion_tokens"] = int(max_tokens)
                response = await self._request_with_retry("POST", url, json_body=retry_payload)

        latency_ms = int((time.perf_counter() - t0) * 1000)

        if response.status_code >= 400:
            detail = _extract_error_detail(response, self.api_key)
            raise _map_http_error(response.status_code, detail, "/chat/completions", selected_model)

        try:
            body = response.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise AIClientError(
                code="INVALID_JSON",
                status_code=response.status_code,
                message="Phản hồi từ /chat/completions không phải JSON hợp lệ.",
                hint="Kiểm tra Base URL hoặc proxy có trả về đúng định dạng OpenAI API không.",
            ) from exc

        choices = body.get("choices") if isinstance(body, dict) else None
        if not isinstance(choices, list) or not choices:
            raise AIClientError(
                code="EMPTY_CHOICES",
                status_code=response.status_code,
                message="Máy chủ AI trả về danh sách 'choices' rỗng.",
                hint="Thử tăng max_tokens hoặc kiểm tra nội dung đầu vào có bị bộ lọc từ chối không.",
            )

        message_obj = choices[0].get("message") if isinstance(choices[0], dict) else None
        content = ""
        if isinstance(message_obj, dict):
            raw_content = message_obj.get("content", "")
            if isinstance(raw_content, list):
                parts = [
                    str(part.get("text", ""))
                    for part in raw_content
                    if isinstance(part, dict) and part.get("text")
                ]
                content = "\n".join(parts)
            else:
                content = str(raw_content or "")
        if not content.strip():
            raise AIClientError(
                code="EMPTY_CONTENT",
                status_code=response.status_code,
                message="Mô hình AI trả về nội dung rỗng.",
                hint="Tăng max_tokens (ví dụ 4096–8192) hoặc kiểm tra model có hỗ trợ chat completions không.",
            )

        raw_usage = body.get("usage") if isinstance(body, dict) else None
        usage = extract_usage_from_response(
            raw_usage,
            prompt_text=_concat_messages_text(messages),
            completion_text=content,
            calibration=self.calibration_factor,
        )

        return ChatResult(
            content=content,
            model=str(body.get("model") or selected_model),
            usage=usage,
            latency_ms=latency_ms,
            used_max_completion_tokens=used_fallback,
            used_streaming=False,
        )

    async def _chat_completion_stream(
        self,
        *,
        messages: list[dict[str, Any]],
        model: str,
        temperature: float,
        max_tokens: int,
        response_format: Optional[dict[str, Any]],
        on_chunk: Optional[Callable[[str], None]] = None,
    ) -> ChatResult:
        """Gọi streaming SSE với `stream_options.include_usage=True`, fallback khi provider không hỗ trợ."""
        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": int(max_tokens),
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if response_format:
            payload["response_format"] = response_format

        used_fallback = False
        stream_opts_fallback = False
        t0 = time.perf_counter()
        response = await self._request_with_retry("POST", url, json_body=payload, accept_sse=True)

        # Fallback stream_options nếu provider không hỗ trợ
        if response.status_code >= 400:
            detail = _extract_error_detail(response, self.api_key)
            retry_payload = dict(payload)
            changed = False
            if _rejects_stream_options(response.status_code, detail):
                retry_payload.pop("stream_options", None)
                stream_opts_fallback = True
                changed = True
            if _needs_max_completion_tokens(response.status_code, detail):
                retry_payload.pop("max_tokens", None)
                retry_payload["max_completion_tokens"] = int(max_tokens)
                used_fallback = True
                changed = True
            if changed:
                response = await self._request_with_retry(
                    "POST", url, json_body=retry_payload, accept_sse=True
                )

        latency_ms = int((time.perf_counter() - t0) * 1000)

        if response.status_code >= 400:
            detail = _extract_error_detail(response, self.api_key)
            raise _map_http_error(response.status_code, detail, "/chat/completions", model)

        content_parts: list[str] = []
        raw_usage: Optional[dict[str, Any]] = None
        returned_model = model

        for line in response.text.splitlines():
            stripped = line.strip()
            if not stripped or not stripped.startswith("data:"):
                continue
            data_str = stripped[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                chunk = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            if not isinstance(chunk, dict):
                continue
            if chunk.get("model"):
                returned_model = str(chunk["model"])
            if isinstance(chunk.get("usage"), dict):
                raw_usage = chunk["usage"]
            choices = chunk.get("choices")
            if isinstance(choices, list) and choices:
                delta = choices[0].get("delta") if isinstance(choices[0], dict) else None
                if isinstance(delta, dict) and delta.get("content"):
                    piece = str(delta["content"])
                    content_parts.append(piece)
                    if on_chunk is not None:
                        try:
                            on_chunk(piece)
                        except Exception:
                            pass

        content = "".join(content_parts)
        if not content.strip():
            raise AIClientError(
                code="EMPTY_CONTENT",
                status_code=response.status_code,
                message="Phản hồi streaming từ mô hình AI không có nội dung.",
                hint="Kiểm tra provider có hỗ trợ stream=true đúng chuẩn SSE OpenAI không.",
            )

        usage = extract_usage_from_response(
            raw_usage,
            prompt_text=_concat_messages_text(messages),
            completion_text=content,
            calibration=self.calibration_factor,
        )

        return ChatResult(
            content=content,
            model=returned_model,
            usage=usage,
            latency_ms=latency_ms,
            used_max_completion_tokens=used_fallback,
            used_streaming=True,
            stream_options_fallback=stream_opts_fallback,
        )
