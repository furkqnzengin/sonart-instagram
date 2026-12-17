#!/usr/bin/env python3
"""Sonart Akademi Instagram günlük paylaşım (16.12.2026 – 12.03.2027).

  python3 publish.py post     # bugünün postu (her gün ~10:00)
  python3 publish.py story    # bugünün story'si (her gün ~12:00)
  python3 publish.py ozel <dosya.jpg> story   # tek görseli story olarak paylaşır
  python3 publish.py status   # hesap, bugünün planı ve görsel kontrolü (paylaşmaz)
  ... --dry  paylaşmadan gösterir · --force skip_dates'e rağmen paylaşır

Erişim anahtarı GitHub'da gizli değişken (IG_TOKEN) olarak saklanır; GitHub Actions
her gün 10:00 (post) ve 12:00 (story) çalıştırır. Bu depoda anahtar yoktur.
"""
import datetime as dt, json, os, subprocess, sys, time, zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
PLAN = json.load(open(os.path.join(HERE, "plan.json"), encoding="utf-8"))
API, IG, BASE = PLAN["api"], PLAN["ig_user_id"], PLAN["image_base"]
TZ = zoneinfo.ZoneInfo(PLAN["timezone"])
TOKEN = os.environ.get("IG_TOKEN", "")


def curl(method, url, data=None):
    cmd = ["curl", "-sS", "--max-time", "60", "-X", method, url]
    if TOKEN:
        cmd += ["-H", f"Authorization: Bearer {TOKEN}"]
    for k, v in (data or {}).items():
        cmd += ["--data-urlencode", f"{k}={v}"]
    out = subprocess.run(cmd, capture_output=True, text=True)
    try:
        body = json.loads(out.stdout or "{}")
    except json.JSONDecodeError:
        body = {"raw": out.stdout[:500], "stderr": out.stderr[:300]}
    if isinstance(body, dict) and "error" in body:
        raise RuntimeError(f"Instagram hatası: {body['error'].get('message')} ({body['error'].get('code')})")
    return body


def head_ok(url):
    out = subprocess.run(["curl", "-sS", "-o", "/dev/null", "-w", "%{http_code} %{content_type}", "--max-time", "60", url],
                         capture_output=True, text=True).stdout
    return out.startswith("200") and "image/jpeg" in out, out


def first_line(s):
    return (s or "").strip().split("\n")[0].strip()


def today_item(kind):
    today = dt.datetime.now(TZ).date().isoformat()
    return next((x for x in PLAN[kind] if x["date"] == today), None), today


def publish(url, caption=None, story=False, dry=False, reel=False):
    ok, info = head_ok(url) if not reel else (True, "")
    if not ok:
        raise RuntimeError(f"Görsel açılamıyor ({info}): {url}")
    if dry:
        return "(deneme — paylaşılmadı)"
    data = {"image_url": url}
    if reel:
        data = {"video_url": url, "media_type": "REELS", "share_to_feed": "true"}
    if story:
        data["media_type"] = "STORIES"
    elif caption:
        data["caption"] = caption
    cid = curl("POST", f"{API}/{IG}/media", data)["id"]
    for _ in range(120 if reel else 30):
        st = curl("GET", f"{API}/{cid}?fields=status_code").get("status_code")
        if st == "FINISHED":
            break
        if st in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram görseli işleyemedi: {st}")
        time.sleep(5)
    mid = curl("POST", f"{API}/{IG}/media_publish", {"creation_id": cid})["id"]
    link = curl("GET", f"{API}/{mid}?fields=permalink").get("permalink", "")
    return f"paylaşıldı: {mid} {link}"


def recent_story():
    data = curl("GET", f"{API}/{IG}/stories?fields=timestamp").get("data", [])
    now = dt.datetime.now(dt.timezone.utc)
    return any(now - dt.datetime.strptime(r["timestamp"], "%Y-%m-%dT%H:%M:%S%z") < dt.timedelta(minutes=20) for r in data)


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "status"
    dry, force = "--dry" in sys.argv, "--force" in sys.argv
    if what == "reel":
        # python3 publish.py reel <reels/dosya.mp4> <açıklama dosyası>
        vid, capf = sys.argv[2], sys.argv[3]
        cap = open(os.path.join(HERE, capf), encoding="utf-8").read().strip()
        media = curl("GET", f"{API}/{IG}/media?fields=caption&limit=25").get("data", [])
        if first_line(cap) in {first_line(m.get("caption")) for m in media}:
            print("Bu Reels zaten paylaşılmış; tekrar paylaşılmadı.")
            return 0
        print(f"Reels: {vid}")
        print(publish(BASE + vid, cap, reel=True, dry=dry))
        return 0
    if what == "ozel":
        # Tek görsel paylaş: python3 publish.py ozel <dosya.jpg> story|post ["açıklama"]
        img, kind = sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "story")
        cap = sys.argv[4] if len(sys.argv) > 4 and not sys.argv[4].startswith("--") else None
        print(f"Özel {kind}: {img}")
        print(publish(BASE + img, cap, story=(kind == "story"), dry=dry))
        return 0
    if what in ("post", "story"):
        kind = "posts" if what == "post" else "stories"
        it, today = today_item(kind)
        if today > PLAN["end"]:
            print(f"BİTTİ: Plan {PLAN['end']} tarihinde sona erdi. Yeni içerik eklenmeli.")
            return 0
        if not dry and not force and today in PLAN["skip_dates"][what]:
            print(f"Bugünün {what} paylaşımı elle yapılacak/yapıldı; otomatik paylaşım yok.")
            return 0
        if not it:
            print(f"Bugün ({today}) için planda {what} yok" + (" (anket/soru story'si — elle paylaşılacak)." if what == "story" else "."))
            return 0
        if what == "post":
            media = curl("GET", f"{API}/{IG}/media?fields=caption&limit=50").get("data", [])
            if first_line(it["caption"]) in {first_line(m.get("caption")) for m in media}:
                print("Bugünün postu zaten paylaşılmış; tekrar paylaşılmadı.")
                return 0
            print(f"Post {it['date']} ({it['image']}): {first_line(it['caption'])}")
            print(publish(BASE + it["image"], it["caption"], dry=dry))
        else:
            if not dry and recent_story():
                print("Son 20 dakikada zaten bir story paylaşılmış; tekrar paylaşılmadı.")
                return 0
            print(f"Story {it['date']} ({it['image']})")
            print(publish(BASE + it["image"], story=True, dry=dry))
    else:
        acc = curl("GET", f"{API}/{IG}?fields=username,media_count,followers_count")
        print(f"Hesap: @{acc.get('username')} · {acc.get('media_count')} gönderi · {acc.get('followers_count')} takipçi")
        for k in ("posts", "stories"):
            it, _ = today_item(k)
            print(f"Bugünün {k}:", it["image"] if it else "yok")
        bad = [x["image"] for x in PLAN["posts"] + PLAN["stories"] if not head_ok(BASE + x["image"])[0]]
        print("Açılamayan görseller:", ", ".join(bad) if bad else "yok, hepsi erişilebilir")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # noqa: BLE001
        print("HATA:", e)
        sys.exit(1)
