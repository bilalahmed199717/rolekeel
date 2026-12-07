"""Optional model connections, standard library only.

ollama   a local Ollama server (free, nothing leaves your machine when the address is local)
openai   any OpenAI-compatible /chat/completions endpoint, local or hosted

A non-local address is refused unless you pass --allow-remote, because your profile facts leave your computer and the
provider may charge you. API keys come only from the ROLEKEEL_API_KEY environment variable and are never stored.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from ..workspace import WorkspaceError
from .assessment import SCHEMA

DEFAULT_URLS = {"ollama": "http://127.0.0.1:11434", "openai": "http://127.0.0.1:11434/v1"}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # a redirect could carry data or the key somewhere else
        return None


def check_address(url, allow_remote):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise WorkspaceError("The model address must be an http(s) URL.")
    if parts.hostname in LOCAL_HOSTS:
        return True
    if not allow_remote:
        raise WorkspaceError(f"{parts.hostname} is not on this computer. Add --allow-remote only if you accept that your "
                             "profile facts are sent there and that it may cost money.")
    if parts.scheme != "https":
        raise WorkspaceError("A remote address must use https.")
    return False


def _post(url, body, headers, timeout):
    request = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", **headers})
    local = urllib.parse.urlsplit(url).hostname in LOCAL_HOSTS
    handlers = [_NoRedirect(), *([urllib.request.ProxyHandler({})] if local else [])]
    try:
        with urllib.request.build_opener(*handlers).open(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        raise WorkspaceError(f"The model server answered {error.code}.")
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        raise WorkspaceError(f"Could not get an answer from the model server: {getattr(error, 'reason', error)}")


def complete(provider, model, prompt, *, base_url=None, allow_remote=False, timeout=600, schema=SCHEMA):
    if provider not in DEFAULT_URLS:
        raise WorkspaceError("Provider must be 'ollama' or 'openai'.")
    base = (base_url or DEFAULT_URLS[provider]).rstrip("/")
    local = check_address(base, allow_remote)
    if provider == "ollama":
        reply = _post(f"{base}/api/chat", {"model": model, "stream": False, "format": schema, "think": False,
                      "options": {"temperature": 0}, "messages": [{"role": "user", "content": prompt}]}, {}, timeout)
        content = (reply.get("message") or {}).get("content")
    else:
        key = os.environ.get("ROLEKEEL_API_KEY")
        if not local and not key:
            raise WorkspaceError("Set ROLEKEEL_API_KEY for a hosted endpoint.")
        reply = _post(f"{base}/chat/completions", {"model": model, "temperature": 0,
                      "messages": [{"role": "user", "content": prompt}]},
                      {"Authorization": f"Bearer {key}"} if key else {}, timeout)
        choices = reply.get("choices") or [{}]
        content = (choices[0].get("message") or {}).get("content")
    if not content:
        raise WorkspaceError("The model returned an empty answer.")
    return content
