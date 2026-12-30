"""OpenAI-compatible LLM client defaulting to Zhipu GLM-4-Flash with optional lab fallback.

Reads environment variables or local JSON config (supporting safe AST-only API_KEY extraction
without executing external scripts).
"""
import ast
import json
import logging
import math
import os
import random
import socket
import time
import urllib.error
import urllib.request
from email.utils import parsedate_to_datetime
from pathlib import Path

from agent_policy import read_policy
from provider import ProviderError, ProviderNotConfigured

ZHIPU_MODEL = 'glm-4-flash'
ZHIPU_MODEL_LABEL = '智谱 GLM-4-Flash'
ZHIPU_DEFAULT_BASE_URL = 'https://open.bigmodel.cn/api/paas/v4'
ZHIPU_DEFAULT_MAX_TOKENS = 4096

LAB_MODEL = 'qwen3.8-27b'
LAB_MODEL_LABEL = '实验室 Qwen3.8 27B'

MODEL = ZHIPU_MODEL
MODEL_LABEL = ZHIPU_MODEL_LABEL
DEFAULT_ZHIPU_CONFIG = Path(__file__).with_name('zhipu.local.json')
DEFAULT_CONFIG = Path(__file__).with_name('lab.local.json')


def _is_zhipu_profile(config):
    provider = str(config.get('provider') or '').strip().lower()
    base = str(config.get('base_url') or '').strip().lower()
    model = str(config.get('model') or '').strip().lower()
    return provider == 'zhipu' or 'bigmodel.cn' in base or model.startswith('glm')


def _parse_float(raw, default):
    if raw is None or not str(raw).strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _parse_int(raw, default):
    if raw is None or not str(raw).strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _extract_ast_api_key(source_path):
    tree = ast.parse(source_path.read_text(encoding='utf-8-sig'))
    key = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'API_KEY' for t in node.targets):
            key = ast.literal_eval(node.value)
    if not isinstance(key, str) or not key.strip():
        raise ValueError('Empty API_KEY')
    return key.strip()


def _load_json_config(path, provider_name, defaults):
    try:
        config = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(config, dict):
            raise ValueError('Config must be a JSON object')
        direct_key = config.get('api_key')
        if isinstance(direct_key, str) and direct_key.strip():
            key = direct_key.strip()
        else:
            key = _extract_ast_api_key(Path(config['credential_source']))
        merged = {**defaults, **config, 'provider': provider_name, 'api_key': key}
        return merged
    except (OSError, ValueError, KeyError, SyntaxError, TypeError):
        raise ProviderNotConfigured(f'无法读取模型配置或凭据，请检查 {path} 及凭据设置。') from None


