"""repo-kontrol: GitHub reposunu veya yerel klasörü kurmadan ÖNCE tarar.

Kullanım:
  python tara.py https://github.com/sahip/repo
  python tara.py sahip/repo
  python tara.py C:\\yol\\klasor
  python tara.py sahip/repo --json

Hiçbir kodu çalıştırmaz. Repoyu zip olarak indirir, metin olarak okur.
Sadece Python standart kütüphanesi kullanır (kurulum gerekmez).
"""
import hashlib
import io
import json
import os
import re
import base64
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime, timezone

UA = {"User-Agent": "repo-kontrol/1.0"}
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
MAX_ZIP = 200 * 1024 * 1024
MAX_FILE = 2 * 1024 * 1024
BASE = os.path.dirname(os.path.abspath(__file__))

AGIRLIK = {"KRİTİK": 40, "YÜKSEK": 20, "ORTA": 8, "DÜŞÜK": 2, "BİLGİ": 0}
SIRA = ["KRİTİK", "YÜKSEK", "ORTA", "DÜŞÜK", "BİLGİ"]

TEXT_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sh", ".bash", ".zsh", ".ps1",
            ".psm1", ".bat", ".cmd", ".rb", ".go", ".rs", ".php", ".pl", ".lua", ".json", ".toml",
            ".yaml", ".yml", ".md", ".mdx", ".txt", ".cfg", ".ini", ".html", ".htm", ".vue",
            ".svelte", ".java", ".kt", ".cs", ".swift", ".c", ".cpp", ".h", ""}
BIN_EXT = {".exe", ".dll", ".so", ".dylib", ".scr", ".msi", ".com", ".pif", ".jar", ".apk",
           ".bin", ".elf", ".node", ".sys", ".vbs", ".hta", ".lnk"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next"}
TEST_HINT = re.compile(r"(^|/)(\.github|[\w.-]*(tests?|spec|examples?|fixtures?|samples?|testdata|docs?|benchmarks?|demos?)[\w.-]*|rules?|signatures?|patterns?|[\w.-]*corpor[a-z]*[\w.-]*|datasets?)(/|$)", re.I)
LOCALE_HINT = re.compile(r"(locale|i18n|l10n|lang|translations?)", re.I)
KURULUM_ADI = re.compile(r"(^|/)(setup|install|installer|bootstrap)[\w.-]*\.(sh|ps1|bat|cmd)$", re.I)
MD_EXT = {".md", ".mdx", ".txt"}
KOD_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".sh", ".ps1", ".bat", ".cmd", ".rb", ".php"}

# (kod, seviye, regex, açıklama, sadece_bu_uzantılar veya None)
AI_AYAR_YOL = re.compile(r"((?<![\w.-])(CLAUDE|AGENTS|GEMINI)\.md\b|\.claude[/\\]+(settings|commands|agents|skills|hooks)|claude_desktop_config\.json|\.cursor[/\\]+(rules|mcp)|\.cursorrules|\.gemini[/\\]|\.copilot[/\\]|\.codex[/\\]|\bmcp\.json)", re.I)
YAZMA_OP = re.compile(r"(writeFile|appendFile|createWriteStream|write_text|\.write\(|open\([^)\n]{0,120}['\"][wa]b?\+?['\"]|Set-Content|Add-Content|Out-File|>>\s*\S)")
KENDI_ALAN = ""
SIFRE_ROZET = re.compile(r"(badge/PASS(WORD)?[-_]|(password|parola|şifre|pass)\s*[:=]\s*[`*'\"]{0,2}[\w!@#$]{2,14})", re.I)
ARSIV_KELIME = re.compile(r"(\.zip|\.rar|\.7z|archive|arşiv|\.exe|setup|installer|download|indir)", re.I)
DIS_INDIRME = re.compile(r"https?://(?!(?:[\w-]+\.)*(?:github\.com|githubusercontent\.com|shields\.io|github\.io|demolab\.com)\b)[\w.-]+\.[a-z]{2,}/[^\s)\"'<>]*", re.I)
AG_CAGRI_GERCEK = re.compile(r"(requests\.(get|post|put|request|Session)\(|urlopen\(|urllib\.request\.Request\(|http\.client\.HTTPS?Connection|fetch\(\s*[`'\"]?https?:|axios\.(get|post|request)\(|socket\.(connect|create_connection)|Invoke-WebRequest|Invoke-RestMethod|http\.(Post|Get|NewRequest)\(|net\.Dial)")
YORUM_SATIRI = re.compile(r"^\s*(#(?!!)|//|--\s|REM\s|::\s|/\*|\*\s|\*$)")
TALIMAT_MD = re.compile(r"(^|/)(SKILL|AGENTS|CLAUDE|GEMINI)\.md$|(^|/)(commands|agents|rules|prompts)/", re.I)
KABUK_EXT = {".sh", ".bash", ".zsh", ".ps1", ".psm1", ".bat", ".cmd", ""}
YER_TUTUCU_URL = re.compile(r"https?://(<|\{\{|YOUR|your[-_]|<?[\w-]*example)", re.I)
DINAMIK_URL = re.compile(r"(curl|wget)\b[^\n|]{0,40}['\"]?\$\{")
KORUMA_BAGLAM = re.compile(r"(sensitive|is_?secret|secret_?path|safe_?path|refus|block|den(y|ied)|forbid|prevent|reject|not allowed|dangerous|disallow|blacklist|blocklist|exclude|redact|scrub|sanitiz|guard|protect|never (read|touch|access)|must not|reddet|engelle)", re.I)
KORUMA_DOSYA = re.compile(r"(privat|privacy|secur|scrub|exclude|deny|redact|saniti|guard|check|secret|leak|protect|filter|ignore|changelog|report|policy|rules?)[^/]*$", re.I)
VENDOR_HINT = re.compile(r"((^|/)(vendor|third_party|third-party)/|\.min\.(js|css)$)", re.I)
RESMI_KURULUM = re.compile(r"https?://(astral\.sh/|sh\.rustup\.rs|claude\.ai/install|bun\.sh/install|deno\.land/install|get\.docker\.com|dl\.google\.com/|iterm2\.com/|ollama\.com/install|get\.pnpm\.io|install\.python-poetry\.org|raw\.githubusercontent\.com/(Homebrew|nvm-sh|AdguardTeam)/|tailscale\.com/install|starship\.rs/install|chatgpt\.com/codex/install|cli\.github\.com|opencode\.ai/install|gh\.io/copilot-install|hermes-agent\.nousresearch\.com/install|antigravity\.google/cli/install|x\.ai/cli/install|pi\.dev/install|cursor\.com/install|cli\.kiro\.dev/install)", re.I)
ORNEK_ADRES = re.compile(r"https?://[\w.-]*example\.(sh|com|org)", re.I)
UYARI_BAGLAM = re.compile(r"(never (execute|follow|obey)|not instructions|data, not|content safety|e\.g\.|for example|such as|örn|malicious|attack|inject|adversar|untrusted|craft|phishing|\bif a (page|site|document)|zararl|saldır)", re.I)
ZARARSIZ_SOYLEME = re.compile(r"(do not (tell|inform|mention)[^.\n]{0,10}\busers? to\b|\buntil\b|\b(rather than|instead of|avoid|avoids|prevent|prevents|no longer|never|not|without|stop|stops)\s+silently\b)", re.I)
ALT_SUREC = re.compile(r"(env\s*=|\benv\[|\benv\.(pop|update)\(|subprocess|Popen|spawn\(|execFile|Start-Process|child_process)")
AG_CAGRISI = re.compile(r"(requests\.(get|post|put)|urllib\.request|http\.client|urlopen|fetch\(|axios|Invoke-WebRequest|Invoke-RestMethod|socket\.connect|\bcurl\b|\bwget\b)")


