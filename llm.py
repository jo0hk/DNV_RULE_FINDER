"""
llm.py — LLM을 호출하는 부분만 모아 둔 파일

    API:  anthropic / openai / gemini  (.env에 키를 넣는다)
    로컬: ollama  (키 없음. .env에 LLM_PROVIDER=ollama, 이 컴퓨터에서 Ollama가 실행 중이어야 한다)
"""
import json
import os
import urllib.error
import urllib.request

import config 

KEY_NAMES = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}
DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-5-5",
    "openai": "gpt-6.1-sol",
    "gemini": "gemini-3.5-flash-lite",
    "ollama": "qwen3.5:4b",
}

# 로컬 모델(Ollama) 설정
OLLAMA_URL = os.getenv("OLLAMA_URL") or "http://127.0.0.1:11434"
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX") or 8192)      # 입력 + 출력 토큰 상한
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT") or 900)       # 초. CPU에서는 한 번에 몇 분 걸린다


def pick_provider():
    """.env에 LLM_PROVIDER가 있으면 그것을, 없으면 키가 채워진 회사를 고른다"""
    chosen = os.getenv("LLM_PROVIDER", "").strip().lower()
    if chosen:
        return chosen
    for provider, key_name in KEY_NAMES.items():
        if os.getenv(key_name):
            return provider
    return None 


PROVIDER = pick_provider()
MODEL = os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(PROVIDER)


def ollama_chat(system, user, tools=None, max_tokens=1500):
    """이 컴퓨터의 Ollama에 요청하고 답변 message(content, tool_calls)를 돌려받는다"""
    body = {
        "model": MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "stream": False,
        "think": False,
        "truncate": False,          # 입력이 num_ctx보다 길면 몰래 자르지 말고 오류를 낸다
        "options": {"num_ctx": OLLAMA_NUM_CTX, "num_predict": max_tokens, "temperature": 0},
    }
    if tools:
        body["tools"] = [{"type": "function", "function": t} for t in tools]
    request = urllib.request.Request(OLLAMA_URL + "/api/chat", json.dumps(body).encode("utf-8"),
                                     {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=OLLAMA_TIMEOUT) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Ollama error {error.code}: {error.read().decode('utf-8', 'replace')[:300]}") from error
    if data.get("done_reason") == "length":
        raise RuntimeError(f"Ollama output was cut off at {max_tokens} tokens")
    return data["message"]


def chat(system, user):
    """system(역할·규칙)과 user(질문) 글을 보내고, 모델의 답변 글을 돌려받는다"""
    if PROVIDER == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(block.text for block in response.content if block.type == "text")

    if PROVIDER == "openai":
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        response = client.responses.create(model=MODEL, instructions=system, input=user)
        return response.output_text

    if PROVIDER == "gemini":
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        response = client.models.generate_content(
            model=MODEL,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        return response.text

    if PROVIDER == "ollama":
        return ollama_chat(system, user)["content"]

    raise SystemExit(f"알 수 없는 LLM_PROVIDER 입니다: {PROVIDER} (anthropic / openai / gemini / ollama 중 하나)")


def call_function(system, user, tools):
    """모델이 tools 중 하나를 반드시 고르게 하고, 고른 함수 이름과 인자를 돌려받는다.

    tools: [{"name", "description", "parameters"(JSON schema)}, ...]
    반환:  {"name": 함수 이름, "args": 인자 dict}

    Gemini는 함수 호출 기능(function calling, mode ANY)을 쓴다.
    Ollama도 함수 호출 기능을 쓰지만, 반드시 고르게 강제하지는 못해서 안 고르면 오류로 처리한다.
    다른 회사 모델은 같은 내용을 JSON으로 답하게 해서 받는다 (chat 사용).
    """
    if PROVIDER == "gemini":
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        declarations = [types.FunctionDeclaration(name=t["name"], description=t["description"],
                                                  parameters_json_schema=t["parameters"]) for t in tools]
        response = client.models.generate_content(
            model=MODEL,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                tools=[types.Tool(function_declarations=declarations)],
                tool_config=types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode="ANY")),
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        calls = response.function_calls or []
        if not calls:
            raise ValueError(f"model did not call a function: {response.text!r}")
        return {"name": calls[0].name, "args": dict(calls[0].args or {})}

    if PROVIDER == "ollama":
        message = ollama_chat(system, user, tools, max_tokens=600)
        calls = message.get("tool_calls") or []
        if not calls:
            raise ValueError(f"model did not call a function: {message.get('content')!r}")
        function = calls[0]["function"]
        return {"name": function["name"], "args": dict(function.get("arguments") or {})}

    import re
    catalog = json.dumps(tools, ensure_ascii=False, indent=1)
    text = chat(system + "\n\nAvailable functions (JSON schema):\n" + catalog +
                '\n\nAnswer with JSON only: {"name": "<function name>", "args": {...}}', user)
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise ValueError(f"model did not return JSON: {text!r}")
    data = json.loads(match.group(0))
    return {"name": data["name"], "args": data.get("args") or {}}