def read_config():
    explicit_provider = (os.environ.get('ROUND_LLM_PROVIDER') or '').strip().lower()
    if explicit_provider not in ('', 'zhipu', 'lab'):
        raise ProviderNotConfigured(f'不支持的模型提供方 ROUND_LLM_PROVIDER={explicit_provider!r}，请设为 zhipu 或 lab。')

    if explicit_provider == 'lab':
        env_base = (os.environ.get('ROUND_LAB_BASE_URL') or '').strip()
        env_key = (os.environ.get('ROUND_LAB_API_KEY') or '').strip()
        if env_base and env_key:
            return {
                'provider': 'lab',
                'base_url': env_base,
                'api_key': env_key,
                'model': (os.environ.get('ROUND_LAB_MODEL') or LAB_MODEL).strip(),
                'model_label': (os.environ.get('ROUND_LAB_MODEL_LABEL') or LAB_MODEL_LABEL).strip(),
                'timeout_seconds': _parse_float(os.environ.get('ROUND_LAB_TIMEOUT_SECONDS'), 60.0),
                'max_tokens': _parse_int(os.environ.get('ROUND_LAB_MAX_TOKENS'), 8192),
            }
        lab_cfg_env = (os.environ.get('ROUND_LAB_CONFIG') or '').strip()
        path = Path(lab_cfg_env) if lab_cfg_env else DEFAULT_CONFIG
        return _load_json_config(path, 'lab', {'model': LAB_MODEL, 'model_label': LAB_MODEL_LABEL})

    env_zhipu_key = (os.environ.get('ROUND_ZHIPU_API_KEY') or os.environ.get('ZHIPU_API_KEY') or '').strip()
    if env_zhipu_key:
        return {
            'provider': 'zhipu',
            'base_url': (os.environ.get('ROUND_ZHIPU_BASE_URL') or ZHIPU_DEFAULT_BASE_URL).strip(),
            'api_key': env_zhipu_key,
            'model': (os.environ.get('ROUND_ZHIPU_MODEL') or ZHIPU_MODEL).strip(),
            'model_label': (os.environ.get('ROUND_ZHIPU_MODEL_LABEL') or ZHIPU_MODEL_LABEL).strip(),
            'timeout_seconds': _parse_float(os.environ.get('ROUND_ZHIPU_TIMEOUT_SECONDS'), 60.0),
            'max_tokens': _parse_int(os.environ.get('ROUND_ZHIPU_MAX_TOKENS'), ZHIPU_DEFAULT_MAX_TOKENS),
        }

    zhipu_cfg_env = (os.environ.get('ROUND_ZHIPU_CONFIG') or '').strip()
    if zhipu_cfg_env or DEFAULT_ZHIPU_CONFIG.is_file():
        zhipu_path = Path(zhipu_cfg_env) if zhipu_cfg_env else DEFAULT_ZHIPU_CONFIG
        return _load_json_config(
            zhipu_path,
            'zhipu',
            {
                'base_url': ZHIPU_DEFAULT_BASE_URL,
                'model': ZHIPU_MODEL,
                'model_label': ZHIPU_MODEL_LABEL,
                'timeout_seconds': 60,
                'max_tokens': ZHIPU_DEFAULT_MAX_TOKENS,
            },
        )

    if explicit_provider == '' and (os.environ.get('ROUND_LAB_CONFIG') or '').strip():
        lab_path = Path(os.environ['ROUND_LAB_CONFIG'])
        return _load_json_config(lab_path, 'lab', {'model': LAB_MODEL, 'model_label': LAB_MODEL_LABEL})

    raise ProviderNotConfigured(
        '智谱 GLM-4-Flash 尚未配置，请设置环境变量 ZHIPU_API_KEY（或 ROUND_ZHIPU_API_KEY），'
        '或创建 backend/zhipu.local.json 并填入 api_key。'
    )


def active_model():
    try:
        cfg = read_config()
        return cfg.get('model') or MODEL
    except ProviderNotConfigured:
        explicit_provider = (os.environ.get('ROUND_LLM_PROVIDER') or '').strip().lower()
        return LAB_MODEL if explicit_provider == 'lab' else ZHIPU_MODEL


def provider_status():
    try:
        cfg = read_config()
        provider_name = cfg.get('provider') or ('zhipu' if _is_zhipu_profile(cfg) else 'lab')
        return {
            'model': cfg.get('model') or MODEL,
            'model_label': cfg.get('model_label') or MODEL_LABEL,
            'configured': True,
            'provider_status': 'configured_unverified',
            'provider': provider_name,
        }
    except ProviderNotConfigured:
        explicit_provider = (os.environ.get('ROUND_LLM_PROVIDER') or '').strip().lower()
        if explicit_provider == 'lab':
            return {
                'model': LAB_MODEL,
                'model_label': LAB_MODEL_LABEL,
                'configured': False,
                'provider_status': 'configuration_error',
                'provider': 'lab',
            }
        return {
            'model': ZHIPU_MODEL,
            'model_label': ZHIPU_MODEL_LABEL,
            'configured': False,
            'provider_status': 'missing_api_key',
            'provider': 'zhipu',
        }


def _http_error(status, detail):
    context_error = status == 400 and any(x in detail for x in ('context length', 'context_length', 'input_tokens', 'too many tokens'))
    logging.warning('Model request rejected: status=%s category=%s', status, 'context_limit' if context_error else 'request_rejected')
    if context_error:
        hint = '检索数据超出模型可处理的范围，请指定选手或赛事后重试。'
    elif status == 400:
        hint = '模型服务未能接受本次分析请求，请重新提交；若持续出现，请检查模型接口配置。'
    elif status in (401, 403):
        hint = '模型服务认证失败，请检查账户权限或凭据配置。'
    elif status == 429:
        hint = '模型服务繁忙或请求额度不足，请稍后重试。'
    else:
        hint = '模型服务暂时不可用，请稍后重试。'
    return ProviderError(f'{hint}（HTTP {status}）')


def retry_delay(header, attempt, policy):
    """Respect a server wait hint; do not retry sooner than a long Retry-After."""
    delay = None
    if header:
        try:
            delay = float(header)
        except (TypeError, ValueError):
            try:
                delay = parsedate_to_datetime(header).timestamp() - time.time()
            except (TypeError, ValueError, OverflowError):
                pass
    if delay is None or not math.isfinite(delay):
        delay = policy['retry_base_seconds'] * (2 ** attempt) * random.uniform(1, 1.25)
    return max(0, delay)