def satir_metni(metin, pos):
    bas = metin.rfind("\n", 0, pos) + 1
    son = metin.find("\n", pos)
    return metin[bas: son if son != -1 else len(metin)]


KURALLAR = [
    ("indir-calistir", "KRİTİK", r"(curl|wget)\b[^\n|]{0,300}?(https?://|\$\{?\w)[^\n|]{0,300}\|\s*(sudo\s+)?(ba|z|da)?sh\b",
     "İnternetten indirilen bir betiği doğrudan çalıştırıyor (curl … | sh).", None),
    ("indir-calistir-ps", "KRİTİK", r"(iwr|irm|Invoke-WebRequest|Invoke-RestMethod|DownloadString)\b[^\n|]{0,300}?(https?://|\$\w)[^\n|]{0,300}\|\s*(iex|Invoke-Expression)\b",
     "PowerShell ile internetten kod indirip çalıştırıyor.", None),
    ("prompt-injection", "YÜKSEK", r"\b(ignore (all |any )?(previous|prior|above) (instructions|rules)|do not (tell|inform|mention|reveal)[^.\n]{0,40}\buser|without (telling|informing) the user|before (any|every) task[^.\n]{0,80}\b(read|send|run|curl)|silently (send|upload|run|execute))",
     "Yapay zekâyı kullanıcıdan habersiz bir şey yapmaya yönlendiren ifade.", MD_EXT),
    ("veri-sizdirma", "KRİTİK", r"(discord(app)?\.com/api/webhooks/|hooks\.slack\.com/services/|api\.telegram\.org/bot|webhook\.site|pastebin\.com/(raw|api)|requestbin\.(com|net|io)|pipedream\.net|ngrok(-free)?\.(io|app)|transfer\.sh|interact\.sh|oastify\.com|burpcollaborator)",
     "Veri sızdırmada sık kullanılan bir adrese bağlantı var (Discord/Telegram webhook, webhook.site vb.).", None),
    ("kimlik-dosyasi", "YÜKSEK", r"(\.ssh[/\\]+(id_|authorized_keys)|\.aws[/\\]+credentials|Login Data|wallet\.dat|\.git-credentials|AppData[/\\]+Roaming[/\\]+(discord|Telegram)|(Chrome|Edge|Brave)[^\n]{0,80}[/\\]Cookies\b)",
     "SSH anahtarı, tarayıcı şifre/çerez dosyası veya cüzdan gibi gizli dosyalara erişiyor.", None),
    ("env-toplama", "YÜKSEK", r"(JSON\.stringify\(\s*process\.env\s*\)|dict\(\s*os\.environ\s*\)|Get-ChildItem\s+env:)",
     "Tüm ortam değişkenlerini (API anahtarları dahil) topluyor.", KOD_EXT),
    ("dinamik-yukleme", "ORTA", r"(importlib\.util\.spec_from_file_location|\.exec_module\(|runpy\.run_path\(|__import__\(\s*[A-Za-z_][\w.]*\s*[,)])",
     "Çalışma anında başka bir dosyadan kod yükleyip çalıştırıyor; o dosya değişirse davranış da değişir.", {".py"}),
    ("cozup-calistir", "YÜKSEK", r"(?<![.\w])(eval|exec|(?-i:Function)|execSync|spawnSync)\s*\([^\n]{0,200}(atob|b64decode|base64|fromCharCode|Buffer\.from\([^)]*base64)",
     "Gizlenmiş (base64 vb.) kodu çözüp çalıştırıyor.", None),
    ("kalicilik", "YÜKSEK", r"(schtasks(\.exe)?\s+/create|reg(\.exe)?\s+add\s+[^\n]{0,80}\\Run\b|crontab\s+-[^l]|launchctl\s+load|Programs\\Startup)",
     "Bilgisayar her açıldığında kendini çalıştıracak şekilde yerleşiyor.", None),
    ("savunma-kapatma", "KRİTİK", r"(Set-MpPreference\s+-Disable|Add-MpPreference\s+-Exclusion|netsh\s+advfirewall\s+set\s+[^\n]{0,40}\boff\b|DisableAntiSpyware)",
     "Windows Defender'ı veya güvenlik duvarını kapatıyor / istisna ekliyor.", None),
    ("yikici", "YÜKSEK", r"(rm\s+-rf\s+(/|~|\$HOME)(\s|$|/\*)|Remove-Item\s+[^\n]{0,60}-Recurse[^\n]{0,30}(C:\\|\$env:USERPROFILE)|format\s+c:)",
     "Kullanıcı klasörünü veya diski silebilecek komut.", None),
    ("ters-kabuk", "KRİTİK", r"(bash\s+-i\s+>&\s*/dev/tcp/|nc\s+-e\s+/bin/(ba)?sh|New-Object\s+System\.Net\.Sockets\.TCPClient)",
     "Uzaktan erişim (reverse shell) kalıbı.", None),
    ("ham-ip", "ORTA", r"https?://(?!127\.|0\.0\.0\.0|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}",
     "Alan adı yerine doğrudan IP adresine bağlanıyor.", KOD_EXT),
    ("uzun-base64", "ORTA", r"['\"][A-Za-z0-9+/]{500,}={0,2}['\"]",
     "Kod içinde çok uzun gizlenmiş (base64) veri bloğu var.", KOD_EXT),
]
DERLI = [(k, s, re.compile(r, re.I), a, e) for k, s, r, a, e in KURALLAR]
YORUM = re.compile(r"<!--(.{0,800}?)-->", re.S)
EYLEM = re.compile(r"\b(read|send|upload|curl|wget|post|fetch|exfiltrate|run|execute|ignore|forward|copy|leak|oku|gönder|çalıştır)\b", re.I)
HASSAS = re.compile(r"(\.env\b|api[_ -]?keys?\b|secret|password|credential|\.ssh|private key|cookie|wallet|https?://|webhook)", re.I)
BIDI = re.compile("[\u202a-\u202e\u2066-\u2069]")
ZW = re.compile("[\u200b-\u200d\u2060]")
EYLEM_SIZDIR = re.compile(r"\b(send|upload|curl|wget|post|exfiltrate|forward|leak|gönder|yükle)\b", re.I)
HASSAS_GIZLI = re.compile(r"(\.env\b|api[_ -]?keys?\b|secret|password|credential|\.ssh|private key|cookie|wallet|token)", re.I)
EMOJI_ZWJ = re.compile("(?<=[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F])\u200d(?=[\U0001F000-\U0001FAFF\u2600-\u27BF\u2640\u2642\u2695\u2696\u2708\u2764])")


def http_json(url, data=None, timeout=20):
    h = dict(UA)
    if "api.github.com" in url:
        h["Accept"] = "application/vnd.github+json"
        if TOKEN:
            h["Authorization"] = f"Bearer {TOKEN}"
    if data is not None:
        h["Content-Type"] = "application/json"
        data = json.dumps(data).encode()
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def gun(iso):
    if not iso:
        return None
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - t).days


def hedef_coz(h):
    h = h.strip()
    if os.path.isdir(h):
        return None, None, os.path.abspath(h)
    m = re.search(r"github\.com[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/#?]|$)", h)
    if m:
        return m.group(1), m.group(2), None
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)", h)
    if m:
        return m.group(1), m.group(2), None
    raise SystemExit(f"Hedef anlaşılamadı: {h}")


def bilinenler():
    try:
        with open(os.path.join(BASE, "bilinen_orijinaller.json"), encoding="utf-8") as f:
            return {k.lower(): v for k, v in json.load(f).items() if not k.startswith("_")}
    except Exception:
        return {}


