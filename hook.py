"""Claude Code PreToolUse kancası: repo indirme/kurma komutlarından önce tara.py'yi çalıştırır.

Yakaladığı komutlar (Bash ve PowerShell):
  git clone <github-url>, gh repo clone sahip/repo, npx skills add sahip/repo,
  claude plugin (marketplace) add sahip/repo, pip/uv install git+https://github.com/...,
  npm install github:sahip/repo veya https://github.com/...

Karar:
  KURMA   -> komutu engeller (deny) ve nedenini yazar
  DİKKAT  -> sana sorar (ask), bulguları gösterir
  TEMİZ   -> hiçbir şeye karışmaz, normal izin akışı devam eder
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DESEN = [
    r"github\.com[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?(?=[\s/#?\"']|$)",
    r"\bgh\s+repo\s+clone\s+([\w.-]+)/([\w.-]+)",
    r"\bskills\s+add\s+([\w.-]+)/([\w.-]+)",
    r"\bplugin\s+(?:marketplace\s+)?(?:add|install)\s+([\w.-]+)/([\w.-]+)",
    r"\bgithub:([\w.-]+)/([\w.-]+)",
]
TETIK = re.compile(r"\b(git\s+clone|gh\s+repo\s+clone|skills\s+add|plugin\s+(marketplace\s+)?(add|install)|pip3?\s+install|uv\s+(tool\s+)?(add|install|pip)|npm\s+(i|install|add)|pnpm\s+add|yarn\s+add|npx)\b", re.I)


def cevap(karar, neden):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": karar,
                                             "permissionDecisionReason": neden}}, ensure_ascii=True))
    sys.exit(0)


def main():
    try:
        veri = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except Exception:
        sys.exit(0)
    if veri.get("tool_name") not in ("Bash", "PowerShell"):
        sys.exit(0)
    komut = (veri.get("tool_input") or {}).get("command", "")
    if not TETIK.search(komut):
        sys.exit(0)
    hedefler = []
    for d in DESEN:
        for m in re.finditer(d, komut, re.I):
            h = f"{m.group(1)}/{m.group(2)}"
            if h not in hedefler and m.group(1).lower() not in ("www", "raw"):
                hedefler.append(h)
    if not hedefler:
        sys.exit(0)

    try:
        import tara
    except Exception as e:
        cevap("ask", f"repo-kontrol yuklenemedi ({str(e)[:150]}). Tarama yapilmadan devam edilsin mi?")
    ozetler, en_kotu = [], "TEMİZ GÖRÜNÜYOR"
    sira = {"TEMİZ GÖRÜNÜYOR": 0, "DİKKAT": 1, "KURMA": 2}
    for h in hedefler[:3]:
        try:
            s = tara.tara(h, dis=False)
            yol = tara.kaydet(s)
        except Exception as e:
            cevap("ask", f"repo-kontrol: {h} taranamadı ({str(e)[:150]}). Yine de devam etmek istiyor musun?")
        ilk = "; ".join(f"{b[0]}: {b[4][:110]}" for b in s["bulgular"][:4])
        ozetler.append(f"{h} → {s['karar']} ({s['puan']}/100). {ilk} Rapor: {yol}")
        if sira[s["karar"]] > sira[en_kotu]:
            en_kotu = s["karar"]
    metin = "repo-kontrol: " + " | ".join(ozetler)
    if len(hedefler) > 3:
        metin += f" UYARI: komutta {len(hedefler)} repo var, yalnızca ilk 3'ü tarandı. Taranmayanlar: {', '.join(hedefler[3:])}."
    if en_kotu == "KURMA":
        cevap("deny", metin + " Kurulum engellendi. Raporu oku; yine de kurmak istiyorsan kancayı kapatıp elle kur.")
    if en_kotu == "DİKKAT" or len(hedefler) > 3:
        cevap("ask", metin)
    sys.exit(0)


if __name__ == "__main__":
    main()
