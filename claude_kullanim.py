"""Claude Kullanım: her zaman üstte duran küçük, koyu temalı kullanım penceresi.

Kurulum   : pip install PySide6
Çalıştır  : pythonw claude_kullanim.py
Limitler  : python claude_kullanim.py --kur   (Claude Code statusLine köprüsü)
Simge     : python claude_kullanim.py --kisayol   (Windows masaüstü kısayolu)
Aç/kapat  : Ctrl+Alt+K (Windows), tepsi simgesi veya programı yeniden çalıştırmak

Veri kaynakları (tamamı yerel, token/kimlik bilgisi okunmaz, ağ isteği yok):
  * Oturum bilgisi : ~/.claude/projects/**/*.jsonl
  * Toplamlar      : oturum dosyalarından biriktirilen ~/.claude/kullanim_gecmisi.json
  * Plan limitleri : usage-bridge modu (masaüstü uygulaması) ve CLI'nin statusLine
                     köprüsü; ikisi de aynı dosyaya yazar
"""
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta
from pathlib import Path

CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
PROJECTS = CLAUDE / "projects"
LIMITS = CLAUDE / "kullanim_limitleri.json"
HISTORY = CLAUDE / "kullanim_gecmisi.json"
PERMITS = CLAUDE / "kullanim_izin"  # usage-bridge: izin bekleyen oturumlar
MAX_GAP = 600  # sn; daha uzun boşluklar aktif süreye sayılmaz
STALE = 600  # sn; yanıtı yarım kalıp bu kadar susan oturum bitmiş sayılır
LIST_SIZE = 5
BUTTON = 22  # tuş kenarı (px)
EDGE = 8  # tuşların kartın sağ kenarına uzaklığı; her görünümde aynı
INSET = 14 - EDGE  # tuş dışındaki içeriğe eklenen sağ pay
WIDTH = 300  # pencere genişliği (px)
RATE_WINDOW = 1800  # sn; dolma tahmini bu süredeki artışa bakar
RATE_MIN = 300  # sn; bundan kısa gözlemle tahmin yapılmaz
DONE_FOR = 600  # sn; soru ve okunma bilgisi olmayan oturum listede bu kadar kalır
ASK_FOR = 43200  # sn; turu soruyla biten oturum cevaplanmasa da bu kadar listede kalır
READ_FOR = 60 # sn; okunmuş biten oturum gözden kaçmasın diye bu kadar kalır
# Claude masaüstü uygulamasının oturum kayıtları (okunmadı bilgisi için)
APP_SESSIONS = Path(os.environ.get("APPDATA") or "") / "Claude" / "claude-code-sessions"
PULSE = 1.8  # sn; noktanın bir sönüp yanma süresi
UNFOLD_MS = 360  # ayrıntıların açılıp kapanma süresi
SAVE_EVERY = 300  # sn; geçmiş dosyasının yazılma aralığı
GREEN, BLUE, ORANGE, RED = "#3fb950", "#2f81f7", "#f0883e", "#e5383b"
COLORS = {"ask": ORANGE, "perm": ORANGE, "fail": RED, "run": GREEN, "done": BLUE}
QUESTION_TOOLS = ("AskUserQuestion", "ExitPlanMode")


LANG = "tr"  # arayüz dili: "tr" ya da "en"


def loc(turkish, english):
    return english if LANG == "en" else turkish


def percent(value):
    return loc(f"%{value:.0f}", f"{value:.0f}%")


# ---------------------------------------------------------------- köprü
def statusline():
    """Claude Code'un stdin'den verdiği JSON'daki limitleri dosyaya yazar."""
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except ValueError:
        return
    new = data.get("rate_limits") or {}
    if new:
        old = read_limits()
        for key, val in new.items():
            old[key] = {**val, "seen_at": time.time()}
        tmp = LIMITS.with_suffix(".tmp")
        tmp.write_text(json.dumps(old), encoding="utf-8")
        tmp.replace(LIMITS)
    parts = [f"{label} %{new[k]['used_percentage']:.0f}"
             for k, label in (("five_hour", "5s"), ("seven_day", "hafta"))
             if k in new]
    print(" | ".join(parts) or "Claude")


def install():
    path = CLAUDE / "settings.json"
    cfg = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
    if "statusLine" in cfg:
        print("settings.json içinde zaten bir statusLine var, dokunmadım:")
        print(json.dumps(cfg["statusLine"], indent=2))
        return
    exe = Path(sys.executable.replace("pythonw", "python")).as_posix()
    if " " in exe:
        exe = "python"
    script = Path(__file__).resolve().as_posix()
    cfg["statusLine"] = {"type": "command",
                         "command": f'{exe} "{script}" --statusline'}
    CLAUDE.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_suffix(".json.yedek"))
    path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Köprü kuruldu:", path)


