import os
import json
import time
import requests
from typing import List, Dict, Any, Optional, Generator
from google import genai
from google.genai import types
from cortex.config import CortexConfig, CONFIG_DIR
from cortex.tools import registry
from cortex.cache import response_cache

AUTH_KEYS_FILE = CONFIG_DIR / "auth_keys.json"


class MultiAuthKeyRotator:
    """
    Multi-Account / Multi-API Key Auth Rotator & Load Balancer.
    Rotates API keys seamlessly when encountering 429 Rate Limits, 403, 401, or 503 errors.
    Supports pooling multiple keys per provider (Claude, OpenAI, Custom, OpenRouter, Gemini).
    """
    def __init__(self):
        self.pools: Dict[str, List[str]] = {
            "custom": [],
            "openrouter": [],
            "openai": [],
            "gemini": []
        }
        self.active_index: Dict[str, int] = {
            "custom": 0,
            "openrouter": 0,
            "openai": 0,
            "gemini": 0
        }
        self.key_stats: Dict[str, Dict[str, int]] = {}
        self._load_pools()

    def _load_pools(self):
        # Load from environment variables comma-separated
        for p in ["custom", "openrouter", "openai", "gemini"]:
            env_val = os.getenv(f"{p.upper()}_API_KEYS") or os.getenv(f"{p.upper()}_API_KEY")
            if env_val:
                keys = [k.strip() for k in env_val.split(",") if k.strip()]
                self.pools[p] = keys

        # Load from file ~/.cortex/auth_keys.json if present
        if AUTH_KEYS_FILE.exists():
            try:
                with open(AUTH_KEYS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for p, keys in data.get("pools", {}).items():
                        if isinstance(keys, list) and keys:
                            self.pools[p] = list(set(self.pools.get(p, []) + keys))
            except Exception:
                pass

    def save_pools(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with open(AUTH_KEYS_FILE, "w", encoding="utf-8") as f:
            json.dump({"pools": self.pools}, f, indent=2)

    def add_key(self, provider: str, key: str):
        provider = provider.lower()
        if provider not in self.pools:
            self.pools[provider] = []
        if key not in self.pools[provider]:
            self.pools[provider].append(key)
            self.save_pools()

    def get_active_key(self, provider: str, default_key: Optional[str] = None) -> Optional[str]:
        provider = provider.lower()
        pool = self.pools.get(provider, [])
        if not pool:
            return default_key
        
        idx = self.active_index.get(provider, 0) % len(pool)
        return pool[idx]

    def rotate_key(self, provider: str, reason: str = "Rate Limit (429)") -> Optional[str]:
        provider = provider.lower()
        pool = self.pools.get(provider, [])
        if not pool or len(pool) <= 1:
            return None
        
        old_idx = self.active_index.get(provider, 0)
        new_idx = (old_idx + 1) % len(pool)
        self.active_index[provider] = new_idx
        
        new_key = pool[new_idx]
        masked_key = f"{new_key[:6]}...{new_key[-4:]}" if len(new_key) > 10 else "***"
        print(f"\n[🔄 MultiAuth Rotator] Key rotated for '{provider}' due to {reason}. Switched to key #{new_idx+1} ({masked_key})")
        return new_key

    def get_status(self) -> Dict[str, Any]:
        return {
            "pools": {p: len(keys) for p, keys in self.pools.items()},
            "active_indices": self.active_index
        }


auth_rotator = MultiAuthKeyRotator()


class LLMProvider:
    def __init__(self, config: CortexConfig):
        self.config = config
        self.gemini_client = None

    def get_gemini_tools(self) -> List[types.FunctionDeclaration]:
        func_declarations = []
        for tool in registry.list_tools():
            func_declarations.append(
                types.FunctionDeclaration(
                    name=tool.name,
                    description=tool.description,
                    parameters=tool.parameters
                )
            )
        return [types.Tool(function_declarations=func_declarations)]

    def get_openai_tools(self) -> List[Dict[str, Any]]:
        tools = []
        for tool in registry.list_tools():
            tools.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters
                }
            })
        return tools

    def generate(self, messages: List[Dict[str, Any]], system_instruction: str = "") -> Dict[str, Any]:
        provider = self.config.default_provider.lower()
        model = self.config.default_model

        # Check prompt cache to save tokens
        cached = response_cache.get_cached_response(provider, model, messages, system_instruction)
        if cached:
            print("\n[⚡ Cortex Token Saver] Returning cached response (0 tokens consumed)")
            return cached

        if provider in ["custom", "openrouter", "openai"]:
            res = self._generate_openai_compatible(messages, system_instruction)
        else:
            res = self._generate_gemini(messages, system_instruction)

        # Cache response for future identical queries
        if res and res.get("text"):
            response_cache.cache_response(provider, model, messages, res, system_instruction, tokens_saved=len(res.get("text", "").split()))

        return res

    def _generate_openai_compatible(self, messages: List[Dict[str, Any]], system_instruction: str = "") -> Dict[str, Any]:
        provider = self.config.default_provider.lower()
        
        if provider == "custom":
            default_key = self.config.custom_api_key or os.getenv("CUSTOM_API_KEY") or self.config.openai_api_key
            base_url = self.config.custom_base_url
        elif provider == "openrouter":
            default_key = self.config.openrouter_api_key or os.getenv("OPENROUTER_API_KEY")
            base_url = self.config.openrouter_base_url
        else:
            default_key = self.config.openai_api_key or os.getenv("OPENAI_API_KEY")
            base_url = "https://api.openai.com/v1"

        api_key = auth_rotator.get_active_key(provider, default_key)

        if not api_key:
            raise ValueError(f"API Key is not set for provider '{provider}'. Run `cortex config` or set environment variable.")

        endpoint = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        formatted_messages = []
        if system_instruction:
            formatted_messages.append({"role": "system", "content": system_instruction})

        for msg in messages:
            role = msg.get("role")
            if role == "user":
                formatted_messages.append({"role": "user", "content": msg["content"]})
            elif role == "model" or role == "assistant":
                msg_obj = {"role": "assistant"}
                if msg.get("content"):
                    msg_obj["content"] = msg["content"]
                if msg.get("tool_calls"):
                    msg_obj["tool_calls"] = [
                        {
                            "id": f"call_{i}",
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": json.dumps(tc["args"])
                            }
                        }
                        for i, tc in enumerate(msg["tool_calls"])
                    ]
                formatted_messages.append(msg_obj)
            elif role == "tool":
                formatted_messages.append({
                    "role": "tool",
                    "content": str(msg["content"]),
                    "tool_call_id": "call_0"
                })

        payload = {
            "model": self.config.default_model,
            "messages": formatted_messages,
            "tools": self.get_openai_tools(),
            "temperature": 0.2
        }

        # Multi-Auth Failover Loop for 429/403/503 HTTP Rate Limit errors
        max_retries = 3
        for attempt in range(max_retries):
            response = requests.post(endpoint, headers=headers, json=payload, timeout=60)
            if response.status_code == 200:
                break
            elif response.status_code in [429, 401, 403, 503]:
                rotated = auth_rotator.rotate_key(provider, f"HTTP {response.status_code}")
                if rotated:
                    headers["Authorization"] = f"Bearer {rotated}"
                    continue
                else:
                    raise ValueError(f"API Error ({response.status_code}): {response.text}")
            else:
                raise ValueError(f"API Error ({response.status_code}): {response.text}")

        data = response.json()
        choice = data.get("choices", [{}])[0].get("message", {})

        result = {"text": choice.get("content") or "", "tool_calls": []}

        if choice.get("tool_calls"):
            for tc in choice["tool_calls"]:
                func = tc.get("function", {})
                args = func.get("arguments", "{}")
                try:
                    args_dict = json.loads(args) if isinstance(args, str) else args
                except Exception:
                    args_dict = {}
                result["tool_calls"].append({
                    "name": func.get("name"),
                    "args": args_dict
                })

        return result

    def generate_stream(self, messages: List[Dict[str, Any]], system_instruction: str = "") -> Generator[Dict[str, Any], None, None]:
        provider = self.config.default_provider.lower()
        if provider in ["custom", "openrouter", "openai"]:
            yield from self._generate_openai_compatible_stream(messages, system_instruction)
        else:
            yield from self._generate_gemini_stream(messages, system_instruction)

    def _generate_openai_compatible_stream(self, messages: List[Dict[str, Any]], system_instruction: str = "") -> Generator[Dict[str, Any], None, None]:
        provider = self.config.default_provider.lower()
        
        if provider == "custom":
            default_key = self.config.custom_api_key or os.getenv("CUSTOM_API_KEY") or self.config.openai_api_key
            base_url = self.config.custom_base_url
        elif provider == "openrouter":
            default_key = self.config.openrouter_api_key or os.getenv("OPENROUTER_API_KEY")
            base_url = self.config.openrouter_base_url
        else:
            default_key = self.config.openai_api_key or os.getenv("OPENAI_API_KEY")
            base_url = "https://api.openai.com/v1"

        api_key = auth_rotator.get_active_key(provider, default_key)

        if not api_key:
            raise ValueError(f"API Key is not set for provider '{provider}'")

        endpoint = f"{base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        formatted_messages = []
        if system_instruction:
            formatted_messages.append({"role": "system", "content": system_instruction})

        for msg in messages:
            role = msg.get("role")
            if role == "user":
                formatted_messages.append({"role": "user", "content": msg["content"]})
            elif role == "model" or role == "assistant":
                msg_obj = {"role": "assistant"}
                if msg.get("content"):
                    msg_obj["content"] = msg["content"]
                if msg.get("tool_calls"):
                    msg_obj["tool_calls"] = [
                        {
                            "id": f"call_{i}",
                            "type": "function",
                            "function": {
                                "name": tc["name"],
                                "arguments": json.dumps(tc["args"])
                            }
                        }
                        for i, tc in enumerate(msg["tool_calls"])
                    ]
                formatted_messages.append(msg_obj)
            elif role == "tool":
                formatted_messages.append({
                    "role": "tool",
                    "content": str(msg["content"]),
                    "tool_call_id": "call_0"
                })

        payload = {
            "model": self.config.default_model,
            "messages": formatted_messages,
            "tools": self.get_openai_tools(),
            "temperature": 0.2,
            "stream": True
        }

        response = requests.post(endpoint, headers=headers, json=payload, timeout=120, stream=True)
        if response.status_code in [429, 401, 403, 503]:
            rotated = auth_rotator.rotate_key(provider, f"HTTP {response.status_code}")
            if rotated:
                headers["Authorization"] = f"Bearer {rotated}"
                response = requests.post(endpoint, headers=headers, json=payload, timeout=120, stream=True)

        if response.status_code != 200:
            raise ValueError(f"API Error ({response.status_code}): {response.text}")

        tool_calls_buffer = {}
        for line in response.iter_lines():
            if not line:
                continue
            line = line.decode('utf-8')
            if line.startswith("data: "):
                data_str = line[6:]
                if data_str.strip() == "[DONE]":
                    break
                try:
                    data = json.loads(data_str)
                    choice = data.get("choices", [{}])[0]
                    delta = choice.get("delta", {})
                    
                    if delta.get("content"):
                        yield {"type": "text", "content": delta["content"]}
                    
                    if delta.get("tool_calls"):
                        for tc in delta["tool_calls"]:
                            idx = tc.get("index", 0)
                            if idx not in tool_calls_buffer:
                                tool_calls_buffer[idx] = {"id": tc.get("id", ""), "name": "", "arguments": ""}
                            func = tc.get("function", {})
                            if func.get("name"):
                                tool_calls_buffer[idx]["name"] = func["name"]
                            if func.get("arguments"):
                                tool_calls_buffer[idx]["arguments"] += func["arguments"]
                        
                        for idx, tc_data in tool_calls_buffer.items():
                            if tc_data["name"]:
                                yield {"type": "tool_call_partial", "index": idx, "name": tc_data["name"], "arguments": tc_data["arguments"]}
                except json.JSONDecodeError:
                    pass
        
        for idx, tc_data in tool_calls_buffer.items():
            if tc_data["name"]:
                try:
                    args_dict = json.loads(tc_data["arguments"])
                except Exception:
                    args_dict = {}
                yield {"type": "tool_call", "name": tc_data["name"], "args": args_dict}

    def _generate_gemini(self, messages: List[Dict[str, Any]], system_instruction: str = "") -> Dict[str, Any]:
        default_key = self.config.gemini_api_key or os.getenv("GEMINI_API_KEY")
        api_key = auth_rotator.get_active_key("gemini", default_key)

        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set. Run `cortex config` or set GEMINI_API_KEY environment variable.")
            
        if not self.gemini_client:
            self.gemini_client = genai.Client(api_key=api_key)

        tools = self.get_gemini_tools()
        contents = []
        for msg in messages:
            role = msg.get("role")
            if role == "user":
                contents.append(types.Content(role="user", parts=[types.Part.from_text(text=msg["content"])]))
            elif role == "model" or role == "assistant":
                parts = []
                if msg.get("content"):
                    parts.append(types.Part.from_text(text=msg["content"]))
                if msg.get("tool_calls"):
                    for tc in msg["tool_calls"]:
                        parts.append(
                            types.Part.from_function_call(
                                name=tc["name"],
                                args=tc["args"]
                            )
                        )
                contents.append(types.Content(role="model", parts=parts))
            elif role == "tool":
                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_function_response(
                                name=msg["name"],
                                response={"result": msg["content"]}
                            )
                        ]
                    )
                )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=tools,
            temperature=0.2
        )

        response = self.gemini_client.models.generate_content(
            model=self.config.default_model,
            contents=contents,
            config=config
        )

        result = {"text": "", "tool_calls": []}

        if response.function_calls:
            for fc in response.function_calls:
                result["tool_calls"].append({
                    "name": fc.name,
                    "args": dict(fc.args) if fc.args else {}
                })

        if response.text:
            result["text"] = response.text

        return result

    def _generate_gemini_stream(self, messages: List[Dict[str, Any]], system_instruction: str = "") -> Generator[Dict[str, Any], None, None]:
        default_key = self.config.gemini_api_key or os.getenv("GEMINI_API_KEY")
        api_key = auth_rotator.get_active_key("gemini", default_key)

        if not api_key:
            raise ValueError("GEMINI_API_KEY is not set")

        if not self.gemini_client:
            self.gemini_client = genai.Client(api_key=api_key)

        tools = self.get_gemini_tools()
        contents = []
        for msg in messages:
            role = msg.get("role")
            if role == "user":
                contents.append(types.Content(role="user", parts=[types.Part.from_text(text=msg["content"])]))
            elif role == "model" or role == "assistant":
                parts = []
                if msg.get("content"):
                    parts.append(types.Part.from_text(text=msg["content"]))
                if msg.get("tool_calls"):
                    for tc in msg["tool_calls"]:
                        parts.append(
                            types.Part.from_function_call(
                                name=tc["name"],
                                args=tc["args"]
                            )
                        )
                contents.append(types.Content(role="model", parts=parts))
            elif role == "tool":
                contents.append(
                    types.Content(
                        role="user",
                        parts=[
                            types.Part.from_function_response(
                                name=msg["name"],
                                response={"result": msg["content"]}
                            )
                        ]
                    )
                )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=tools,
            temperature=0.2
        )

        response = self.gemini_client.models.generate_content_stream(
            model=self.config.default_model,
            contents=contents,
            config=config
        )

        for chunk in response:
            if chunk.function_calls:
                for fc in chunk.function_calls:
                    yield {"type": "tool_call", "name": fc.name, "args": dict(fc.args) if fc.args else {}}
            if chunk.text:
                yield {"type": "text", "content": chunk.text}