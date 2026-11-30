#!/usr/bin/env python3
"""VoiceStudio clone -> speech -> build HyperFrames composition."""
import os, json, time, urllib.request, urllib.error, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = os.environ.get("VOICESTUDIO_URL", "http://127.0.0.1:3900")
KEY = os.environ.get("OMNIVOICE_API_KEY", "ci-key")
HEAD = {"Authorization": f"Bearer {KEY}"}


def api(path, method="GET", data=None, timeout=60):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(URL + path, data=body, method=method,
        headers={**HEAD, "Content-Type": "application/json", "User-Agent": "voice-video-factory"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{method} {path} -> HTTP {e.code}: {e.read()[:400]!r}")


def wait_health(limit=900):
    t0 = time.time()
    while time.time() - t0 < limit:
        try:
            with urllib.request.urlopen(URL + "/health", timeout=10) as r:
                if r.status == 200:
                    print("backend ready"); return
        except Exception:
            pass
        time.sleep(5)
    raise RuntimeError("VoiceStudio backend did not become healthy")


def install_model():
    models = api("/models", timeout=120)
    print("models response type:", type(models).__name__, "keys:", list(models)[:8] if isinstance(models, dict) else "list")
    items = models if isinstance(models, list) else models.get("models", models.get("data", []))
    target = next((m for m in items if (m.get("repo_id") == "k2-fsa/OmniVoice"
                 or "omnivoice" in str(m.get("id", "")).lower())
                 and "TTS" in str(m.get("role", ""))), None)
    if target and target.get("installed"):
        print("model already installed"); return
    print("installing model k2-fsa/OmniVoice (2.4 GB) ...")
    api("/models/install", "POST", {"repo_id": "k2-fsa/OmniVoice"}, timeout=120)
    t0 = time.time()
    while time.time() - t0 < 1800:
        st = api("/models/install/status", timeout=60)
        jobs = st.get("jobs", []) if isinstance(st, dict) else []
        if any(j.get("state") in ("failed", "error") for j in jobs):
            raise RuntimeError("model install failed: " + json.dumps(jobs)[:500])
        items = api("/models", timeout=120)
        items = items if isinstance(items, list) else items.get("models", items.get("data", []))
        if any(m.get("repo_id") == "k2-fsa/OmniVoice" and m.get("installed") for m in items):
            print("model installed"); return
        time.sleep(15)
    raise RuntimeError("model install timeout")


def multipart(fields, files):
    boundary = "----VoiceVideoFactory"
    buf = b""
    for k, v in fields.items():
        buf += f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
    for k, (fn, content) in files.items():
        buf += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"; filename=\"{fn}\"\r\n"
                f"Content-Type: audio/wav\r\n\r\n").encode() + content + b"\r\n"
    buf += f"--{boundary}--\r\n".encode()
    return buf, f"multipart/form-data; boundary={boundary}"


def api_raw(path, body, content_type, timeout=600):
    req = urllib.request.Request(URL + path, data=body, method="POST",
        headers={**HEAD, "Content-Type": content_type, "User-Agent": "voice-video-factory"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def clone_voice():
    ref = ROOT / "assets" / "demo_voice.wav"
    ref_text = (ROOT / "assets" / "ref_text.txt").read_text(encoding="utf-8").strip()
    body, ct = multipart({"name": "Van Hi Clone", "kind": "clone", "language": "Auto",
                          "ref_text": ref_text, "engine": "omnivoice"},
                         {"ref_audio": (ref.name, ref.read_bytes())})
    profile = api_raw("/profiles", body, ct)
    pid = profile.get("id") or profile.get("profile_id")
    if not pid:
        raise RuntimeError("clone failed: " + json.dumps(profile)[:400])
    print("cloned profile:", pid)
    return pid


def synthesize(profile_id):
    text = (ROOT / "script.txt").read_text(encoding="utf-8").strip()
    out = ROOT / "video" / "assets" / "voiceover.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"model": "omnivoice", "voice": profile_id, "input": text,
                          "response_format": "wav"}).encode()
    req = urllib.request.Request(URL + "/v1/audio/speech", data=payload, method="POST",
        headers={**HEAD, "Content-Type": "application/json", "User-Agent": "voice-video-factory"})
    try:
        with urllib.request.urlopen(req, timeout=1200) as r:
            out.write_bytes(r.read())
    except urllib.error.HTTPError as e:
        raw = e.read()
        if e.code != 403:
            raise RuntimeError("speech HTTP %s: %s" % (e.code, repr(raw[:600])))
        info = json.loads(raw)
        detail = info.get("error", {}).get("detail", info.get("detail", {}))
        if detail.get("code") != "model_licence_required":
            raise RuntimeError("speech HTTP 403: " + repr(raw[:600]))
        for m in detail.get("models", []):
            repo_id, fp = m.get("repo_id"), m.get("fingerprint")
            if not repo_id or not fp:
                continue
            print("accepting licence:", repo_id, "noncommercial")
            api("/models/licenses/accept", "POST",
                {"repo_id": repo_id, "fingerprint": fp, "accepted": True}, timeout=120)
        with urllib.request.urlopen(req, timeout=1200) as r:
            out.write_bytes(r.read())
    print("audio bytes:", out.stat().st_size)
    return out


def duration(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "format=duration", "-of", "default=nw=1:nk=1", str(path)]).decode().strip())


def build_html(dur):
    lines = [l.strip() for l in (ROOT / "script.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    lines = lines[:6]
    per = dur / max(len(lines), 1)
    clips, anims = [], []
    for i, line in enumerate(lines):
        start = i * per
        clips.append('      <div class="line clip" data-start="%.2f" data-duration="%.2f" data-track-index="%d">%s</div>'
                     % (start, per, i + 1, line.replace("<", "&lt;")))
        anims.append('tl.fromTo(".line:nth-of-type(%d)",{opacity:0,y:28},{opacity:1,y:0,duration:.25},"%.2f");'
                     % (i + 2, i * per))
    tpl = (ROOT / "scripts" / "index.template.html").read_text(encoding="utf-8")
    html = (tpl.replace("__DUR__", "%.2f" % dur)
               .replace("__CLIPS__", "\n".join(clips))
               .replace("__ANIMS__", "\n".join(anims)))
    (ROOT / "video" / "index.html").write_text(html, encoding="utf-8")
    print("html built, duration", round(dur, 2))


if __name__ == "__main__":
    wait_health()
    install_model()
    pid = clone_voice()
    wav = synthesize(pid)
    build_html(duration(wav))