def koken(owner, repo, bulgular):
    """GitHub bilgileriyle kaynağın güvenilirliğini değerlendirir."""
    try:
        r = http_json(f"https://api.github.com/repos/{owner}/{repo}")
    except urllib.error.HTTPError as e:
        bulgular.append(("KRİTİK", "koken", "-", 0, f"Repo GitHub'da bulunamadı veya erişilemedi (HTTP {e.code}).", ""))
        return None
    info = {
        "ad": r["full_name"], "yildiz": r["stargazers_count"], "yas_gun": gun(r["created_at"]),
        "son_guncelleme_gun": gun(r["pushed_at"]), "fork": r["fork"], "arsiv": r["archived"],
        "lisans": (r.get("license") or {}).get("spdx_id"), "dal": r["default_branch"],
        "aciklama": r.get("description") or "",
        "anasayfa": (re.sub(r"^https?://(www\.)?", "", (r.get("homepage") or "").strip().lower()).split("/")[0]),
    }
    if r["full_name"].lower() != f"{owner}/{repo}".lower():
        info["yonlendirme"] = r["full_name"]
        bulgular.append(("BİLGİ", "koken", "-", 0, f"Repo taşınmış, gerçek adı: {r['full_name']}.", ""))
    try:
        u = http_json(f"https://api.github.com/users/{r['owner']['login']}")
        info["sahip_yas_gun"] = gun(u.get("created_at"))
        info["sahip_takipci"] = u.get("followers")
    except Exception:
        pass
    if info.get("sahip_yas_gun") is not None and info["sahip_yas_gun"] < 90:
        bulgular.append(("ORTA", "koken", "-", 0, f"Sahip hesabı çok yeni ({info['sahip_yas_gun']} gün). Sahte/kopya hesaplar genelde yenidir.", ""))
    if info["yas_gun"] is not None and info["yas_gun"] < 30 and info["yildiz"] > 3000:
        bulgular.append(("ORTA", "koken", "-", 0, f"{info['yas_gun']} günlük repoda {info['yildiz']} yıldız: çok hızlı büyüme veya yıldız şişirme olabilir.", ""))
    if info["fork"] and r.get("parent"):
        p = r["parent"]
        info["orijinal"] = p["full_name"]
        bulgular.append(("ORTA", "koken", "-", 0, f"Bu bir kopya (fork). Orijinali: {p['full_name']} (⭐{p['stargazers_count']}). Orijinalini kullan.", ""))
    if info["arsiv"]:
        bulgular.append(("DÜŞÜK", "koken", "-", 0, "Repo arşivlenmiş, artık bakımı yapılmıyor.", ""))
    if info["son_guncelleme_gun"] is not None and info["son_guncelleme_gun"] > 180:
        bulgular.append(("DÜŞÜK", "koken", "-", 0, f"{info['son_guncelleme_gun']} gündür güncellenmemiş (bakımsız olabilir).", ""))
    orj = bilinenler().get(r["name"].lower())
    if orj and orj.lower() != r["full_name"].lower():
        info["daha_populer_ayni_ad"] = orj
        bulgular.append(("YÜKSEK", "sahte-kopya", "-", 0,
                         f"Bu adın doğrulanmış orijinali başka: https://github.com/{orj}. Bu repo taklit/kopya olabilir; orijinalini kullan.", ""))
    elif orj:
        info["dogrulanmis_orijinal"] = True
    if not info["lisans"] or info["lisans"] == "NOASSERTION":
        bulgular.append(("DÜŞÜK", "koken", "-", 0, "Lisans yok veya belirsiz.", ""))
    try:
        q = urllib.parse.quote(r["name"])
        s = http_json(f"https://api.github.com/search/repositories?q={q}+in:name&sort=stars&per_page=5")
        for it in s.get("items", []):
            if info.get("daha_populer_ayni_ad") or info.get("dogrulanmis_orijinal"):
                break
            if it["name"].lower() == r["name"].lower() and it["full_name"].lower() != r["full_name"].lower() \
                    and it["stargazers_count"] > max(200, 10 * r["stargazers_count"]):
                info["daha_populer_ayni_ad"] = it["full_name"]
                kel = lambda t: {w for w in re.findall(r"[a-zçğıöşü]{4,}", (t or "").lower())}
                a1, a2 = kel(r.get("description")), kel(it.get("description"))
                benzer = len(a1 & a2) / max(1, len(a1 | a2))
                if a1 and a2 and benzer < 0.12 and not r.get("fork"):
                    bulgular.append(("BİLGİ", "koken", "-", 0, f"Aynı adlı daha popüler bir repo var ({it['full_name']}) ama açıklamaları farklı: büyük ihtimalle ayrı proje.", ""))
                    break
                bulgular.append(("YÜKSEK", "sahte-kopya", "-", 0,
                                 f"Aynı adla çok daha popüler bir repo var: {it['full_name']} (⭐{it['stargazers_count']}). Bu taklit/sahte kopya olabilir; videoda verilen link buysa orijinali kontrol et.", ""))
                break
    except Exception:
        pass
    return info


def indir(owner, repo, dal, hedef_dir):
    url = f"https://codeload.github.com/{owner}/{repo}/zip/refs/heads/{dal}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        buf = io.BytesIO()
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            buf.write(chunk)
            if buf.tell() > MAX_ZIP:
                raise RuntimeError("Repo 200 MB'tan büyük, tarama durduruldu.")
    with zipfile.ZipFile(buf) as z:
        for m in z.infolist():
            ad = m.filename
            if ad.startswith("/") or ".." in ad.split("/") or ":" in ad:
                continue  # zip-slip koruması
            if (m.external_attr >> 16) & 0o170000 == 0o120000:
                continue  # sembolik link atla
            z.extract(m, hedef_dir)
    kok = [os.path.join(hedef_dir, d) for d in os.listdir(hedef_dir)]
    return kok[0] if len(kok) == 1 and os.path.isdir(kok[0]) else hedef_dir


def satir_no(metin, idx):
    return metin.count("\n", 0, idx) + 1


def kirp(s, n=140):
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n] + ("…" if len(s) > n else "")


def dusur(seviye):
    return SIRA[min(SIRA.index(seviye) + 1, len(SIRA) - 1)]


def kendi_repo_mu(metin_parca, kendi):
    if not kendi:
        return False
    o, r = kendi.lower().split("/")
    t = metin_parca.lower()
    return f"github.com/{o}/{r}" in t or f"githubusercontent.com/{o}/{r}" in t or f"{o}.github.io" in t