def request_chat(messages, tools=None, require_tool=False, timeout_seconds=None, force_text=False, policy=None):
    policy = policy or read_policy()
    config = read_config()
    is_zhipu = _is_zhipu_profile(config)
    model_name = config.get('model') or (ZHIPU_MODEL if is_zhipu else LAB_MODEL)
    base = config.get('base_url')
    timeout = config.get('timeout_seconds', 60)
    budget = config.get('max_tokens', ZHIPU_DEFAULT_MAX_TOKENS if is_zhipu else 8192)
    if not isinstance(base, str) or not base.startswith(('https://', 'http://')):
        raise ProviderNotConfigured('模型服务 base_url 配置无效。')
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 1 <= timeout <= 180:
        raise ProviderNotConfigured('timeout_seconds 需在1–180之间。')
    if isinstance(budget, bool) or not isinstance(budget, int) or not 256 <= budget <= 65536:
        raise ProviderNotConfigured('max_tokens 需在256–65536之间。')
    if timeout_seconds is not None:
        timeout = min(timeout, timeout_seconds)
    if timeout <= 0:
        raise ProviderError('模型服务请求超时，请重试。')
    effective_budget = min(budget, ZHIPU_DEFAULT_MAX_TOKENS) if is_zhipu else budget
    deadline = time.monotonic() + timeout
    payload = {
        'model': model_name,
        'messages': messages,
        'stream': False,
        'max_tokens': effective_budget,
        'temperature': policy['temperature'],
    }
    if not is_zhipu:
        payload['chat_template_kwargs'] = {'enable_thinking': policy['enable_thinking']}
    if tools:
        tool_defs = [
            {'type': 'function', 'function': {k: v for k, v in t.items() if k in ('name', 'description', 'parameters')}}
            for t in tools
        ]
        if is_zhipu:
            if not force_text:
                payload['tools'] = tool_defs
                payload['tool_choice'] = 'auto'
        else:
            payload['tools'] = tool_defs
            payload['tool_choice'] = 'none' if force_text else ('required' if require_tool else 'auto')
    req = urllib.request.Request(
        base.rstrip('/') + '/chat/completions',
        data=json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf-8'),
        headers={
            'Authorization': 'Bearer ' + config['api_key'],
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        },
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    attempts = 0
    for attempt in range(policy['http_max_retries'] + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProviderError('模型服务请求超时，请重试。')
        attempts += 1
        retryable, hint = False, None
        try:
            with opener.open(req, timeout=remaining) as response:
                result = json.load(response)
            break
        except urllib.error.HTTPError as error:
            status = error.code
            hint = error.headers.get('Retry-After') if error.headers else None
            try:
                detail = error.read(8192).decode('utf-8', errors='replace').lower()
            except (OSError, ValueError):
                detail = ''
            finally:
                error.close()
            failure = _http_error(status, detail)
            retryable = status in (408, 429, 500, 502, 503, 504)
        except (TimeoutError, socket.timeout):
            failure = ProviderError('模型服务请求超时，请重试。')
            retryable = True
        except (urllib.error.URLError, OSError):
            failure = ProviderError('无法连接模型服务，请检查网络。')
            retryable = True
        except ValueError:
            raise ProviderError('模型服务返回了无效的JSON。') from None
        delay = retry_delay(hint, attempt, policy)
        if not retryable or attempt >= policy['http_max_retries'] or delay > policy['retry_max_delay_seconds'] or deadline - time.monotonic() <= delay + 1:
            raise failure from None
        logging.info('Retrying model request: attempt=%s', attempts + 1)
        time.sleep(delay)
    choices = result.get('choices') if isinstance(result, dict) else None
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise ProviderError('模型服务未返回有效回答。')
    if choices[0].get('finish_reason') == 'length':
        raise ProviderError('本次分析内容过长，未能完整生成。请缩小问题范围后重试。')
    if choices[0].get('finish_reason') == 'content_filter':
        raise ProviderError('模型服务未能回答此问题，请换一种表述后重试。')
    message = choices[0].get('message')
    if not isinstance(message, dict):
        raise ProviderError('模型服务回答格式无效。')
    return {**{k: message[k] for k in ('role', 'content', 'tool_calls') if k in message}, '_telemetry': {'http_attempts': attempts}}
