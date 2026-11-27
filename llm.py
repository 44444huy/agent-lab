"""Cổng duy nhất nói chuyện với LLM. Đổi nhà cung cấp thì chỉ sửa file này.

Định dạng messages của mình (trung lập, không riêng Gemini):
  {"role": "user",      "content": "câu hỏi"}
  {"role": "assistant", "content": "câu trả lời", "tool_calls": [{"name", "args", "signature"}]}
  {"role": "tool",      "name": "calculator", "content": "kết quả"}
"""
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

MODEL = "gemini-3.5-flash-lite"  # 3.5-flash hay 503 ở gói miễn phí
MAX_RETRIES = 3

# timeout tính bằng mili giây; tắt retry của SDK để tự kiểm soát bên dưới
client = genai.Client(http_options={"timeout": 30000, "retry_options": {"attempts": 1}})

# Bộ đếm chi phí (giai đoạn 3). eval3.py gọi reset_usage() trước mỗi lần chạy, đọc USAGE sau đó.
USAGE = {"calls": 0, "prompt_tokens": 0, "total_tokens": 0}


def reset_usage():
    for k in USAGE:
        USAGE[k] = 0


class DailyQuotaExceeded(Exception):
    """Hết hạn mức request theo NGÀY (gói miễn phí: 500/ngày/model). Thử lại trong ngày là vô ích."""


# ---------- Phiên dịch: định dạng của mình -> Gemini ----------

def to_gemini(messages):
    contents = []
    for m in messages:
        if m["role"] == "user":
            contents.append(types.Content(role="user", parts=[types.Part(text=m["content"])]))

        elif m["role"] == "assistant":
            parts = []
            if m.get("content"):
                parts.append(types.Part(text=m["content"]))
            for call in m.get("tool_calls", []):
                parts.append(types.Part(
                    function_call=types.FunctionCall(name=call["name"], args=call["args"]),
                    thought_signature=call.get("signature"),
                ))
            contents.append(types.Content(role="model", parts=parts))

        elif m["role"] == "tool":
            part = types.Part(function_response=types.FunctionResponse(
                name=m["name"], response={"result": m["content"]}))
            # Gemini muốn mọi kết quả tool của cùng một lượt nằm chung một tin nhắn
            if contents and contents[-1].parts[0].function_response:
                contents[-1].parts.append(part)
            else:
                contents.append(types.Content(role="user", parts=[part]))
    return contents


def tools_to_gemini(tool_specs):
    return [types.Tool(function_declarations=[
        types.FunctionDeclaration(
            name=t["name"], description=t["description"], parameters_json_schema=t["parameters"])
        for t in tool_specs
    ])]


# ---------- Phiên dịch: Gemini -> định dạng của mình ----------

def from_gemini(response):
    text, tool_calls = "", []
    for part in response.candidates[0].content.parts:
        if part.function_call:
            tool_calls.append({
                "name": part.function_call.name,
                "args": dict(part.function_call.args or {}),
                "signature": part.thought_signature,
            })
        elif part.text:
            text += part.text
    return {"role": "assistant", "content": text, "tool_calls": tool_calls}


# ---------- Hàm chính ----------

def call_llm(messages, tools=None, system=None):
    """Trả về một message assistant: có 'content' (chữ) và/hoặc 'tool_calls'."""
    config = types.GenerateContentConfig(
        system_instruction=system,
        tools=tools_to_gemini(tools) if tools else None,
    )
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=MODEL, contents=to_gemini(messages), config=config)
            meta = response.usage_metadata
            USAGE["calls"] += 1
            USAGE["prompt_tokens"] += (meta.prompt_token_count or 0) if meta else 0
            USAGE["total_tokens"] += (meta.total_token_count or 0) if meta else 0
            return from_gemini(response)
        except errors.ClientError as e:
            # 4xx: lỗi phía mình, thử lại vô ích — TRỪ 429 (gọi quá nhanh): đợi là hết
            if e.code != 429 or attempt == MAX_RETRIES:
                raise
            if "PerDay" in str(e):  # hết hạn mức NGÀY: đợi 30s vô ích -> dừng ngay
                raise DailyQuotaExceeded(str(e)[:200]) from e
            wait = 30  # giới hạn tính theo phút -> đợi nửa phút cho quota hồi
            print(f"[llm] 429 quá giới hạn request, lần {attempt}, đợi {wait}s rồi thử lại")
            time.sleep(wait)
        except errors.ServerError as e:
            if attempt == MAX_RETRIES:
                raise
            wait = 2 ** attempt  # 2s, 4s, ...
            print(f"[llm] {e.code} lần {attempt}, đợi {wait}s rồi thử lại")
            time.sleep(wait)



    