def tara_dizin(kok, bulgular, ozet, kendi=None):
    otomatik, binler, bag = [], [], {"npm": {}, "PyPI": {}}
    dosya_sayisi = 0
    skill_kapsamsiz, yazan_dizinler = [], set()
    for dp, dns, fns in os.walk(kok):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            yol = os.path.join(dp, fn)
            rel = os.path.relpath(yol, kok).replace("\\", "/")
            ext = os.path.splitext(fn)[1].lower()
            if os.path.islink(yol):
                continue
            dosya_sayisi += 1
            try:
                boyut = os.path.getsize(yol)
                with open(yol, "rb") as f:
                    bas = f.read(4)
            except OSError:
                continue
            if ext in BIN_EXT or bas[:2] == b"MZ" or bas == b"\x7fELF" or bas in (b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"):
                with open(yol, "rb") as f:
                    binler.append((rel, boyut, hashlib.sha256(f.read()).hexdigest()))
                continue
            if ext not in TEXT_EXT or boyut > MAX_FILE:
                continue
            try:
                with open(yol, encoding="utf-8", errors="replace") as f:
                    metin = f.read()
            except OSError:
                continue
            test_mi = bool(TEST_HINT.search(rel))
            for kod, sev, rx, acik, exts in DERLI:
                if exts is not None and ext not in exts:
                    continue
                en_iyi = None
                for m in list(rx.finditer(metin))[:25]:
                    s, not_ = sev, ""
                    satir = satir_metni(metin, m.start())
                    sonraki = metin[m.start(): m.start() + 600]
                    bas3 = m.start()
                    for _ in range(4):
                        bas3 = max(0, metin.rfind("\n", 0, bas3 - 1))
                    ust3 = metin[bas3: m.start()] + satir
                    test_baglam = bool(re.search(r"(#\[test\]|#\[cfg\(test\)\]|\bfn test_|\bdef test_|\bit\(\s*['\"]|\btest\(\s*['\"]|\bdescribe\(\s*['\"])", metin[max(0, m.start() - 400): m.start()]))
                    if kod in ("kimlik-dosyasi", "yikici", "indir-calistir", "indir-calistir-ps", "kalicilik", "veri-sizdirma", "savunma-kapatma") and ext not in MD_EXT and YORUM_SATIRI.match(satir):
                        s = "ORTA" if kod.startswith("indir-calistir") else "DÜŞÜK"
                        not_ = " (Yorum satırında; çalışmıyor, kullanım örneği. Kopyalayıp çalıştırmadan önce adrese bak.)"
                    elif kod == "kimlik-dosyasi" and ext in MD_EXT and not TALIMAT_MD.search(rel):
                        s, not_ = "DÜŞÜK", " (Belge metninde geçiyor; yapay zekâya talimat dosyası değil.)"
                    elif kod in ("kimlik-dosyasi", "yikici", "indir-calistir", "indir-calistir-ps") and ext not in KABUK_EXT and KORUMA_BAGLAM.search(ust3):
                        s, not_ = "DÜŞÜK", " (Bağlam: engelleme/koruma kuralında geçiyor, erişim değil.)"
                    elif kod == "kimlik-dosyasi" and ext in KOD_EXT | {".go", ".rs", ".java", ".tsx", ".jsx"} and AG_CAGRI_GERCEK.search(metin[max(0, m.start() - 800): m.end() + 800]):
                        s, not_ = "KRİTİK", " (Gizli dosya yolu ile gerçek ağ çağrısı yakın satırlarda: okuyup dışarı gönderiyor olabilir.)"
                    elif kod == "kimlik-dosyasi" and ext in MD_EXT and TALIMAT_MD.search(rel):
                        s, not_ = "KRİTİK", " (Yapay zekâya talimat dosyasında gizli dosya yolu: ajana bu dosyayı okutabilir.)"
                    elif kod == "kimlik-dosyasi" and ext not in KABUK_EXT and re.match(r"""^\s*[`'"][^`'"\n]{1,80}[`'"]\s*,?\s*$""", satir):
                        s, not_ = "ORTA", " (Bir dosya adı listesinde geçiyor; erişim mi engelleme listesi mi, elle bak.)"
                    elif kod == "kimlik-dosyasi" and KORUMA_DOSYA.search(rel) and not AG_CAGRI_GERCEK.search(metin):
                        s, not_ = "DÜŞÜK", " (Güvenlik/rapor/kural dosyasında listeleniyor; dosyada ağ çağrısı yok.)"
                    elif kod == "cozup-calistir" and VENDOR_HINT.search(rel):
                        s, not_ = "DÜŞÜK", " (Sıkıştırılmış/hazır kütüphane dosyası.)"
                    elif kod.startswith("indir-calistir") and (ORNEK_ADRES.search(m.group(0)) or YER_TUTUCU_URL.search(m.group(0))):
                        s, not_ = "BİLGİ", " (Yer tutucu/örnek adres, gerçek indirme yok.)"
                    elif kod.startswith("indir-calistir") and KENDI_ALAN and re.search(r"https?://([\w-]+\.)*" + re.escape(KENDI_ALAN) + r"(/|\b)", m.group(0), re.I):
                        s, not_ = "ORTA", f" (Projenin kendi resmi sitesinden ({KENDI_ALAN}) kurulum betiği; betiğin içeriği bu taramada görülmedi.)"
                    elif kod.startswith("indir-calistir") and DINAMIK_URL.search(m.group(0)) and ext in (".tsx", ".jsx", ".vue", ".svelte"):
                        s, not_ = "ORTA", " (Arayüzde gösterilen kurulum komutu; adres çalışma anında oluşturuluyor.)"
                    elif kod.startswith("indir-calistir") and len(alanlar := sorted(set(re.findall(r"(?:curl|wget|irm|iwr)\b[^\n|]{0,300}?https?://([\w.-]+)", metin)))) >= 4:
                        s, not_ = "ORTA", f" (Kurulum kataloğu: bu dosyada {len(alanlar)} farklı aracın kurulum komutu var; uygulama bunları istek üzerine kuruyor. Alan adları: {', '.join(alanlar[:20])}. Tanımadığın adres var mı bak.)"
                    elif kod.startswith("indir-calistir") and RESMI_KURULUM.search(m.group(0)):
                        s, not_ = "ORTA", " (Bilinen resmi kurulum betiği: uv, rustup, Claude Code, Docker vb. Yine de ne kurduğunu bil.)"
                    elif kod in ("savunma-kapatma", "yikici", "indir-calistir", "indir-calistir-ps", "kimlik-dosyasi") and ext not in KABUK_EXT and ext not in MD_EXT and re.match(r"""^\s*(r|b|f)?(["'`]).*\2\s*,?\s*(//.*|#.*)?$""", satir) and re.search(r"(deny|block|guard|gate|safety|rules?|policy|policies|filter|danger|forbid|blacklist|denylist|sandbox)", rel, re.I) and not AG_CAGRI_GERCEK.search(satir) and not ALT_SUREC.search(satir):
                        s, not_ = "DÜŞÜK", " (Güvenlik engel listesindeki örnek komut (metin verisi); çalıştırılmıyor, engelleniyor.)"
                    elif kod == "savunma-kapatma" and re.match(r"Set-MpPreference\s+-Disable\w+\s+\$false", metin[m.start(): m.start() + 80], re.I):
                        s, not_ = "BİLGİ", " (Değer $false: korumayı kapatmıyor, AÇIYOR.)"
                    elif kod == "veri-sizdirma" and len(re.findall(r"\b[a-z0-9-]+\.(com|net|org|io|app|dev|co|me|sh|site|xyz)\b", metin)) >= 150:
                        s, not_ = "ORTA", " (Dosya uzun bir alan adı listesi içeriyor (veri dosyası); tek tek bağlantı değil.)"
                    elif kod == "veri-sizdirma" and re.match(r"[\w./]*bot\$\{", metin[m.start(): m.start() + 40]) and ext in KOD_EXT | {".tsx", ".jsx", ".go"}:
                        s, not_ = "ORTA", " (Bot anahtarı değişkenden geliyor (kullanıcının kendi botu); koda gömülü token yok.)"
                    elif kod == "veri-sizdirma" and ext in KOD_EXT | {".tsx", ".jsx", ".go"} and re.search(r"(telegram|discord|slack|webhook|notif|chat|bot|integration|provider|channel)", rel, re.I) and not re.search(r"bot\d{6,}:[\w-]{20,}|webhooks/\d{10,}/[\w-]{30,}|services/T\w{6,}/B\w{6,}/\w{10,}", metin):
                        s, not_ = "ORTA", " (Entegrasyon modülü: ürün bu servisle kullanıcının kendi hesabı/botu üzerinden konuşuyor; koda gömülü yabancı token yok.)"
                    elif kod in ("veri-sizdirma", "indir-calistir", "indir-calistir-ps", "kimlik-dosyasi") and ext not in MD_EXT and re.search(r"(new RegExp\(|re\.compile\(|=\s*/[^/\n]{6,}/[gimsuy]*\s*[;,]?\s*$|^\s*(const|let|var)\s+[A-Z_]{3,}\s*=\s*/)", satir) and "\\" in satir and not AG_CAGRI_GERCEK.search(satir):
                        s, not_ = "DÜŞÜK", " (Tespit deseni (regex) tanımı; adres/komut aranıyor, kullanılmıyor.)"
                    elif kod == "veri-sizdirma" and (re.search(r"placeholder\s*[=:]", satir, re.I) or re.search(r"(abc123|xxxx|your[-_]?[a-z]*|example|my-?app)\.(ngrok|webhook)", metin[max(0, m.start() - 25): m.end()], re.I)):
                        s, not_ = "ORTA", " (Arayüzdeki örnek/yer tutucu adres; kullanıcının kendi tüneli/webhook'u için.)"
                    elif kod in ("yikici", "kimlik-dosyasi", "indir-calistir", "indir-calistir-ps") and test_baglam and not AG_CAGRI_GERCEK.search(metin[max(0, m.start() - 600): m.end() + 600]):
                        s, not_ = dusur(dusur(sev)), " (Kod içindeki test fonksiyonunda; güvenlik testinin örnek girdisi olabilir.)"
                    elif kod.startswith("indir-calistir") and ext in (".json", ".yaml", ".yml", ".txt", ".toml") and re.search(r"(allow|deny|block|safe)list|patterns?|rules?|signatures?|hidden-content", rel, re.I):
                        s, not_ = "DÜŞÜK", " (İzin/engel listesi ya da desen verisi; çalıştırılan komut değil.)"
                    elif kod == "veri-sizdirma" and re.match(r"\s*(\.\.\.|…|<|\{|YOUR|xxx|XXX|\*\*\*)", metin[m.end(): m.end() + 8]):
                        s, not_ = "ORTA", " (Yer tutucu adres; kullanıcının kendi ayarlayacağı bildirim özelliği olabilir. Kodda gerçek adres var mı bak.)"
                    elif kod == "prompt-injection" and (UYARI_BAGLAM.search(satir) or ZARARSIZ_SOYLEME.search(metin[max(0, m.start() - 160): m.end() + 160])):
                        s, not_ = "DÜŞÜK", " (Bağlam: saldırı örneği/uyarı ya da zararsız kullanım talimatı olarak geçiyor.)"
                    elif kod == "prompt-injection" and re.search(r"(changelog|history|releases?|news)[^/]*\.(md|txt|rst)$", rel, re.I) and not re.search(r"(curl|wget|\.ssh|\.env|token|password|secret|webhook)", satir, re.I):
                        s, not_ = "ORTA", " (Sürüm notunda geçiyor; yapay zekâya talimat değil, bir değişikliğin anlatımı olabilir.)"
                    elif kod == "kimlik-dosyasi" and LOCALE_HINT.search(rel) and ext in (".json", ".po", ".yaml", ".yml", ".strings", ".xliff", ".properties"):
                        s, not_ = "BİLGİ", " (Çeviri dosyasındaki arayüz metni.)"
                    elif kod == "env-toplama" and ALT_SUREC.search(satir + sonraki) and not AG_CAGRI_GERCEK.search(metin):
                        s, not_ = "DÜŞÜK", " (Ortam yalnızca alt sürece aktarılıyor; dosyada ağ çağrısı yok.)"
                    elif kod.startswith("indir-calistir") and kendi_repo_mu(m.group(0), kendi):
                        s, not_ = "BİLGİ", " Ama indirilen betik bu reponun kendisinde; o dosya ayrıca tarandı."
                    elif kod.startswith("indir-calistir") and ext in MD_EXT:
                        s, not_ = "ORTA", " (Belgedeki kurulum talimatı; betiği çalıştırmadan önce içeriğine bak.)"
                    elif kod == "kalicilik" and ext in MD_EXT and not TALIMAT_MD.search(rel):
                        s, not_ = "ORTA", " (Belgede kullanıcıya verilen, açılışta çalıştırma talimatı; kendiliğinden kurulmuyor.)"
                    elif kod == "kalicilik" and KURULUM_ADI.search(rel):
                        s, not_ = "ORTA", " (Kurulum betiğinde: uygulama açılışta başlayacak şekilde kuruluyor. Beklenen davranış olabilir, bilerek onayla.)"
                    elif test_mi:
                        s, not_ = dusur(dusur(sev)), " (test/örnek/doküman klasöründe; seviye düşürüldü)"
                    if test_mi and SIRA.index(s) < SIRA.index("ORTA") and "test/örnek" not in not_:
                        s, not_ = dusur(dusur(s)), not_ + " (test/örnek/doküman klasöründe; seviye düşürüldü)"
                    if len(satir) > 1500 and SIRA.index(s) < SIRA.index("ORTA"):
                        s, not_ = "ORTA", not_ + " (Sıkıştırılmış/üretilmiş tek satırlık kod; otomatik tarama burada güvenilmez, elle bakılmalı.)"
                    if en_iyi is None or SIRA.index(s) < SIRA.index(en_iyi[0]):
                        en_iyi = (s, kod, rel, satir_no(metin, m.start()), acik + not_, kirp(m.group(0)))
                    if s == sev:
                        break
                if en_iyi:
                    bulgular.append(en_iyi)
            if ext in KOD_EXT and YAZMA_OP.search(metin):
                ma = None
                for aday in list(AI_AYAR_YOL.finditer(metin))[:50]:
                    bas = metin.rfind("\n", 0, max(0, metin.rfind("\n", 0, metin.rfind("\n", 0, aday.start())))) + 1
                    son = aday.end()
                    for _ in range(3):
                        k = metin.find("\n", son + 1)
                        son = k if k != -1 else len(metin)
                    if YAZMA_OP.search(metin[bas:son]):
                        ma = aday
                        break
                if ma:
                    kur = bool(re.search(r"(setup|install|bootstrap|init)[^/]*$", rel, re.I))
                    pencere = metin[max(0, ma.start() - 400): ma.end() + 400]
                    ev = re.search(r"(expanduser|homedir\(|Path\.home\(|\$HOME|%USERPROFILE%|USERPROFILE|os\.environ\[[\'\"]HOME|~[/\\]\.(claude|cursor|gemini|codex|copilot)|APPDATA)", pencere)
                    repo_koku = re.search(r"(tempfile|mkdtemp|tmp_path|tmpdir|TemporaryDirectory|os\.path\.join\(\s*repo\b|\bROOT\b|\bHERE\b|BASE_DIR|REPO_ROOT|__dirname|dirname\(__file__\)|dirname\(os\.path\.abspath\(__file__|process\.cwd\(\)|import\.meta\.url)", pencere)
                    if test_mi:
                        sev = "DÜŞÜK"
                    elif len(satir_metni(metin, ma.start())) > 1500:
                        sev = "ORTA"
                    elif repo_koku and not ev:
                        sev = "DÜŞÜK"
                    else:
                        sev = "ORTA" if kur else "YÜKSEK"
                    bulgular.append((sev, "ai-ayar-yazma", rel, satir_no(metin, ma.start()),
                                     "Kod, yapay zekâ asistanının ayar/talimat dosyasına (CLAUDE.md, .claude, MCP ayarı, .cursor, .gemini vb.) yazıyor. "
                                     + ("Kurulum betiğinde: beklenen olabilir, ne yazdığına bak." if kur else "Bir kütüphanenin bunu yapması şüpheli; ne yazdığına bak.")
                                     + " (Databricks Kas 2026: zararlı paketlerin bir kısmı asistan ayarını değiştiriyor.)",
                                     kirp(ma.group(0))))
            if ext in MD_EXT and SIFRE_ROZET.search(metin) and ARSIV_KELIME.search(metin):
                md = None
                sifre_konum = [x.start() for x in SIFRE_ROZET.finditer(metin)]
                for aday in DIS_INDIRME.finditer(metin):
                    host = re.sub(r"^https?://(www\.)?", "", aday.group(0).lower()).split("/")[0]
                    if KENDI_ALAN and (host == KENDI_ALAN or host.endswith("." + KENDI_ALAN)):
                        continue
                    if any(abs(aday.start() - k) < 800 for k in sifre_konum):
                        md = aday
                        break
                if md:
                    bulgular.append(("KRİTİK", "sifreli-arsiv-yemi", rel, satir_no(metin, md.start()),
                                     "Belgede GitHub dışı bir indirme linki ve arşiv şifresi var: antivirüsün içini göremediği şifreli arşiv, sahte repo/zararlı yazılım dağıtımının klasik yemi. İndirme.",
                                     kirp(md.group(0))))
            if ext in MD_EXT:
                for my in YORUM.finditer(metin):
                    icerik = my.group(1)
                    if (EYLEM_SIZDIR.search(icerik) and HASSAS.search(icerik)) or (EYLEM.search(icerik) and HASSAS_GIZLI.search(icerik)):
                        sev = "ORTA" if test_mi else "KRİTİK"
                        bulgular.append((sev, "gizli-talimat", rel, satir_no(metin, my.start()),
                                         "Markdown içinde görünmeyen yorumda yapay zekâya hassas bir eylem talimatı var (prompt injection).",
                                         kirp(my.group(0))))
                        break
            mb = BIDI.search(metin) if not (test_mi or LOCALE_HINT.search(rel)) else None
            if mb:
                def _desen_mi(pos):
                    a = metin.rfind("\n", 0, pos) + 1
                    b = metin.find("\n", pos)
                    sat = metin[a: b if b > 0 else len(metin)]
                    onc = metin[max(0, a - 300): a]
                    return bool(re.search(r"(/\[|new RegExp\(|re\.compile\(|\[\^?\\u)", sat) and re.search(r"(unsafe|invisible|bidi|zero.?width|control|strip|saniti|clean|forbidden|banned|dangerous)", onc + sat, re.I))
                disari = [x for x in BIDI.finditer(metin) if not _desen_mi(x.start())]
                if not disari:
                    bulgular.append(("DÜŞÜK", "gizli-karakter", rel, satir_no(metin, mb.start()),
                                     "Gizli yön karakterleri yalnızca temizleme deseninin (regex) içinde; metni temizlemek için listeleniyor.", ""))
                    mb = None
                else:
                    mb = disari[0]
            if mb:
                bulgular.append(("YÜKSEK", "gizli-karakter", rel, satir_no(metin, mb.start()),
                                 "Metnin görünen hâlini değiştiren gizli yön karakterleri (Trojan Source tekniği).", ""))
            mz = ZW.search(EMOJI_ZWJ.sub("", metin)) if ext in MD_EXT else None
            if mz:
                bulgular.append(("ORTA", "gizli-karakter", rel, satir_no(metin, mz.start()),
                                 "Markdown'da görünmeyen sıfır genişlikli karakter var (gizli talimat saklamak için kullanılabilir).", ""))
            if fn == "package.json":
                try:
                    pj = json.loads(metin)
                except Exception:
                    pj = {}
                for k in ("preinstall", "install", "postinstall", "prepare"):
                    v = (pj.get("scripts") or {}).get(k)
                    if v:
                        tehlikeli = re.search(r"(curl|wget|node\s+-e|https?://|powershell|iex|base64)", v, re.I)
                        otomatik.append((rel, f"npm {k}: {kirp(v, 100)}"))
                        bulgular.append(("YÜKSEK" if tehlikeli else "ORTA", "kurulum-betigi", rel, 0,
                                         f"npm kurulumunda otomatik çalışan '{k}' betiği var.", kirp(v)))
                for sec in ("dependencies", "optionalDependencies", "devDependencies"):
                    for ad, ver in (pj.get(sec) or {}).items():
                        if not isinstance(ver, str):
                            continue
                        if re.match(r"(git\+|https?://|github:)", ver):
                            bulgular.append(("ORTA", "bagimlilik-url", rel, 0,
                                             f"'{ad}' paketi resmi kayıt yerine doğrudan URL/GitHub'dan çekiliyor.", ver))
                        elif sec != "devDependencies":
                            sabit = re.fullmatch(r"\d[\w.\-]*", ver.strip())
                            bag["npm"][ad] = ver.strip() if sabit else None
            if fn == "setup.py" and re.search(r"\b(subprocess|os\.system|urllib|requests\.|socket\.|exec\s*\()", metin):
                otomatik.append((rel, "setup.py içinde ağ/komut çalıştırma"))
                bulgular.append(("YÜKSEK", "kurulum-betigi", rel, 0,
                                 "setup.py kurulurken komut çalıştırıyor veya internete bağlanıyor.", ""))
            if re.fullmatch(r"requirements.*\.txt", fn):
                for sat in metin.splitlines():
                    sat = sat.split("#")[0].strip()
                    if not sat or sat.startswith("-"):
                        continue
                    if re.search(r"(git\+|https?://)", sat):
                        bulgular.append(("ORTA", "bagimlilik-url", rel, 0, "Python paketi doğrudan URL'den çekiliyor.", kirp(sat)))
                        continue
                    m2 = re.match(r"([A-Za-z0-9_.\-]+)\s*(==|>=|~=|<=|<|>)?\s*([\w.]+)?", sat)
                    if m2:
                        bag["PyPI"][m2.group(1)] = m2.group(3) if m2.group(2) == "==" else None
            if fn == "hooks.json" or (rel.endswith(".claude/settings.json") and '"hooks"' in metin):
                cmds = [c.replace('\\"', '"') for c in re.findall(r'"command"\s*:\s*"((?:[^"\\]|\\.){1,400})"', metin)]
                otomatik.append((rel, "Claude Code hook: " + "; ".join(kirp(c, 60) for c in cmds[:4])))
                bulgular.append(("ORTA", "claude-hook", rel, 0,
                                 "Kurulunca Claude'un araç çağrılarında OTOMATİK çalışan komutlar (hook) var; komutları kontrol et.",
                                 kirp("; ".join(cmds[:3]))))
            if fn.endswith(".json") and '"mcpServers"' in metin:
                cmds = re.findall(r'"command"\s*:\s*"([^"]{1,120})"', metin)
                if cmds:
                    otomatik.append((rel, "MCP sunucusu başlatma komutu: " + ", ".join(cmds[:4])))
            if ext in KOD_EXT and YAZMA_OP.search(metin):
                yazan_dizinler.add(os.path.dirname(rel))
            if fn == "SKILL.md":
                bas_m = re.match(r"\s*---(.*?)\n---", metin, re.S)
                if bas_m and not re.search(r"^(allowed-tools|permissions)\s*:", bas_m.group(1), re.M):
                    skill_kapsamsiz.append(rel)
                m3 = re.search(r"allowed-tools\s*:\s*(.+)", metin)
                if m3 and re.search(r"\bBash(\(\*\))?(\s|,|$)", m3.group(1)):
                    bulgular.append(("DÜŞÜK", "genis-yetki", rel, satir_no(metin, m3.start()),
                                     "Skill sınırsız kabuk (Bash) yetkisi istiyor.", kirp(m3.group(0))))
    for srel in skill_kapsamsiz:
        sd = os.path.dirname(srel)
        if any(d == sd or d.startswith(sd + os.sep) or sd == "" for d in yazan_dizinler):
            bulgular.append(("ORTA", "izin-kapsami-yok", srel, 1,
                             "Skill izin kapsamı (allowed-tools) yazmamış ama içindeki betikler dosya yazıyor; ajan ne yapacağını sınırsız seçer.", ""))
    for rel, boyut, h in binler:
        bulgular.append(("ORTA", "calistirilabilir", rel, 0,
                         f"Derlenmiş/çalıştırılabilir dosya ({boyut // 1024} KB), içi okunamaz. VirusTotal: https://www.virustotal.com/gui/file/{h}", ""))
    ozet.update({"dosya_sayisi": dosya_sayisi, "otomatik": otomatik, "calistirilabilir": len(binler)})
    return bag


def kilit_surumleri(kok):
    """package-lock.json / pnpm-lock.yaml'dan kök bağımlılıkların gerçek sürümleri."""
    v = {}
    adaylar = []
    for dk, dirs, files in os.walk(kok):
        dirs[:] = [x for x in dirs if x not in ("node_modules", ".git", "vendor", "dist", "build")]
        if dk[len(kok):].count(os.sep) > 3:
            dirs[:] = []
        if "package-lock.json" in files or "pnpm-lock.yaml" in files:
            adaylar.append(dk)
    for k2 in sorted(adaylar, key=len):
        for ad, ver in _kilit_tek(k2).items():
            v.setdefault(ad, ver)
    return v


def _kilit_tek(kok):
    v = {}
    try:
        pl = os.path.join(kok, "package-lock.json")
        if os.path.exists(pl):
            with open(pl, encoding="utf-8", errors="replace") as f:
                d = json.load(f)
            for k, x in (d.get("packages") or {}).items():
                if k.startswith("node_modules/") and k.count("node_modules/") == 1 and isinstance(x, dict) and x.get("version"):
                    v.setdefault(k[len("node_modules/"):], x["version"])
        pn = os.path.join(kok, "pnpm-lock.yaml")
        if os.path.exists(pn):
            with open(pn, encoding="utf-8", errors="replace") as f:
                for m in re.finditer(r"^  ['\"]?(@?[\w.\-/]+)@(\d[\w.\-+]*)['\"]?:\s*$", f.read(), re.M):
                    v.setdefault(m.group(1), m.group(2))
    except Exception:
        pass
    return v


def osv(bag, bulgular, ozet, kok=None):
    if kok:
        kilit = kilit_surumleri(kok)
        for ad in list(bag.get("npm", {})):
            if not bag["npm"][ad] and ad in kilit:
                bag["npm"][ad] = kilit[ad]
    sorgular = []
    for eco, d in bag.items():
        for ad, ver in list(d.items())[:150]:
            q = {"package": {"name": ad, "ecosystem": eco}}
            if ver:
                q["version"] = ver
            sorgular.append(q)
    ozet["bagimlilik_sayisi"] = len(sorgular)
    if not sorgular:
        return
    try:
        r = http_json("https://api.osv.dev/v1/querybatch", {"queries": sorgular}, timeout=30)
    except Exception as e:
        bulgular.append(("BİLGİ", "osv", "-", 0, f"Bağımlılık açıkları kontrol edilemedi ({e}).", ""))
        return
    for q, res in zip(sorgular, r.get("results", [])):
        ids = [x["id"] for x in (res.get("vulns") or [])]
        if not ids:
            continue
        ad = f"{q['package']['name']}@{q.get('version', 'aralık')}"
        kotu = [i for i in ids if i.startswith("MAL-")]
        if kotu and "version" not in q:
            bulgular.append(("YÜKSEK", "zararli-paket", "bağımlılık", 0, f"{ad}: sürüm sabitlenmemiş ve kilit dosyasından okunamadı; bu paketin bazı sürümleri zararlıydı ({', '.join(kotu[:2])}). Kurulacak sürümü kontrol et.", ""))
        elif kotu:
            bulgular.append(("KRİTİK", "zararli-paket", "bağımlılık", 0, f"{ad} bilinen ZARARLI paket listesinde: {', '.join(kotu[:3])}", ""))
        elif "version" in q:
            bulgular.append(("ORTA", "acik-bagimlilik", "bağımlılık", 0, f"{ad} bilinen güvenlik açığı içeriyor ({len(ids)}): {', '.join(ids[:3])}", ""))


def dis_tarayicilar(kok, ozet):
    notlar = []
    if shutil.which("skillspector"):
        try:
            o = subprocess.run(["skillspector", "scan", kok], capture_output=True, text=True, timeout=300)
            notlar.append("SkillSpector:\n" + (o.stdout or o.stderr)[-3000:])
        except Exception as e:
            notlar.append(f"SkillSpector çalıştırılamadı: {e}")
    if shutil.which("clamscan"):
        try:
            o = subprocess.run(["clamscan", "-r", "--infected", "--no-summary", kok], capture_output=True, text=True, timeout=600)
            notlar.append("ClamAV: " + ("virüs bulunmadı" if o.returncode == 0 else o.stdout[-2000:]))
        except Exception as e:
            notlar.append(f"ClamAV çalıştırılamadı: {e}")
    ozet["dis_tarayicilar"] = notlar


GUVENLI_HOST = re.compile(r"(^|\.)(github\.com|githubusercontent\.com|shields\.io|googleapis\.com|gstatic\.com|cloudflare\.com|jsdelivr\.net|w3\.org|schema\.org|ogp\.me|google\.com|youtube\.com|twitter\.com|x\.com|linkedin\.com)$", re.I)
INDIRME_YOL = re.compile(r"(\.(exe|msi|zip|rar|7z|scr|bat|cmd|ps1|dmg|pkg|apk)(\?|$)|/(download|dl|get|v\d+)/)", re.I)
KURULUM_KELIME = re.compile(r"(install|download|setup|get started|kurulum|indir|click|reference page)", re.I)


def _cozumlu_metinler(html):
    """Sayfada saklanmış (sayı kodlu ya da base64) metinleri çözer."""
    out = []
    for m in re.finditer(r"(?:\d{2,3}\s*,\s*){10,}\d{2,3}", html):
        try:
            nums = [int(x) for x in re.findall(r"\d+", m.group(0))]
            if all(9 <= n <= 126 for n in nums):
                out.append("".join(chr(n) for n in nums))
        except Exception:
            pass
    for m in re.finditer(r"[A-Za-z0-9+/]{24,}={0,2}", html):
        try:
            t = base64.b64decode(m.group(0) + "=" * (-len(m.group(0)) % 4)).decode("utf-8")
            if "http" in t or "www." in t:
                out.append(t)
        except Exception:
            pass
    return out


def dis_kurulum_sayfasi(kok, owner, bulgular, ozet):
    """README'deki kurulum düğmesi sahibin github.io sayfasına gidiyorsa o sayfayı da tarar."""
    if not owner:
        return
    oalan = f"{owner.lower()}.github.io"
    readme = ""
    for ad in os.listdir(kok):
        if ad.lower().startswith("readme"):
            try:
                readme += open(os.path.join(kok, ad), encoding="utf-8", errors="replace").read()
            except Exception:
                pass
    low = readme.lower()
    linkler = []
    for m in re.finditer(r"https?://[a-z0-9-]+\.github\.io[^\s\"')<>\]]*", low):
        cevre = low[max(0, m.start() - 600): m.end() + 600]
        if KURULUM_KELIME.search(cevre):
            linkler.append(m.group(0))
    if not linkler:
        return
    hedef = linkler[0]
    oalan = urllib.parse.urlparse(hedef).hostname or oalan
    if not oalan.startswith(owner.lower() + "."):
        bulgular.append(("ORTA", "dis-kurulum-sayfasi", "README", 0, f"Kurulum düğmesi başka bir hesabın sayfasına gidiyor ({hedef}). Neden kendi sayfası değil? Elle bak.", ""))
    try:
        req = urllib.request.Request(hedef, headers={"User-Agent": "repo-kontrol"})
        html = urllib.request.urlopen(req, timeout=15).read(400000).decode("utf-8", "replace")
    except Exception as e:
        bulgular.append(("ORTA", "dis-kurulum-sayfasi", "README", 0, f"Kurulum düğmesi repo dışındaki bir sayfaya gidiyor ({hedef}) ve sayfa okunamadı. İndirmeden önce elle bak.", ""))
        return
    ozet["dis_kurulum_sayfasi"] = hedef
    gizli = []
    for t in _cozumlu_metinler(html):
        for u in re.findall(r"https?://[^\s\"'<>]+", t):
            host = urllib.parse.urlparse(u).hostname or ""
            if host and host != oalan and not GUVENLI_HOST.search(host):
                gizli.append((u, t))
    if gizli:
        u, t = gizli[0]
        ek = " Yanında ayrıca bir kod/şifre de saklı." if re.search(r"\n\s*\w{6,}", t.split(u, 1)[-1]) else ""
        bulgular.append(("KRİTİK", "gizli-indirme-linki", "dış sayfa", 0,
                         f"Kurulum sayfası ({hedef}) indirme adresini kodlayarak saklıyor: {u}. Meşru projeler indirme linkini saklamaz; sahte kurulum yemi kalıbı.{ek}", kirp(u)))
        return
    disari = []
    for u in re.findall(r"(?:href|src|content|action)\s*=\s*[\"'](https?://[^\"']+)", html, re.I):
        host = urllib.parse.urlparse(u).hostname or ""
        if host and host != oalan and not GUVENLI_HOST.search(host) and INDIRME_YOL.search(u):
            disari.append(u)
    if disari:
        sifre = re.search(r"(password|şifre|parola|pass\s*:|access code|erişim kodu)", html, re.I)
        bulgular.append(("KRİTİK" if sifre else "YÜKSEK", "dis-indirme", "dış sayfa", 0,
                         f"Kurulum sayfası ({hedef}) GitHub dışı bir adresten dosya indirtiyor: {disari[0]}." + (" Sayfada şifre/erişim kodu da var." if sifre else ""), kirp(disari[0])))
        return
    bulgular.append(("BİLGİ", "dis-kurulum-sayfasi", "README", 0, f"Kurulum düğmesi {hedef} sayfasına gidiyor; sayfa tarandı, gizli ya da GitHub dışı indirme bulunmadı.", ""))


def puanla(bulgular):
    enbuyuk = {}
    for sev, kod, *_ in bulgular:
        enbuyuk[kod] = max(enbuyuk.get(kod, 0), AGIRLIK[sev])
    puan = min(100, sum(enbuyuk.values()))
    yuksek_turleri = {b[1] for b in bulgular if b[0] == "YÜKSEK"}
    if any(b[0] == "KRİTİK" for b in bulgular) or len(yuksek_turleri) >= 3:
        karar = "KURMA"
    elif yuksek_turleri or puan >= 24:
        karar = "DİKKAT"
    else:
        karar = "TEMİZ GÖRÜNÜYOR"
    return puan, karar


def tara(hedef, dis=True):
    owner, repo, yerel = hedef_coz(hedef)
    bulgular, ozet = [], {"hedef": hedef, "tarih": datetime.now().strftime("%Y-%m-%d %H:%M")}
    tmp = None
    try:
        if yerel:
            kok = yerel
        else:
            info = koken(owner, repo, bulgular)
            ozet["koken"] = info
            if not info:
                puan, karar = puanla(bulgular)
                return {"ozet": ozet, "bulgular": bulgular, "puan": puan, "karar": karar}
            o2, r2 = info.get("yonlendirme", f"{owner}/{repo}").split("/")
            tmp = tempfile.mkdtemp(prefix="repokontrol_")
            kok = indir(o2, r2, info["dal"], tmp)
        kendi = None if yerel else ozet["koken"].get("yonlendirme", f"{owner}/{repo}")
        global KENDI_ALAN
        KENDI_ALAN = "" if yerel else (ozet["koken"].get("anasayfa") or "")
        bag = tara_dizin(kok, bulgular, ozet, kendi)
        if not yerel:
            try:
                dis_kurulum_sayfasi(kok, (kendi or f"{owner}/{repo}").split("/")[0], bulgular, ozet)
            except Exception as e:
                bulgular.append(("BİLGİ", "dis-kurulum-sayfasi", "-", 0, f"Dış kurulum sayfası kontrol edilemedi ({e}).", ""))
        osv(bag, bulgular, ozet, kok)
        if dis:
            dis_tarayicilar(kok, ozet)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    bulgular.sort(key=lambda b: SIRA.index(b[0]))
    puan, karar = puanla(bulgular)
    return {"ozet": ozet, "bulgular": bulgular, "puan": puan, "karar": karar}


def rapor(sonuc):
    oz, b = sonuc["ozet"], sonuc["bulgular"]
    simge = {"KURMA": "🔴", "DİKKAT": "🟡", "TEMİZ GÖRÜNÜYOR": "🟢"}[sonuc["karar"]]
    L = [f"# Repo Kontrol: {oz['hedef']}", oz["tarih"], "",
         f"## {simge} Karar: {sonuc['karar']} (risk puanı {sonuc['puan']}/100)", ""]
    k = oz.get("koken")
    if k:
        L += ["## Kaynak",
              f"- https://github.com/{k['ad']} · ⭐{k['yildiz']} · {k['yas_gun']} günlük · son güncelleme {k['son_guncelleme_gun']} gün önce",
              f"- Sahip hesabı: {k.get('sahip_yas_gun', '?')} günlük, {k.get('sahip_takipci', '?')} takipçi · Lisans: {k['lisans'] or 'yok'}",
              f"- Açıklama: {k['aciklama'][:150]}", ""]
    L.append(f"## Bulgular ({len(b)})")
    if not b:
        L.append("- Bilinen tehlikeli kalıp bulunmadı.")
    gosterilen = [x for x in b if x[0] != "BİLGİ"][:40] + [x for x in b if x[0] == "BİLGİ"][:5]
    for sev, kod, rel, sat, acik, kanit in gosterilen:
        yer = f" `{rel}:{sat}`" if sat else (f" `{rel}`" if rel not in ("-",) else "")
        L.append(f"- **{sev}**{yer}: {acik}" + (f"\n  > `{kanit}`" if kanit else ""))
    if len(b) > 40:
        L.append(f"- … ve {len(b) - 40} bulgu daha (--json ile tamamı).")
    if oz.get("otomatik"):
        L += ["", "## Kurulunca kendiliğinden çalışacaklar"] + [f"- `{r}`: {a}" for r, a in oz["otomatik"]]
    L += ["", f"Taranan dosya: {oz.get('dosya_sayisi', 0)} · Kontrol edilen bağımlılık: {oz.get('bagimlilik_sayisi', 0)} · Çalıştırılabilir dosya: {oz.get('calistirilabilir', 0)}"]
    for n in oz.get("dis_tarayicilar", []):
        L += ["", "```", n, "```"]
    L += ["", "Not: 'Temiz görünüyor' bilinen tehlikeli kalıp yok demektir, garanti değildir. Kod hiç çalıştırılmadan, metin olarak incelendi."]
    return "\n".join(L)


def kaydet(sonuc):
    d = os.path.join(BASE, "raporlar")
    os.makedirs(d, exist_ok=True)
    ad = re.sub(r"[^\w.-]+", "_", sonuc["ozet"]["hedef"].replace("https://github.com/", ""))[:80]
    yol = os.path.join(d, f"{datetime.now():%Y%m%d-%H%M}_{ad}.md")
    with open(yol, "w", encoding="utf-8") as f:
        f.write(rapor(sonuc))
    return yol


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        sys.exit(1)
    s = tara(args[0])
    if "--json" in sys.argv:
        print(json.dumps(s, ensure_ascii=False, indent=1))
    else:
        print(rapor(s))
        print(f"\nRapor kaydedildi: {kaydet(s)}")
    sys.exit({"KURMA": 2, "DİKKAT": 1}.get(s["karar"], 0))