def shortcut():
    if sys.platform != "win32":
        print("Kısayol yalnızca Windows'ta oluşturulur.")
        return
    q = lambda text: str(text).replace("'", "''")
    exe = Path(sys.executable).with_name("pythonw.exe")
    script = Path(__file__).resolve()
    ps = ("$d=[Environment]::GetFolderPath('Desktop');"
          "$l=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Claude Kullanim.lnk'));"
          f"$l.TargetPath='{q(exe)}';$l.Arguments='\"{q(script)}\"';"
          f"$l.WorkingDirectory='{q(script.parent)}';$l.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    print("Masaüstüne 'Claude Kullanim' kısayolu eklendi.")


# ---------------------------------------------------------------- veri
def read_limits():
    try:
        return json.loads(LIMITS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_info = {}


def session_info(path):
    """(son kullanıcı mesajının zamanı, oturum adı); dosya değişmedikçe önbellekten."""
    mtime = path.stat().st_mtime
    if path in _info and _info[path][0] == mtime:
        return _info[path][1]
    last, first, titles, project, ended = "", "", {}, "", True
    asking, spoke, failed = None, 0.0, False
    for row in rows(path):
        spoke = spoken_at(row) or spoke
        ended = turn_state(row, ended)
        asking = question_state(row, asking)
        failed = failed_state(row, failed)
        for kind, key in (("custom-title", "customTitle"), ("ai-title", "aiTitle"),
                          ("summary", "summary")):
            if row.get("type") == kind and row.get(key):
                titles[kind] = str(row[key])
        project = project or Path(row.get("cwd") or "").name
        if is_prompt(row):
            last = row.get("timestamp") or last
            content = row["message"]["content"]
            if not isinstance(content, str):
                content = " ".join(c.get("text", "") for c in content
                                   if isinstance(c, dict))
            if not first and not content.lstrip().startswith("<"):
                first = content
    name = (titles.get("custom-title") or titles.get("ai-title")
            or titles.get("summary") or first or "Adsız oturum")
    name = " ".join(name.split())
    if project:
        name = f"{project} · {name}"
    _info[path] = (mtime, (last, name), ended, asking, spoke, failed)
    return last, name


def turn_state(row, ended):
    """Bu satırdan sonra oturumun yanıtı tamamlanmış mı?"""
    kind, msg = row.get("type"), row.get("message") or {}
    if kind == "assistant":
        return msg.get("stop_reason") not in (None, "tool_use")
    if kind != "user" or row.get("isMeta"):
        return ended
    text = json.dumps(msg.get("content"), ensure_ascii=False)
    if "[Request interrupted" in text:
        return True
    # yerel komutlar yanıt beklemez
    return ended if text.startswith(('"<command-', '"<local-command')) else False


def spoken_at(row):
    """Satır konuşmaya aitse zamanı, değilse 0 (oturumu açmak dosyaya yazar)."""
    stamp = row.get("timestamp")
    if not stamp or row.get("type") not in ("user", "assistant") or row.get("isMeta"):
        return 0
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str) and content.startswith(("<command-", "<local-command")):
        return 0
    return datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()


def failed_state(row, failed):
    """Son yanıt hata ya da limitle mi kesildi (uygulamada "Tekrar dene")?"""
    if row.get("type") == "assistant":
        return bool(row.get("isApiErrorMessage"))
    if failed and is_prompt(row) and spoken_at(row):
        return "[Request interrupted" in str(row["message"].get("content"))
    return failed


def question_state(row, asking):
    """Yanıt bekleyen sorunun kimliği ("turn": tur soruyla kapandı) ya da None."""
    content = (row.get("message") or {}).get("content")
    blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
    if row.get("type") == "assistant":
        for b in blocks:
            if b.get("type") != "tool_use":
                continue
            if b.get("name") in QUESTION_TOOLS:
                asking = b.get("id")
            elif b.get("name", "").endswith("__wrap_up") and (b.get("input") or {}).get("ask"):
                asking = "turn"
    elif row.get("type") == "user":
        if any(b.get("tool_use_id") == asking for b in blocks):
            return None
        # kullanıcının yazdığı yeni mesaj soruyu kapatır
        if is_reply(row):
            return None
    return asking


_app = {}  # yol -> (değişme zamanı, kayıt)


def app_records():
    """{oturum kimliği: uygulama kaydı}; uygulama yoksa boş."""
    out = {}
    for path in APP_SESSIONS.glob("*/*/local_*.json"):
        try:
            mtime = path.stat().st_mtime
            if path not in _app or _app[path][0] != mtime:
                _app[path] = (mtime, json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
        record = _app[path][1]
        out[record.get("cliSessionId")] = record
    return out


def waiting_agents(session, spoke):
    """Oturumun içinde izin bekleyen alt ajanların türleri."""
    found = []
    for flag in PERMITS.glob(f"{session}.*"):
        try:
            info, text = flag.stat(), flag.read_text(encoding="utf-8")
        except OSError:
            continue
        if info.st_size > 0 and info.st_mtime >= spoke:
            found.append(text.partition("\t")[0] or loc("alt ajan", "subagent"))
    return sorted(found)


def claude_link(record):
    """Oturumu Claude masaüstü uygulamasında açan adres; kaydı yoksa None."""
    session = str((record or {}).get("sessionId") or "")
    if re.fullmatch(r"local_[A-Za-z0-9-]{1,64}", session):
        return f"claude://code/continue?session={session}"
    return None


def is_unread(record, records):
    """Ekrandan ayrıldıktan sonra mı bitti? Sonraki ilk bakışa kadar ekranda sayılır."""
    if not record:
        return False
    seen = record.get("lastFocusedAt") or 0
    later = [f for r in records.values() if (f := r.get("lastFocusedAt") or 0) > seen]
    edge = record.get("lastTurnEdgeAt") or record.get("lastActivityAt") or 0
    return bool(later) and edge > min(later)


def waits_permission(session, spoke):
    """İzin işareti dolu ve oturum o andan beri ilerlemediyse True."""
    flag = PERMITS / session
    try:
        info = flag.stat()
    except OSError:
        return False
    return info.st_size > 0 and info.st_mtime >= spoke


def overview():
    """Son oturumlar: (yol, ad, durum, susma süresi); bekleyenler başta."""
    found, records = [], app_records()
    # uygulama oturumu yeni dosyada sürdürünce eskisi kayıtsız kalır
    retired = {old for r in records.values() for old in r.get("priorCliSessionIds") or []}
    for path, name in recent_sessions(20):
        record = records.get(path.stem)
        if not record and path.stem in retired:
            continue
        if record and record.get("isArchived"):
            continue
        idle = time.time() - max(p.stat().st_mtime for p in session_files(path))
        _, _, ended, asking, spoke, failed = _info[path]
        if not asking and waits_permission(path.stem, spoke):
            asking = "perm"
        state = ("ask" if asking else "fail" if failed
                 else "run" if not ended and idle < STALE else "done")
        if state != "run" and spoke:
            idle = time.time() - spoke  # dosya sonradan yazılsa da yaş değişmez
        waits = state in ("run", "fail") or (state == "ask" and (asking != "turn" or idle < ASK_FOR))
        # okunan biten oturum kısa süre kalır; uygulama kaydı yoksa DONE_FOR kadar
        fresh = idle < (READ_FOR if record and state == "done" else DONE_FOR)
        if not (waits or fresh or is_unread(record, records)):
            continue
        found.append((path, name, "perm" if asking == "perm" else state, idle))
        found += [(path, f"{name} › {kind}", "perm", idle)
                  for kind in waiting_agents(path.stem, spoke)]
    order = list(COLORS)
    return sorted(found, key=lambda s: (order.index(s[2]), s[3]))[:LIST_SIZE]


def recent_sessions(limit=8):
    """En son mesaj yazılan oturum başta."""
    files = sorted(PROJECTS.glob("*/*.jsonl"),
                   key=lambda p: p.stat().st_mtime, reverse=True)[:30]
    found = [(session_info(p), p) for p in files]
    found = [(last, name, p) for (last, name), p in found if last]
    return [(p, name) for last, name, p in sorted(found, key=lambda x: x[0],
                                                  reverse=True)[:limit]]


def short_name(text, size=34):
    return text if len(text) <= size else text[:size - 1] + "…"


def session_files(main):
    return [main, *sorted((main.parent / main.stem / "subagents").rglob("agent-*.jsonl"))]


def rows(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            try:
                row = json.loads(line)
            except ValueError:
                continue  # yazımı süren satır
            if isinstance(row, dict):
                yield row


def is_prompt(row):
    """Kullanıcının yazdığı mesaj mı (araç sonucu değil)?"""
    if row.get("type") != "user" or row.get("isMeta"):
        return False
    content = (row.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    return not any(c.get("type") == "tool_result" for c in content or []
                   if isinstance(c, dict))


def is_reply(row):
    """Kullanıcının kendi yazdığı mesaj mı (bağlam özeti ve sistem bildirimi değil)?"""
    return (is_prompt(row) and not row.get("isCompactSummary")
            and (row.get("origin") or {}).get("kind", "human") == "human")


def changed_lines(row):
    """Satırdaki araç sonucunda eklenen ve silinen satır sayısı."""
    res, added, removed = row.get("toolUseResult"), 0, 0
    if isinstance(res, dict):
        patch = res.get("structuredPatch") or []
        for hunk in patch:
            for text in hunk.get("lines", []):
                added += text.startswith("+")
                removed += text.startswith("-")
        if res.get("type") == "create" and not patch:
            added += len(str(res.get("content", "")).splitlines())
    return added, removed


def session_stats(main):
    usage, added, removed, active, prev = {}, 0, 0, 0.0, None
    for path in session_files(main):
        for row in rows(path):
            msg = row.get("message") or {}
            if row.get("type") == "assistant" and msg.get("usage"):
                # aynı yanıt birden çok satıra bölünür: kimliğe göre tekilleştir
                usage[msg.get("id") or row.get("uuid")] = msg["usage"]

            plus, minus = changed_lines(row)
            added += plus
            removed += minus

            if path == main:
                stamp = row.get("timestamp")
                if stamp and row.get("type") in ("user", "assistant"):
                    now = datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp()
                    if prev and not is_prompt(row):
                        active += min(max(now - prev, 0), MAX_GAP)
                    prev = now

    def total(key):
        return sum(u.get(key) or 0 for u in usage.values())

    fresh = total("input_tokens")
    write = total("cache_creation_input_tokens")
    read = total("cache_read_input_tokens")
    inputs = fresh + write + read
    return {"tokens": inputs + total("output_tokens"),
            "hit": 100 * read / inputs if inputs else None,
            "active": active, "added": added, "removed": removed}


# ---------------------------------------------------------------- geçmiş
# Claude Code eski oturum dosyalarını sildiği için sayılar ayrıca biriktirilir.
# Kayıtlar yanıt / satır kimliğiyle tutulur: kopyalanan oturumlar iki kez sayılmaz.
FIELDS = ("tokens", "read", "inputs", "added", "removed", "active")


def scan_file(path, is_main, records):
    """Dosyadaki her yanıtı ve satırı [saat, *FIELDS] olarak kayda işler."""
    prev = None
    for row in rows(path):
        stamp = row.get("timestamp")
        if not stamp or row.get("type") not in ("user", "assistant"):
            continue
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone()
        hour = when.strftime("%Y-%m-%dT%H")
        msg = row.get("message") or {}

        if row.get("type") == "assistant" and msg.get("usage"):
            u = msg["usage"]
            read = u.get("cache_read_input_tokens") or 0
            inputs = (read + (u.get("input_tokens") or 0)
                      + (u.get("cache_creation_input_tokens") or 0))
            records[msg.get("id") or row.get("uuid")] = [
                hour, inputs + (u.get("output_tokens") or 0), read, inputs, 0, 0, 0]

        added, removed = changed_lines(row)
        active = 0
        if is_main:
            now = when.timestamp()
            if prev and not is_prompt(row):
                active = round(min(max(now - prev, 0), MAX_GAP), 1)
            prev = now
        if added or removed or active:
            records["r:" + str(row.get("uuid"))] = [hour, 0, 0, 0, added, removed, active]


def update_history(history):
    """Değişen oturum dosyalarını tarar; kaydı en sık SAVE_EVERY'de bir yazar."""
    seen, records, changed = history["files"], history["records"], False
    for main in PROJECTS.glob("*/*.jsonl"):
        for path in session_files(main):
            try:
                mtime = path.stat().st_mtime
                if seen.get(str(path)) == mtime:
                    continue
                scan_file(path, path == main, records)
            except OSError:
                continue
            seen[str(path)] = mtime
            changed = True
    # dosya büyük: her değişiklikte yeniden yazılmaz
    if changed and time.time() - history.get("saved", 0) >= SAVE_EVERY:
        history["saved"] = time.time()
        tmp = HISTORY.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(history, separators=(",", ":")), encoding="utf-8")
        tmp.replace(HISTORY)
    return changed


def load_history():
    try:
        data = json.loads(HISTORY.read_text(encoding="utf-8"))
        return {"files": data["files"], "records": data["records"]}
    except (OSError, ValueError, KeyError):
        return {"files": {}, "records": {}}


def hourly(records):
    """{saat: [FIELDS toplamları]}"""
    out = {}
    for hour, *values in records.values():
        total = out.setdefault(hour, [0] * len(FIELDS))
        for i, value in enumerate(values):
            total[i] += value
    return out


def buckets(hours, period, today=None):
    """Grafik sütunları: [(etiket, toplamlar)]. G saat, H ve A gün, T ay başına."""
    today = today or date.today()
    if period == "G":
        keys = [(f"{today.isoformat()}T{h:02}", f"{h:02}:00") for h in range(24)]
    elif period in ("H", "A"):
        days = [today - timedelta(n) for n in reversed(range(7 if period == "H" else 30))]
        keys = [(d.isoformat(), f"{d.day}.{d.month:02}") for d in days]
    else:
        months = sorted({h[:7] for h in hours}) or [today.isoformat()[:7]]
        keys = [(m, f"{m[5:]}.{m[:4]}") for m in months]
    out = []
    for prefix, label in keys:
        total = [0] * len(FIELDS)
        for hour, values in hours.items():
            if hour.startswith(prefix):
                total = [a + b for a, b in zip(total, values)]
        out.append((label, dict(zip(FIELDS, total))))
    return out


def summed(parts):
    return {f: sum(values[f] for _, values in parts) for f in FIELDS}


def shown(stats):
    """Toplamlardan dört satırın metni."""
    hit = percent(100 * stats['read'] / stats['inputs']) if stats["inputs"] else "–"
    return {"tokens": fmt_tokens(int(stats["tokens"])), "hit": hit,
            "active": fmt_duration(stats["active"]),
            "lines": f'<span style="color:{GREEN}">+{stats["added"]}</span> '
                     f'<span style="color:#f85149">−{stats["removed"]}</span>'}


def measure(stats, key):
    """Grafikte seçili satırın sayısal değeri."""
    if key == "hit":
        return 100 * stats["read"] / stats["inputs"] if stats["inputs"] else 0
    if key == "lines":
        return stats["added"] + stats["removed"]
    return stats[key]


# ---------------------------------------------------------------- biçim
def fmt_tokens(n):
    for size, unit in ((1e9, loc(" Mr", "B")), (1e6, loc(" Mn", "M")), (1e3, loc(" B", "K"))):
        if n >= size:
            return f"{n / size:.1f}".replace(".", loc(",", ".")) + unit
    return str(n)


def fmt_duration(sec):
    sec = int(sec)
    h, m, s = sec // 3600, sec % 3600 // 60, sec % 60
    if h:
        return loc(f"{h}sa {m}dk", f"{h}h {m}m")
    return loc(f"{m}dk {s}sn", f"{m}m {s}s")


def fmt_reset(epoch):
    d = datetime.fromtimestamp(epoch)
    days = loc("Pzt Sal Çar Per Cum Cmt Paz", "Mon Tue Wed Thu Fri Sat Sun").split()
    months = loc("Oca Şub Mar Nis May Haz Tem Ağu Eyl Eki Kas Ara",
                 "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec").split()
    if epoch - time.time() < 86400:
        return f"{days[d.weekday()]} {d:%H:%M}"
    return f"{d.day} {months[d.month - 1]} {d:%H:%M}"


def fmt_age(sec):
    if sec < 90:
        return loc("az önce", "just now")
    if sec < 3600:
        return loc(f"{sec / 60:.0f} dk önce", f"{sec / 60:.0f} min ago")
    if sec < 86400:
        return loc(f"{sec / 3600:.0f} sa önce", f"{sec / 3600:.0f} h ago")
    return loc(f"{sec / 86400:.0f} gün önce", f"{sec / 86400:.0f} d ago")


def fmt_idle(sec):
    if sec < 3600:
        return f"{max(sec // 60, 1):.0f} {loc('dk', 'min')}"
    if sec < 86400:
        return f"{sec // 3600:.0f} {loc('sa', 'h')}"
    return f"{sec // 86400:.0f} {loc('gün', 'd')}"


def forecast(samples, now, reset):
    """Son artış hızıyla sınırın dolacağı an; sıfırlanmadan önce dolmayacaksa None.

    samples: zamana göre sıralı (an, yüzde) listesi.
    """
    start = now - RATE_WINDOW
    older = [s for s in samples if s[0] <= start]
    recent = ([(start, older[-1][1])] if older else []) + [s for s in samples if s[0] > start]
    if not recent or now - recent[0][0] < RATE_MIN:
        return None
    used, gain = recent[-1][1], recent[-1][1] - recent[0][1]
    if gain <= 0 or used >= 100:
        return None
    eta = now + (100 - used) * (now - recent[0][0]) / gain
    return eta if eta < reset else None


def fmt_full(epoch):
    """"05:40'ta dolar": ek, saatin okunuşundaki son kelimeye uyar."""
    d = datetime.fromtimestamp(epoch)
    if LANG == "en":
        return f"full at {d:%H:%M}"
    n = d.minute or d.hour
    if n % 10:
        suffix = {1: "de", 2: "de", 3: "te", 4: "te", 5: "te",
                  6: "da", 7: "de", 8: "de", 9: "da"}[n % 10]
    else:
        suffix = {0: "da", 10: "da", 20: "de", 30: "da", 40: "ta", 50: "de"}[n]
    return f"{d:%H:%M}'{suffix} dolar"


# ---------------------------------------------------------------- arayüz
# 24x24 çizgi ikonlar
ACCENT = "#D97757"
ICONS = {
    "gauge": '<path d="M5.6 18.4a9 9 0 1 1 12.8 0"/><path d="M12 13l4-4"/><circle cx="12" cy="13" r="1"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "calendar": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8 3v4M16 3v4"/>',
    "token": '<circle cx="12" cy="12" r="9"/><path d="M8 9h8M12 9v7"/>',
    "cache": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0"/>',
    "timer": '<circle cx="12" cy="13" r="8"/><path d="M12 9v4M9 2h6"/>',
    "lines": '<path d="M7 4v8M3 8h8M13 17h8M5 20L19 4"/>',
    "open": '<path d="M7 17L17 7M9 7h8v8"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "shrink": '<path d="M6 12h12"/>',
    "heart": '<path fill="#D97757" d="M12 20.5C5 15.8 3 12.4 3 9.2 3 6.3 5.2 4.5 7.6 4.5c1.9 0 3.5 1 4.4 2.7.9-1.7 2.5-2.7 4.4-2.7C18.8 4.5 21 6.3 21 9.2c0 3.2-2 6.6-9 11.3z"/>',
    "expand": '<path d="M6 10l6 6 6-6"/>',
    "collapse": '<path d="M6 14l6-6 6 6"/>',
}

STYLE = """
#card { background:#1c1c1c; border:1px solid #333; border-radius:12px; }
QLabel { color:#e8e8e8; font:13px 'Segoe UI'; }
QLabel#dim { color:#8d8d8d; font-size:12px; }
QLabel#title { font-weight:600; font-size:14px; }
QToolButton { background:transparent; border:0; border-radius:4px; padding:3px; }
QToolButton:hover { background:#333; }
QToolButton#tab { color:#8d8d8d; font:12px 'Segoe UI'; padding:1px 7px; }
QToolButton#tab:checked { background:#333; color:#e8e8e8; }
QToolButton#entry { color:#e8e8e8; font:12px 'Segoe UI'; padding:1px 0; }
QMenu { background:#1c1c1c; color:#e8e8e8; border:1px solid #333; }
QMenu::item:selected { background:#333; }
QProgressBar { background:#333; border:0; border-radius:2px; max-height:4px; }
QProgressBar::chunk { background:#2f81f7; border-radius:2px; }
"""


def run_gui():
    from PySide6.QtCore import (QAbstractNativeEventFilter, QByteArray, QEasingCurve,
                                QSettings, QSize, Qt, QTimer, QUrl)
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtGui import QDesktopServices, QIcon, QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel,
                                   QMenu, QProgressBar, QSystemTrayIcon,
                                   QToolButton, QToolTip, QVBoxLayout, QWidget)
    from PySide6.QtCore import QElapsedTimer, QEvent, QPoint, QPointF, QRectF
    from PySide6.QtGui import QColor, QCursor, QFont, QFontMetrics, QPainterPath, QPen, QRegion

    texts = []  # (yazan işlev, Türkçe, İngilizce)

    def pixmap(name, size=16, color="#8d8d8d"):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
               f'stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
               f'stroke-linejoin="round">{ICONS[name]}</svg>')
        pm = QPixmap(size * 2, size * 2)
        pm.fill(Qt.transparent)
        painter = QPainter(pm)
        QSvgRenderer(QByteArray(svg.encode())).render(painter)
        painter.end()
        pm.setDevicePixelRatio(2)
        return pm

    def said(setter, turkish, english):
        """Metni yazar ve dil değişince yeniden yazılmak üzere saklar."""
        texts.append((setter, turkish, english))
        setter(loc(turkish, english))

    def icon_label(name):
        lab = QLabel()
        lab.setPixmap(pixmap(name, color=ACCENT))
        lab.setFixedWidth(20)
        return lab

    def button(name, tip, slot):
        """tip: (Türkçe, İngilizce) ipucu."""
        b = QToolButton()
        b.setIcon(QIcon(pixmap(name, 14)))
        said(b.setToolTip, *tip)
        b.setFixedSize(BUTTON, BUTTON)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def refresh_button(slot):
        b = button("heart", ("Son yazdığım oturuma geç", "Jump to my latest session"), slot)
        b.setIcon(QIcon(pixmap("heart", 16, "#D97757")))
        # klasörde logo.svg / logo.png varsa düğme onu kullanır
        for file in ("logo.svg", "logo.png"):
            own = Path(__file__).with_name(file)
            if own.exists():
                b.setIcon(QIcon(str(own)))
                break
        return b

    def cluster(*buttons):
        line = QHBoxLayout()
        line.setSpacing(2)
        for item in buttons:
            line.addWidget(item)
        return line

    def dim(text=""):
        lab = QLabel(text)
        lab.setObjectName("dim")
        return lab

    class Chart(QWidget):
        def __init__(self):
            super().__init__()
            self.bars = []  # (ipucu, değer)
            self.setFixedHeight(44)

        def show_bars(self, bars):
            self.bars = bars
            self.update()

        def paintEvent(self, _):
            if not self.bars:
                return
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            step = self.width() / len(self.bars)
            top = max(value for _, value in self.bars) or 1
            for i, (_, value) in enumerate(self.bars):
                height = max(2, round(value / top * self.height()))
                painter.setBrush(QColor(ACCENT if value else "#333"))
                painter.drawRoundedRect(int(i * step) + 1, self.height() - height,
                                        max(2, int(step) - 2), height, 1.5, 1.5)

        def event(self, e):
            if e.type() == QEvent.ToolTip and self.bars:
                i = min(int(e.pos().x() / self.width() * len(self.bars)), len(self.bars) - 1)
                QToolTip.showText(e.globalPos(), self.bars[i][0], self)
                return True
            return super().event(e)

    class ClickRow(QWidget):
        def __init__(self, slot):
            super().__init__()
            self.slot = slot

        def mousePressEvent(self, e):
            self.slot()

    class Clip(QWidget):
        """İçeriğini ezmeden, yalnız amount kadarını gösteren kutu."""
        def __init__(self, child):
            super().__init__()
            self.child, self.amount = child, 1.0
            child.setParent(self)

        def full_height(self):
            # iç kutuların ölçüsü bayat kalırsa grafik etiketleri ezilir
            for inner in self.child.findChildren(QWidget):
                if inner.layout():
                    inner.layout().activate()
            self.child.layout().activate()
            return self.child.sizeHint().height()

        def reveal(self, amount):
            self.amount = amount
            height = self.full_height()
            self.child.setGeometry(0, 0, self.width(), height)
            self.setFixedHeight(round(height * amount))

        def resizeEvent(self, _):
            self.child.setGeometry(0, 0, self.width(), self.full_height())

    def snapshot(widget):
        """Widget'ın saydam zeminli, ekran ölçeğinde görüntüsü."""
        ratio = widget.devicePixelRatioF()
        image = QPixmap(widget.size() * ratio)
        image.setDevicePixelRatio(ratio)
        image.fill(Qt.transparent)
        widget.render(image, QPoint(), QRegion(), QWidget.DrawChildren)
        return image

    class Stage(QWidget):
        """Geçiş katmanı: kartın fotoğrafını kaydırır, kalbi parçacıklardan toplar.

        Canlı arayüz her karede yeniden yerleşmediği için yazılar titremez.
        """
        def __init__(self):
            super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                             | Qt.Tool | Qt.WindowTransparentForInput)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.still = self.image = self.heart = None
            self.shape = None  # çubuk ile kart arası geçişte (çubuk, kart, çubuk boyu, kart boyu, pay, üst pay)
            self.up, self.split, self.extra, self.t = False, 0, 0, 0.0
            self.spot = QPoint()
            spark = random.Random(7)  # gidiş ve geliş aynı parçacıkları kullanır
            self.bits = [(i * 2.399963, spark.uniform(10, 24), spark.choice((2, 2, 3, 3, 4)),
                          spark.choice(("#b45cff", "#8a3ad0", "#d9a6ff", ACCENT)))
                         for i in range(26)]

        def paintEvent(self, _):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            if self.shape is not None:
                self.paint_morph(painter)
                return
            if self.image is None:  # ilk kare: değişiklik öncesinin aynısı
                if self.still is not None:
                    height = self.still.height() / self.still.devicePixelRatio()
                    painter.drawPixmap(QPointF(0, self.height() - height if self.up else 0),
                                       self.still)
                return
            ratio = self.image.devicePixelRatio()
            width, total = self.image.width(), self.image.height()
            split = round(self.split * ratio)
            extra = round(self.extra * ratio)
            ease = QEasingCurve(QEasingCurve.InOutSine).valueForProgress(self.t)
            shown = round(extra * ease)
            bottom = total - split - extra
            top = round(self.height() * ratio) - (split + shown + bottom) if self.up else 0
            # parçalar ekran pikseline oturur, böylece yazı bulanıp oynamaz
            for dest, source, rows in ((top, 0, split), (top + split, split, shown),
                                       (top + split + shown, split + extra, bottom)):
                if rows:
                    painter.drawPixmap(QRectF(0, dest / ratio, width / ratio, rows / ratio),
                                       self.image, QRectF(0, source, width, rows))
            self.draw_heart(painter, self.spot + QPointF(0, top / ratio))

        def paint_morph(self, painter):
            """Kart çubuktan uzar: önce çubuk solar, sonra kartın içeriği belirir."""
            strip, card, core, full, pad, lead = self.shape
            ease = QEasingCurve(QEasingCurve.InOutSine).valueForProgress(self.t)
            height = core + (full - core) * ease
            top = pad + (full - height if self.up else 0)
            painter.setRenderHint(QPainter.Antialiasing)
            path = QPainterPath()
            path.addRoundedRect(QRectF(0.5, top + 0.5, WIDTH - 1, height - 1), 12, 12)
            painter.save()
            painter.setClipPath(path)
            painter.fillPath(path, QColor("#1c1c1c"))
            if card is not None:
                painter.setOpacity(min(1.0, max(0.0, (self.t - 0.45) / 0.35)))
                painter.drawPixmap(QPointF(0, top), card)
            painter.restore()
            painter.setPen(QPen(QColor("#333"), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)
            fade = 1 - min(1.0, self.t / 0.4)
            if strip is not None and fade > 0:
                painter.setOpacity(fade)
                painter.drawPixmap(QPointF(0, pad + (full - core if self.up else 0) - lead), strip)

        def draw_heart(self, painter, middle):
            here = self.t
            painter.setRenderHint(QPainter.Antialiasing)
            painter.setPen(Qt.NoPen)
            spread = 1 - QEasingCurve(QEasingCurve.OutCubic).valueForProgress(here)
            glow = math.sin(math.pi * here) ** 0.6 if 0 < here < 1 else 0.0
            for angle, reach, size, color in self.bits:
                rgb = QColor(color)
                rgb.setAlphaF(glow)
                painter.setBrush(rgb)
                turn = angle + 1.4 * spread
                side = size * (0.5 + 0.5 * spread)
                painter.drawRect(QRectF(middle.x() + math.cos(turn) * reach * spread - side / 2,
                                        middle.y() + math.sin(turn) * reach * spread - side / 2,
                                        side, side))
            grow = min(1.0, max(0.0, (here - 0.35) / 0.65))
            scale = QEasingCurve(QEasingCurve.OutBack).valueForProgress(grow)
            if scale > 0:
                side = 16 * scale
                painter.drawPixmap(QRectF(middle.x() - side / 2, middle.y() - side / 2, side, side),
                                   self.heart, QRectF(self.heart.rect()))

    class Cells(QWidget):
        """Dar görünümdeki limit hapları: yazının arkası kullanılan oran kadar dolar."""
        PITCH, BODY = 80, 72
        FILLS = ("#1f5f2e", "#8a5a1f", "#8a2a2c")

        def __init__(self):
            super().__init__()
            self.cells, self.empty = [], ""  # ([(etiket, kullanılan yüzde)], veri yoksa yazı)
            self.setFixedHeight(22)

        def show_cells(self, cells, empty):
            self.cells, self.empty = cells, empty
            self.setFixedWidth(max(self.PITCH * (len(cells) - 1) + self.BODY, 120))
            self.update()

        def paintEvent(self, _):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            font = QFont("Segoe UI")
            font.setPixelSize(11)
            painter.setFont(font)
            if not self.cells:
                painter.setPen(QColor("#8d8d8d"))
                painter.drawText(self.rect(), Qt.AlignLeft | Qt.AlignVCenter, self.empty)
                return
            for i, (label, used) in enumerate(self.cells):
                share = min(100.0, max(0.0, used))
                body = QRectF(i * self.PITCH, 1, self.BODY, 20)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor("#2a2a2a"))
                painter.drawRoundedRect(body, 6, 6)
                if share > 0:
                    painter.setBrush(QColor(self.FILLS[0 if share < 70 else 1 if share < 90 else 2]))
                    filled = QRectF(body)
                    filled.setWidth(max(6.0, self.BODY * share / 100))
                    painter.drawRoundedRect(filled, 6, 6)
                painter.setPen(QColor("#f0f0f0"))
                painter.drawText(body.adjusted(7, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter,
                                 f"{label} {percent(used)}")

    class Drawer(QWidget):
        """Dar görünümün gövdesi: çubuk ve ona bitişik, üzerine gelince esneyen uyarı kulakçığı."""
        ROW, PAD, TAB, SIDE, JOIN, MOVE_MS = 20, 4, 20, 18, 14, 300

        def __init__(self, strip, choose):
            super().__init__()
            self.strip, self.choose = strip, choose
            self.alerts, self.rows = [], []  # (yol ya da None, ad, sağdaki yazı, renk)
            self.up, self.shown, self.open, self.wanted, self.alpha = False, 0.0, 0.0, 0.0, 255
            self.setMouseTracking(True)
            box = QVBoxLayout(self)
            box.setContentsMargins(0, 0, 0, 0)
            box.addWidget(strip)
            self.timer = QTimer(self)
            self.timer.setTimerType(Qt.PreciseTimer)
            self.timer.timeout.connect(self.step)
            self.clock = QElapsedTimer()

        def show_alerts(self, alerts, label):
            if alerts:
                self.rows, self.label = alerts, label
            self.alerts = alerts
            self.animate()
            self.update()

        def height_open(self):
            return 2 * self.PAD + self.ROW * len(self.rows)

        def reserve(self):
            """Çekmecenin açık hâli kadar saydam yer; açılırken pencere boyutu değişmez."""
            return self.height_open() if self.alerts or self.shown else 0

        def place(self, up, lead):
            self.up = up
            self.layout().setContentsMargins(0, lead[0], 0, lead[1])
            self.update()

        def ease(self, value):
            curve = QEasingCurve(QEasingCurve.InOutSine)
            return curve.valueForProgress(min(1.0, max(0.0, value)))

        def widening(self):
            return self.ease(self.open / 0.55)

        def lengthening(self):
            return self.ease((self.open - 0.45) / 0.55)

        def font_of(self, size):
            font = QFont("Segoe UI")
            font.setPixelSize(size)
            return font

        def span(self, size, text):
            return QFontMetrics(self.font_of(size)).horizontalAdvance(text)

        def ear(self):
            """Çubuktan taşan kulakçığın o anki dikdörtgeni."""
            narrow = self.span(12, self.label) + 37
            width = narrow + (self.width() - 2 * self.SIDE - narrow) * self.widening()
            full = self.TAB + (self.height_open() - self.TAB) * self.lengthening()
            out = full * self.ease(self.shown)
            box = self.strip.geometry()
            top = box.top() - out if self.up else box.bottom() + 1 - self.JOIN
            return QRectF((self.width() - width) / 2, top, width, out + self.JOIN)

        def first_row(self):
            box = self.strip.geometry()
            return (box.top() - self.height_open() if self.up else box.bottom() + 1) + self.PAD

        def row_at(self, point):
            if self.open < 1 or not self.alerts or not self.ear().contains(point):
                return None
            index = int((point.y() - self.first_row()) // self.ROW)
            return index if 0 <= index < len(self.rows) else None

        def mouse_point(self):
            return QPointF(self.mapFromGlobal(QCursor.pos()))

        def poll(self, alpha):
            """Noktaların parlaklığını ve farenin kulakçıkta olup olmadığını günceller."""
            self.alpha = alpha
            if not self.shown or not self.isVisible():
                return
            over = self.ear().contains(self.mouse_point())
            if over != bool(self.wanted):
                self.wanted = float(over)
                self.animate()
            self.update()

        def animate(self):
            if not self.timer.isActive():
                self.clock.start()
                hz = self.screen().refreshRate() or 60
                self.timer.start(max(1, int(1000 / hz)))

        def step(self):
            delta = self.clock.restart() / self.MOVE_MS
            goal = 1.0 if self.alerts else 0.0
            wanted = self.wanted if self.alerts else 0.0

            def towards(now, to):
                return min(to, now + delta) if to > now else max(to, now - delta)

            self.shown, self.open = towards(self.shown, goal), towards(self.open, wanted)
            self.update()
            if self.shown == goal and self.open == wanted:
                self.timer.stop()
                if not goal:
                    self.window().fit()

        def mouseMoveEvent(self, e):
            over = self.row_at(e.position()) is not None
            self.setCursor(Qt.PointingHandCursor if over else Qt.ArrowCursor)
            e.ignore()

        def mousePressEvent(self, e):
            index = self.row_at(e.position())
            if index is None:
                e.ignore()  # pencere buradan da sürüklenir
            else:
                self.choose(self.rows[index][0])

        def paintEvent(self, _):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing)
            body = QPainterPath()
            body.addRoundedRect(QRectF(self.strip.geometry()).adjusted(.5, .5, -.5, -.5), 12, 12)
            ear = self.ear() if self.shown and self.rows else None
            if ear:
                tab = QPainterPath()
                tab.addRoundedRect(ear.adjusted(.5, .5, -.5, -.5), 10, 10)
                body = body.united(tab)
            painter.setPen(QPen(QColor("#333"), 1))
            painter.setBrush(QColor("#1c1c1c"))
            painter.drawPath(body)
            if ear:
                self.paint_ear(painter, ear)

        def paint_ear(self, painter, ear):
            box = self.strip.geometry()
            out = ear.height() - self.JOIN
            edge = ear.top() if self.up else box.bottom() + 1
            painter.setClipRect(QRectF(ear.left(), edge, ear.width(), out))

            def dot(x, y, color):
                rgb = QColor(color)
                rgb.setAlpha(self.alpha)
                painter.setPen(Qt.NoPen)
                painter.setBrush(rgb)
                painter.drawEllipse(QPointF(x, y), 3, 3)

            def write(x, y, width, text, color, size=12, side=Qt.AlignLeft):
                painter.setFont(self.font_of(size))
                painter.setPen(QColor(color))
                painter.drawText(QRectF(x, y - 10, width, 20), side | Qt.AlignVCenter, text)

            # dar hâl: yalnız özet
            painter.setOpacity(max(0.0, 1 - 2 * self.widening()))
            middle = edge + out / 2 - 1
            width = self.span(12, self.label)
            left = (self.width() - width - 11) / 2
            dot(left + 3, middle, self.rows[0][3])
            write(left + 11, middle, width + 4, self.label, "#e8e8e8")

            # açık hâl: satırların yeri sabit, yalnız görünür alan büyür
            painter.setOpacity(self.lengthening())
            left, right = self.SIDE + 12, self.width() - self.SIDE - 12
            hover = self.row_at(self.mouse_point())
            for i, (_, name, note, color) in enumerate(self.rows):
                y = self.first_row() + i * self.ROW + self.ROW / 2
                if i == hover:
                    painter.setPen(Qt.NoPen)
                    painter.setBrush(QColor("#2b2b2b"))
                    painter.drawRoundedRect(QRectF(left - 6, y - 9, right - left + 12, 18), 5, 5)
                dot(left + 3, y, color)
                room = self.span(11, note)
                write(left, y, right - left, note, "#8d8d8d", 11, Qt.AlignRight)
                space = right - left - room - 20
                name = QFontMetrics(self.font_of(12)).elidedText(name, Qt.ElideRight, space)
                write(left + 12, y, space, name, "#e8e8e8")

    class AttendRow(QWidget):
        """İlgi bekleyen oturum satırı; üzerine gelince uygulamada açılacağını gösterir."""
        def __init__(self, color, name, note, slot):
            super().__init__(objectName="attend")
            self.slot = slot
            self.setAttribute(Qt.WA_StyledBackground, True)
            self.setCursor(Qt.PointingHandCursor)
            self.setFixedHeight(22)
            self.setToolTip(name)
            line = QHBoxLayout(self)
            line.setContentsMargins(6, 0, 6, 0)
            self.mark = QLabel("●")
            self.mark.setStyleSheet(f"color:{color}; font-size:10px;")
            self.mark.setFixedWidth(14)
            self.note, self.arrow = dim(note), QLabel("↗")
            self.arrow.hide()
            line.addWidget(self.mark)
            line.addWidget(QLabel(short_name(name, 26)))
            line.addStretch()
            line.addWidget(self.note)
            line.addWidget(self.arrow)

        def enterEvent(self, e):
            self.setStyleSheet("#attend { background:#272727; border-radius:6px; }")
            self.note.hide()
            self.arrow.show()

        def leaveEvent(self, e):
            self.setStyleSheet("")
            self.arrow.hide()
            self.note.show()

        def mousePressEvent(self, e):
            self.slot()

    class Panel(QWidget):
        def __init__(self):
            super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
            self.setAttribute(Qt.WA_TranslucentBackground)
            self.setStyleSheet(STYLE)
            self.settings = QSettings("BarCode", "ClaudeKullanim")
            self.cache = (None, None)
            self.drag = None
            self.pinned = None  # listeden seçilen oturum
            self.busy = False  # geçiş sürerken arayüz güncellenmez
            self.stage = Stage()
            # Qt'nin hazır animasyonu 60 karede kalır; bu saat ekranın hızında atar
            self.motion = QTimer(self)
            self.motion.setTimerType(Qt.PreciseTimer)
            self.motion.timeout.connect(self.advance)
            self.clock = QElapsedTimer()

            card = QFrame(objectName="card")
            outer = QVBoxLayout(self)
            outer.setContentsMargins(0, 0, 0, 0)
            outer.addWidget(card)
            self.full = card

            # daraltılmış görünüm: tek satırlık çubuk
            bar = QWidget()
            self.mini = Drawer(bar, self.open_session)
            outer.addWidget(self.mini)
            strip = QHBoxLayout(bar)
            strip.setContentsMargins(15, 7, EDGE + 1, 7)
            self.gauge = Cells()
            strip.addWidget(self.language_button())
            strip.addWidget(self.gauge)
            self.dots = QHBoxLayout()
            self.dots.setSpacing(3)
            strip.addStretch()
            strip.addLayout(self.dots)
            strip.addStretch()
            strip.addLayout(cluster(
                button("expand", ("Genişlet", "Expand"), lambda: self.morph(False)),
                button("close", ("Gizle (Ctrl+Alt+K)", "Hide (Ctrl+Alt+K)"), self.hide)))
            self.waiting = []  # soru, izin ve hata bekleyen oturumlar
            self.attended, self.attend_blink, self.glide = [], [], None
            self.lead = (0, 0)  # kulakçık için kartın üstünde ve altında bırakılan saydam yer
            self.box = QVBoxLayout(card)
            self.box.setContentsMargins(14, 6, EDGE, 8)
            self.box.setSpacing(6)

            title = QLabel(objectName="title")
            said(title.setText, "Kullanım", "Usage")
            url = QUrl("https://claude.ai/settings/usage")
            self.heart = refresh_button(self.follow)
            header = QHBoxLayout()
            header.addWidget(self.language_button())
            header.addWidget(title)
            header.addStretch()
            header.addLayout(cluster(
                self.heart,
                button("open", ("Tümünü gör", "See all"), lambda: QDesktopServices.openUrl(url)),
                button("shrink", ("Daralt", "Collapse"), lambda: self.morph(True)),
                button("close", ("Gizle (Ctrl+Alt+K)", "Hide (Ctrl+Alt+K)"), self.hide)))
            self.box.addLayout(header)

            self.samples, self.window = [], None  # 5 saatlik sınırın (an, yüzde) geçmişi
            body = self.box
            self.box = QVBoxLayout()  # sınır satırları
            self.box.setContentsMargins(0, 0, INSET, 0)
            body.addLayout(self.box)
            self.bars = {"five_hour": self.limit("clock", ("5 saatlik sınır", "5-hour limit")),
                         "seven_day": self.limit("calendar", ("Haftalık · tüm modeller", "Weekly · all models"))}
            self.box = body
            self.note = dim()
            self.details = self.settings.value("details", True, type=bool)
            self.more = button("expand", ("Ayrıntılar", "Details"),
                               lambda: self.pick("details", not self.details))
            self.row(self.note, None, self.more)

            self.attend = QWidget()  # kompakt görünümde ilgi bekleyen oturumlar
            ask = QVBoxLayout(self.attend)
            ask.setContentsMargins(0, 0, INSET, 0)
            ask.setSpacing(0)
            rule = QFrame()
            rule.setFixedHeight(1)
            rule.setStyleSheet("background:#2c2c2c;")
            ask.addWidget(rule)
            head = QHBoxLayout()
            head.setContentsMargins(0, 4, 0, 2)
            self.attend_title, self.attend_count = dim(), dim()
            said(self.attend_title.setText, "İlgi bekleyenler", "Needs attention")
            head.addWidget(self.attend_title)
            head.addStretch()
            head.addWidget(self.attend_count)
            ask.addLayout(head)
            self.attend_rows = QVBoxLayout()
            self.attend_rows.setSpacing(0)
            ask.addLayout(self.attend_rows)
            self.attend.hide()
            self.box.addWidget(self.attend)

            self.sessions = QVBoxLayout()
            self.sessions.setSpacing(0)
            self.listed = None  # listede çizili olan
            self.blinking = []
            pulse = QTimer(self)
            pulse.timeout.connect(self.blink)
            pulse.start(40)

            self.total = self.settings.value("total", False, type=bool)
            self.period = self.settings.value("period", "H")
            self.chart_metric = self.settings.value("chart_metric", "tokens")
            tabs = QHBoxLayout()
            tabs.setSpacing(2)
            self.tabs = {False: self.tab(("Oturum", "Session"), lambda: self.pick("total", False)),
                         True: self.tab(("Toplam", "Total"), lambda: self.pick("total", True))}
            for tab in self.tabs.values():
                tabs.addWidget(tab)
            tabs.addStretch()
            self.periods = {}
            for key, short, tip in (("G", ("G", "D"), ("Bugün", "Today")),
                                    ("H", ("H", "W"), ("Son 7 gün", "Last 7 days")),
                                    ("A", ("A", "M"), ("Son 30 gün", "Last 30 days")),
                                    ("T", ("T", "All"), ("Tüm zamanlar", "All time"))):
                self.periods[key] = self.tab(short, lambda k=key: self.pick("period", k))
                said(self.periods[key].setToolTip, *tip)
                tabs.addWidget(self.periods[key])
            self.extra = QWidget()  # tam görünüme özel kısım
            more = QVBoxLayout(self.extra)
            more.setSpacing(6)
            more.setContentsMargins(0, 0, INSET, 6)
            self.clip = Clip(self.extra)
            self.box.addWidget(self.clip)
            more.addLayout(self.sessions)
            more.addLayout(tabs)

            self.graph = QWidget()
            graph = QVBoxLayout(self.graph)
            graph.setContentsMargins(0, 2, 0, 4)
            graph.setSpacing(4)
            self.big, self.first, self.last = QLabel(), dim(), dim()
            self.chart = Chart()
            ends = QHBoxLayout()
            ends.addWidget(self.first)
            ends.addStretch()
            ends.addWidget(self.last)
            graph.addWidget(self.big)
            graph.addWidget(self.chart)
            graph.addLayout(ends)
            more.addWidget(self.graph)

            self.values, self.names = {}, {}
            for key, ico, text in (("tokens", "token", ("Token", "Tokens")),
                                   ("hit", "cache", ("Önbellek isabeti", "Cache hit rate")),
                                   ("active", "timer", ("Aktif süre", "Active time")),
                                   ("lines", "lines", ("Satırlar", "Lines"))):
                self.values[key], self.names[key] = QLabel("–"), QLabel()
                said(self.names[key].setText, *text)
                entry = ClickRow(lambda k=key: self.pick("chart_metric", k))
                line = QHBoxLayout(entry)
                line.setContentsMargins(0, 0, 0, 0)
                line.addWidget(icon_label(ico))
                line.addWidget(self.names[key])
                line.addStretch()
                line.addWidget(self.values[key])
                more.addWidget(entry)

            keep = self.heart.sizePolicy()
            keep.setRetainSizeWhenHidden(True)
            self.heart.setSizePolicy(keep)
            self.clip.reveal(1.0 if self.details else 0.0)

            self.history = load_history()
            self.hours = hourly(self.history["records"]) or None  # None: henüz taranmadı
            self.scanner = None

            pos = self.settings.value("pos")
            if pos is not None and QApplication.screenAt(pos):
                self.move(pos)

            timer = QTimer(self)
            timer.timeout.connect(self.refresh)
            timer.start(5000)
            self.show_mode()
            self.refresh()
            self.set_mini(self.settings.value("mini", False, type=bool))

        def language_button(self):
            b = button("gauge", ("Switch to English", "Türkçeye geç"), self.switch_language)
            b.setIcon(QIcon(pixmap("gauge", 16, ACCENT)))
            b.setIconSize(QSize(16, 16))
            b.setFixedSize(20, BUTTON)
            b.setStyleSheet("padding:0;")
            return b

        def switch_language(self):
            global LANG
            LANG = "en" if LANG == "tr" else "tr"
            self.settings.setValue("lang", LANG)
            for setter, turkish, english in texts:
                setter(loc(turkish, english))
            self.cache, self.listed = (None, None), None
            self.refresh()
            self.fit()

        def tab(self, text, slot):
            b = QToolButton(objectName="tab")
            said(b.setText, *text)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False: slot())
            return b

        def pick(self, name, value):
            if self.busy:
                return
            if name == "chart_metric" and not self.total:
                return
            setattr(self, name, value)
            self.settings.setValue(name, value)
            if name == "details":
                self.unfold()
                return
            self.cache = (None, None)
            self.show_mode()
            self.refresh()

        def unfold(self):
            """Ayrıntıları kayarak açar ya da kapatır."""
            card, stage = self.full, self.stage
            top, bottom = self.y(), self.y() + self.height()
            screen = QApplication.screenAt(self.geometry().center())
            if screen:
                area = screen.availableGeometry()
                stage.up = area.bottom() - bottom < top - area.top()
            self.busy = True
            stage.still, stage.image = snapshot(card), None
            stage.extra = self.clip.full_height()
            tall = card.height() - self.clip.height() + stage.extra
            stage.setGeometry(self.x(), bottom - tall if stage.up else top, WIDTH, tall)
            stage.t = 0.0 if self.details else 1.0
            stage.show()
            stage.repaint()
            QTimer.singleShot(30, lambda: self.rehearse(top, bottom))

        def rehearse(self, top, bottom):
            """Katman ekrandayken görünmez pencereyi açık hâle getirip fotoğrafını çeker."""
            stage, card = self.stage, self.full
            self.setWindowOpacity(0)
            self.more.setIcon(QIcon(pixmap("collapse" if self.details else "expand",
                                           14, ACCENT)))
            self.heart.setVisible(False)
            self.show_attend()
            self.clip.reveal(1.0)
            self.resize_to_content(top, bottom)
            stage.image = snapshot(card)
            stage.split = self.clip.mapTo(card, QPoint()).y()
            spot = self.heart.mapTo(card, QPoint())
            stage.spot = QPointF(spot.x() + self.heart.width() / 2,
                                 spot.y() + self.heart.height() / 2)
            stage.heart = self.heart.icon().pixmap(48, 48)
            stage.update()
            hz = self.screen().refreshRate() or 60
            self.clock.start()
            self.motion.start(max(1, int(1000 / hz)))

        def morph(self, mini):
            """Çubukla kompakt kart arasında kartı uzatıp kısaltarak geçer."""
            if self.busy or not self.isVisible():
                self.set_mini(mini)
                return
            stage = self.stage
            lead0, lead1 = self.lead
            top = self.y() + lead0
            bottom = self.y() + self.height() - lead1
            screen = QApplication.screenAt(self.geometry().center())
            up = bool(screen) and (screen.availableGeometry().bottom() + 1 - bottom
                                   < top - screen.availableGeometry().top())
            self.busy = True
            stage.up, stage.t = up, 0.0 if not mini else 1.0
            if mini:
                card = snapshot(self.full)
                stage.shape = (None, card, bottom - top, bottom - top, 0, 0)
                stage.setGeometry(self.x(), top, WIDTH, bottom - top)
            else:
                strip = snapshot(self.mini)
                pad = lead0 + lead1
                stage.shape = (strip, None, bottom - top, bottom - top, pad, lead0)
                stage.setGeometry(self.x(), top - pad, WIDTH, bottom - top + 2 * pad)
            stage.show()
            stage.repaint()
            QTimer.singleShot(30, lambda: self.rehearse_morph(mini, top, bottom, up))

        def rehearse_morph(self, mini, top, bottom, up):
            """Katman ekrandayken görünmez pencereyi yeni görünüme çevirip fotoğrafını çeker."""
            stage = self.stage
            strip, card, core, full, pad, lead = stage.shape
            self.setWindowOpacity(0)
            self.busy = False
            self.set_mini(mini)
            self.busy = True
            lead0, lead1 = self.lead
            if mini:
                strip = snapshot(self.mini)
                core = self.height() - lead0 - lead1
                pad, lead = lead0 + lead1, lead0
            else:
                card = snapshot(self.full)
                full = self.height()
            stage.shape = (strip, card, core, full, pad, lead)
            stage.setGeometry(self.x(), (bottom - full - pad) if up else (top - pad),
                              WIDTH, full + 2 * pad)
            stage.update()
            self.glide = (1.0, 0.0, 300) if mini else (0.0, 1.0, UNFOLD_MS)
            self.clock.start()
            self.motion.start(max(1, int(1000 / (self.screen().refreshRate() or 60))))

        def land(self):
            self.setWindowOpacity(1)
            QTimer.singleShot(30, self.clear_stage)
            self.busy = False
            self.refresh()

        def clear_stage(self):
            self.stage.hide()
            self.stage.shape = None

        def advance(self):
            if self.glide:
                start, end, span = self.glide
                done = min(1.0, self.clock.elapsed() / span)
                self.stage.t = start + (end - start) * done
                self.stage.repaint()
                if done >= 1.0:
                    self.motion.stop()
                    self.glide = None
                    self.land()
                return
            done = min(1.0, self.clock.elapsed() / UNFOLD_MS)
            self.stage.t = done if self.details else 1.0 - done
            self.stage.repaint()
            if done >= 1.0:
                self.motion.stop()
                self.settle()

        def resize_to_content(self, top, bottom):
            self.full.layout().activate()
            self.layout().activate()
            height = self.layout().sizeHint().height()
            self.setMinimumHeight(0)
            self.setMaximumHeight(16777215)
            self.setGeometry(self.x(), bottom - height if self.stage.up else top, WIDTH, height)
            self.setFixedSize(WIDTH, height)

        def settle(self):
            stage = self.stage
            top = self.y()
            bottom = top + self.height()
            self.clip.reveal(1.0 if self.details else 0.0)
            self.heart.setVisible(self.details)
            self.show_attend()
            self.resize_to_content(top, bottom)
            self.repaint()
            self.setWindowOpacity(1)
            QTimer.singleShot(30, stage.hide)
            self.busy = False
            self.refresh()

        def show_mode(self):
            for key, tab in self.tabs.items():
                tab.setChecked(key == self.total)
            for key, tab in self.periods.items():
                tab.setChecked(key == self.period)
                tab.setVisible(self.total)
            self.graph.setVisible(self.total)
            self.heart.setVisible(self.details)
            self.show_attend()
            self.more.setIcon(QIcon(pixmap("collapse" if self.details else "expand",
                                           14, ACCENT)))
            for key, label in self.names.items():
                chosen = self.total and key == self.chart_metric
                label.setStyleSheet(f"color:{ACCENT};" if chosen else "")
            self.fit()

        def scan(self):
            if update_history(self.history) or self.hours is None:
                self.hours = hourly(self.history["records"])

        def show_total(self):
            if self.hours is None:
                self.big.setText(loc("Hesaplanıyor…", "Calculating…"))
                return
            parts = buckets(self.hours, self.period)
            stats = summed(parts)
            for key, text in shown(stats).items():
                self.values[key].setText(text)
            span = {"G": loc("bugün", "today"), "H": loc("son 7 gün", "last 7 days"),
                    "A": loc("son 30 gün", "last 30 days"),
                    "T": loc("tüm zamanlar", "all time")}[self.period]
            name = {"tokens": loc("token", "tokens"),
                    "hit": loc("önbellek isabeti", "cache hit rate"),
                    "active": loc("aktif süre", "active time"),
                    "lines": loc("değişen satır", "changed lines")}[self.chart_metric]
            value = (f"{stats['added'] + stats['removed']}" if self.chart_metric == "lines"
                     else shown(stats)[self.chart_metric])
            self.big.setText(f'<span style="font-size:20px">{value}</span> '
                             f'<span style="color:#8d8d8d">{name} · {span}</span>')
            self.chart.show_bars(
                [(f"{label}: " + (str(measure(v, self.chart_metric)) if self.chart_metric == "lines"
                                  else shown(v)[self.chart_metric]), measure(v, self.chart_metric))
                 for label, v in parts])
            self.first.setText(parts[0][0])
            self.last.setText(parts[-1][0])
            self.fit()

        def set_mini(self, mini):
            self.settings.setValue("mini", mini)
            self.full.setVisible(not mini)
            self.mini.setVisible(mini)
            self.fit()

        def open_session(self, path):
            """Tıklanan oturumu Claude'da açar; kaydı yoksa ve sınır satırında burada gösterir."""
            link = path and claude_link(app_records().get(path.stem))
            if link and QDesktopServices.openUrl(QUrl(link)):
                return
            if path and not self.details:
                self.details = True
                self.settings.setValue("details", True)
                self.clip.reveal(1.0)
                self.show_mode()
            self.set_mini(False)
            if path:
                self.choose(path)

        def alert(self, data):
            """Dolan sınırları ve bekleyen oturumları kulakçığa verir."""
            rows = []
            for key, name in (("five_hour", loc("5 saatlik sınır doldu", "5-hour limit reached")),
                              ("seven_day", loc("Haftalık sınır doldu", "Weekly limit reached"))):
                item = data.get(key)
                if item and item["used_percentage"] >= 100 and item["resets_at"] > time.time():
                    rows.append((None, name, fmt_reset(item["resets_at"]), RED))
            rows = (rows + self.waiting)[:LIST_SIZE]
            if rows == self.mini.alerts:
                return
            count = len(rows)
            if not rows:
                label = ""
            elif all(row[3] == ORANGE for row in rows):
                label = loc(f"{count} soru", f"{count} question" + ("s" if count > 1 else ""))
            else:
                label = loc(f"{count} uyarı", f"{count} alert" + ("s" if count > 1 else ""))
            self.mini.show_alerts(rows, label)
            self.fit()

        def fit(self):
            """Kartı yerinde tutarak boyutlandırır; alt yarıdaki pencere yukarı açılır."""
            if self.busy:
                return
            old = self.geometry()
            top = old.top() + self.lead[0]
            bottom = old.top() + old.height() - self.lead[1]
            screen = QApplication.screenAt(QPoint(old.center().x(), top + 20))
            up = False
            if screen:
                area = screen.availableGeometry()
                edge = bottom if self.isVisible() else top + 40
                up = area.bottom() + 1 - edge < top - area.top()
            lead = (0, 0)
            if not self.mini.isHidden():
                room = self.mini.reserve()
                lead = (room, 0) if up else (0, room)
                self.mini.place(up, lead)
            self.clip.reveal(self.clip.amount)
            self.full.layout().activate()
            self.mini.layout().activate()
            self.layout().activate()
            height = self.layout().sizeHint().height()
            y = top - lead[0]
            if up and self.isVisible():
                y = max(area.top() - lead[0], bottom - (height - lead[1]))
            self.lead = lead
            # her görünüm aynı genişlikte: geçişte pencere yana büyümez
            if (old.y(), old.width(), old.height()) != (y, WIDTH, height):
                self.setMinimumHeight(0)
                self.setMaximumHeight(16777215)
                self.setGeometry(old.x(), y, WIDTH, height)
                self.setFixedSize(WIDTH, height)

        def toggle(self):
            self.setVisible(not self.isVisible())
            if self.isVisible():
                self.raise_()

        def choose(self, path):
            self.pinned = path
            self.cache = (None, None)
            if self.total:
                self.pick("total", False)
            else:
                self.refresh()

        def follow(self):
            self.cache = (None, None)
            self.choose(None)

        def row(self, *items):
            line = QHBoxLayout()
            for item in items:
                line.addStretch() if item is None else line.addWidget(item)
            self.box.addLayout(line)

        def limit(self, ico, text):
            pct, bar, reset = QLabel("–"), QProgressBar(), dim(loc("Veri yok", "No data"))
            bar.setTextVisible(False)
            label = QLabel()
            said(label.setText, *text)
            self.row(icon_label(ico), label, None, pct)
            self.box.addWidget(bar)
            eta = QLabel()
            eta.setStyleSheet(f"color:{ORANGE}; font-size:12px;")
            self.row(reset, None, eta)
            return pct, bar, reset, eta

        def blink(self):
            """Bekleyen ve çalışan noktaları yavaşça söndürüp yakar."""
            if self.busy:
                return
            wave = (math.cos(2 * math.pi * time.monotonic() / PULSE) + 1) / 2
            alpha = round(255 * (0.2 + 0.8 * wave))
            self.mini.poll(alpha)
            for label, color in self.blinking + self.attend_blink:
                rgb = QColor(color)
                label.setStyleSheet(f"color:rgba({rgb.red()},{rgb.green()},{rgb.blue()},{alpha});"
                                    " font-size:10px;")

        def show_sessions(self):
            found = overview()
            listed = [(p, n, s, {"ask": loc("soru", "question"), "perm": loc("izin", "permission"),
                          "fail": loc("tekrar dene", "retry"),
                          "run": loc("şimdi", "now")}.get(s) or fmt_idle(i))
                      for p, n, s, i in found]
            # listeden düşen seçim bırakılır, yoksa altta sessizce eski oturum kalır
            if self.pinned and self.pinned not in [p for p, _, _, _ in listed]:
                self.pinned = None
                self.cache = (None, None)
            # ayrıntısı altta görünen oturum vurgulanır
            latest = recent_sessions(1)
            current = None if self.total else (
                self.pinned or (latest[0][0] if latest else None))
            waited = {p: i for p, _, _, i in found}
            self.waiting = [(p, n, f"{tag} · {fmt_idle(waited[p])}" if s != "fail" else tag,
                             COLORS[s])
                            for p, n, s, tag in listed if s in ("ask", "perm", "fail")]
            self.update_attend()
            if (listed, current) == self.listed:
                return
            self.listed = (listed, current)
            self.blinking = []
            for layout in (self.sessions, self.dots):
                while layout.count():
                    old = layout.takeAt(0).widget()
                    old.hide()
                    old.deleteLater()
            for path, name, state, age in listed[:LIST_SIZE]:
                color = COLORS[state]
                dot = QLabel("●")
                dot.setStyleSheet(f"color:{color}; font-size:10px;")
                dot.setToolTip(name)
                self.dots.addWidget(dot)
                dot.show()

                row = QWidget()
                line = QHBoxLayout(row)
                line.setContentsMargins(0, 0, 0, 0)
                mark = QLabel("●")
                mark.setStyleSheet(f"color:{color}; font-size:10px;")
                mark.setFixedWidth(20)
                pick = QToolButton(objectName="entry")
                pick.setText(short_name(name, 32).replace("&", "&&"))
                pick.setToolTip(name)
                if path == current:
                    pick.setStyleSheet(f"color:{ACCENT}; font-weight:600;")
                pick.setCursor(Qt.PointingHandCursor)
                pick.clicked.connect(lambda _=False, p=path: self.choose(p))
                line.addWidget(mark)
                line.addWidget(pick)
                line.addStretch()
                line.addWidget(dim(age))
                self.sessions.addWidget(row)
                if state in ("ask", "perm", "run"):
                    self.blinking += [(dot, color), (mark, color)]
                row.show()
            self.fit()

        def update_attend(self):
            """Kompakt görünümdeki ilgi bekleyen oturum satırlarını günceller."""
            rows = self.waiting[:LIST_SIZE]
            if rows == self.attended:
                return
            self.attended = rows
            while self.attend_rows.count():
                old = self.attend_rows.takeAt(0).widget()
                old.hide()
                old.deleteLater()
            self.attend_blink = []
            for path, name, note, color in rows:
                row = AttendRow(color, name, note, lambda p=path: self.open_session(p))
                self.attend_rows.addWidget(row)
                if color == ORANGE:
                    self.attend_blink.append((row.mark, color))
            self.attend_count.setText(str(len(rows)))
            self.show_attend()
            self.fit()

        def show_attend(self):
            self.attend.setVisible(bool(self.attended) and not self.details)

        def predict(self, used, item):
            now = time.time()
            if item["resets_at"] != self.window:
                self.window, self.samples = item["resets_at"], []
            if not self.samples:
                self.samples.append((now, used))
            elif used != self.samples[-1][1]:
                self.samples.append((item["seen_at"], used))
            return forecast(self.samples, now, self.window)

        def refresh(self):
            if self.busy:
                return
            self.show_sessions()
            data, seen, cells, tips = read_limits(), [], [], []
            self.alert(data)
            for key, (pct, bar, reset, eta) in self.bars.items():
                item = data.get(key)
                if not item:
                    continue
                seen.append(item["seen_at"])
                expired = item["resets_at"] <= time.time()
                used = 0 if expired else item["used_percentage"]
                pct.setText(percent(used))
                if key == "five_hour":
                    full = self.predict(used, item)
                    eta.setText(fmt_full(full) if full else "")
                bar.setValue(round(used))
                bar.setStyleSheet("QProgressBar::chunk { background:#e5383b; }"
                                  if used >= 90 else "")
                reset.setText(loc("Sıfırlandı", "Reset") if expired
                              else f"{loc('Sıfırlanma', 'Resets')}: {fmt_reset(item['resets_at'])}")
                five = key == "five_hour"
                cells.append((loc("5s", "5h") if five else loc("7g", "7d"), used))
                name = (loc("5 saatlik sınır", "5-hour limit") if five
                        else loc("Haftalık sınır", "Weekly limit"))
                amount = loc(f"%{used:.0f} kullanıldı", f"{used:.0f}% used")
                tips.append(f"{name}: {amount} · {reset.text()}")
            self.note.setText(
                f"{loc('Limit verisi', 'Limit data')}: {fmt_age(time.time() - min(seen))}" if seen
                else loc("Limit için Claude Code'da bir mesaj gönder",
                         "Send a message in Claude Code to get limits"))

            self.gauge.show_cells(cells, loc("Limit verisi yok", "No limit data"))
            self.gauge.setToolTip("\n".join(tips))
            if not self.mini.isHidden():
                self.fit()

            if not (self.scanner and self.scanner.is_alive()):
                self.scanner = threading.Thread(target=self.scan, daemon=True)
                self.scanner.start()
            if self.total:
                self.show_total()
                return

            found = recent_sessions()
            main = self.pinned or (found[0][0] if found else None)
            if not main or not main.exists():
                return
            stamp = tuple((str(p), p.stat().st_mtime) for p in session_files(main))
            if stamp == self.cache[0]:
                return
            s = session_stats(main)
            self.cache = (stamp, s)
            self.values["tokens"].setText(fmt_tokens(s["tokens"]))
            self.values["hit"].setText("–" if s["hit"] is None else percent(s["hit"]))
            self.values["active"].setText(fmt_duration(s["active"]))
            self.values["lines"].setText(
                f'<span style="color:#3fb950">+{s["added"]}</span> '
                f'<span style="color:#f85149">−{s["removed"]}</span>')

        # pencereyi sürükleme
        def mousePressEvent(self, e):
            if e.button() == Qt.LeftButton and not self.windowHandle().startSystemMove():
                self.drag = e.globalPosition().toPoint() - self.pos()

        def mouseMoveEvent(self, e):
            if self.drag is not None:
                self.move(e.globalPosition().toPoint() - self.drag)

        def mouseReleaseEvent(self, e):
            self.drag = None

        def moveEvent(self, e):
            self.settings.setValue("pos", self.pos() + QPoint(0, self.lead[0]))

    global LANG
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    LANG = QSettings("BarCode", "ClaudeKullanim").value("lang", "tr")

    # tek kopya: ikinci çalıştırma açık olanı gösterir/gizler
    name = "claude-kullanim-" + (os.environ.get("USERNAME") or os.environ.get("USER") or "")
    sock = QLocalSocket()
    sock.connectToServer(name)
    if sock.waitForConnected(300):
        return
    QLocalServer.removeServer(name)
    server = QLocalServer(app)
    server.listen(name)

    panel = Panel()

    def on_second():
        server.nextPendingConnection().close()
        panel.toggle()

    server.newConnection.connect(on_second)

    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Hotkey(QAbstractNativeEventFilter):
            def nativeEventFilter(self, kind, message):
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0312 and msg.wParam == 1:  # WM_HOTKEY
                    panel.toggle()
                return False, 0

        hotkey = Hotkey()
        app.installNativeEventFilter(hotkey)
        # Ctrl+Alt+K, basılı tutunca tekrarlamaz
        if not ctypes.windll.user32.RegisterHotKey(None, 1, 0x4003, ord("K")):
            print("Ctrl+Alt+K başka bir programda kullanılıyor.")

    tray = QSystemTrayIcon(QIcon(pixmap("gauge", 32, "#2f81f7")), app)
    menu = QMenu()
    said(menu.addAction("", panel.toggle).setText, "Göster / gizle", "Show / hide")
    said(menu.addAction("", app.quit).setText, "Çıkış", "Quit")
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: reason == QSystemTrayIcon.Trigger and panel.toggle())
    said(tray.setToolTip, "Claude Kullanım", "Claude Usage")
    tray.show()

    panel.show()
    shot = os.environ.get("KULLANIM_EKRAN")
    if shot:  # test için: görüntü al ve çık
        QTimer.singleShot(500, lambda: (panel.grab().save(shot), app.quit()))
    sys.exit(app.exec())


if __name__ == "__main__":
    if "--statusline" in sys.argv:
        statusline()
    elif "--kur" in sys.argv:
        install()
    elif "--kisayol" in sys.argv:
        shortcut()
    else:
        run_gui()
