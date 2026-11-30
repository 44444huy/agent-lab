"""Bộ não điều phối: vòng lặp agent. Không biết đang dùng Gemini hay Claude."""
import sys

from llm import call_llm
from tools import TOOL_SPECS, list_data_files, run_tool

MAX_STEPS = 10  # điều kiện dừng an toàn: không bao giờ lặp quá số vòng này

SYSTEM = (
    "Bạn là trợ lý phân tích dữ liệu. Dùng tool để đọc dữ liệu và tính toán, "
    "không tự đoán số liệu. Trả lời ngắn gọn bằng tiếng Việt.\n"
    f"Các file dữ liệu đang có: {', '.join(list_data_files())}"
)


def run_agent(question, tool_specs=TOOL_SPECS, run=run_tool, system=SYSTEM, max_steps=MAX_STEPS):
    """Trả về {"answer": chữ hoặc None, "steps": số vòng, "tool_calls": tổng số lần gọi tool}.
    Mặc định dùng tool của giai đoạn 1; sql_agent.py truyền vào bộ tool SQL; engineer.py cho nhiều vòng hơn."""
    messages = [{"role": "user", "content": question}]
    n_tools = 0

    for step in range(1, max_steps + 1):
        reply = call_llm(messages, tools=tool_specs, system=system)
        messages.append(reply)

        # Không gọi tool nữa -> LLM đã trả lời xong -> DỪNG
        if not reply["tool_calls"]:
            print(f"\n[vòng {step}] TRẢ LỜI: {reply['content']}")
            return {"answer": reply["content"], "steps": step, "tool_calls": n_tools, "messages": messages}

        # Có gọi tool -> chạy từng tool, đưa kết quả vào messages, rồi lặp lại
        for call in reply["tool_calls"]:
            result = run(call["name"], call["args"])
            n_tools += 1
            print(f"[vòng {step}] {call['name']}({call['args']}) -> {result[:150]!r}")
            messages.append({"role": "tool", "name": call["name"], "content": result})

    print(f"\n[dừng] quá {max_steps} vòng mà chưa có câu trả lời")
    return {"answer": None, "steps": max_steps, "tool_calls": n_tools, "messages": messages}


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "Đội nào có hiệu số bàn thắng bại cao nhất? Hiệu số là bao nhiêu?"
    print("CÂU HỎI:", question)
    run_agent(question)
