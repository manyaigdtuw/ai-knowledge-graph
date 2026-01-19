import requests
import json
import re
import os

def call_llm(model, user_prompt, system_prompt=None, max_tokens=1000, temperature=0.2):
    base_url = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1/chat/completions")
    api_key = os.getenv("LLM_API_KEY", "ollama")

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {api_key}"
    }

    messages = []

    if system_prompt:
        messages.append({
            'role': 'system',
            'content': system_prompt
        })

    messages.append({
        'role': 'user',
        'content': user_prompt
    })

    payload = {
        'model': model,
        'messages': messages,
        'max_tokens': max_tokens,
        'temperature': temperature
    }

    try:
        response = requests.post(
            base_url,
            headers=headers,
            json=payload,
            timeout=120
        )

        if response.status_code == 200:
            return response.json()['choices'][0]['message']['content']
        else:
            print(f"API request failed: {response.text}")
            return None
    except Exception as e:
        print(f"Error calling LLM: {e}")
        return None

def extract_json_from_text(text):
    if not text:
        return None

    code_block_pattern = r'```(?:json)?\s*([\s\S]*?)```'
    code_match = re.search(code_block_pattern, text)
    if code_match:
        text = code_match.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start_idx = text.find('[')
        if start_idx == -1:
            return None

        bracket_count = 0
        for i in range(start_idx, len(text)):
            if text[i] == '[':
                bracket_count += 1
            elif text[i] == ']':
                bracket_count -= 1
                if bracket_count == 0:
                    json_str = text[start_idx:i+1]
                    try:
                        return json.loads(json_str)
                    except:
                        pass
                    break
        return None
