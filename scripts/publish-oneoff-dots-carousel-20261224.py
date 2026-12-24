import datetime as dt
import json, os, subprocess, tempfile, time, urllib.request
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.error import HTTPError
import requests

row = json.loads("{\"date\":\"2026-12-24\",\"campId\":\"santiago\",\"files\":[\"1a-dGbTms27Zb34L6rJqTod-eBaMRxNeW\",\"1SbCfAtCjV8hG3RbQhiVV1Yc0HXcZD4x\",\"1LI7oEoYkhOgOSmQH6oIXqBDA9FyAJzyU\",\"1BVM77K2TC6FGxnMyUNQKKBozc0vKmqG3\"],\"outputs\":[\"public/carousels/2026-12-24-santiago-dots-trial-1.jpg\",\"public/carousels/2026-12-24-santiago-dots-trial-2.jpg\",\"public/carousels/2026-12-24-santiago-dots-trial-3.jpg\",\"public/carousels/2026-12-24-santiago-dots-trial-4.jpg\"],\"caption\":\"🏕️ Una noche frente a la presa: Santiago.\\n📍 Presa de Taveras, Santiago\\n\\nEn la Presa de Taveras hay piscina panorámica, hamacas y baños compartidos para camping. También hay opciones de glamping y restaurante con costo adicional. Confirma modalidad, tarifa final y disponibilidad con Campeach antes de viajar. Guarda la idea para tu próxima escapada. Comenta INFO y te enviamos la ficha por DM.\\n\\n#CampeachRD #CampingRD #RepublicaDominicana\",\"contentAngle\":\"experience\",\"strategyVersion\":\"2026-12-18-photo-editorial\",\"origin\":\"dots-test\"}")
repo = "Campeach-RD/Campeach"
expected = dt.date.fromisoformat(row["date"])
now = dt.datetime.now(dt.timezone.utc)
assert now.astimezone(ZoneInfo("America/Santo_Domingo")).date() == expected, "Expired test"
assert now < dt.datetime(2026,12,24,9,tzinfo=dt.timezone.utc), "Expired test"
assert os.environ["GITHUB_RUN_ATTEMPT"] == "1"
assert os.environ["GITHUB_REF"] == "refs/heads/manual/dots-carousel-test-20261224"
def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()
git("fetch", "origin", "main")
history_path = "automation/carousel-history.json"
history = json.loads(git("show", "origin/main:"+history_path))
assert not any(h.get("date")==row["date"] and h.get("instagramMediaId") for h in history), "Today already recorded; stop"
urls = [f"https://raw.githubusercontent.com/{repo}/{os.environ['GITHUB_SHA']}/{p}" for p in row["outputs"]]
for url in urls:
    for retry in range(8):
        try:
            req = urllib.request.Request(url, headers={"Range":"bytes=0-2"})
            with urllib.request.urlopen(req, timeout=20) as response:
                assert response.status in (200,206) and response.read(3)==b"\xff\xd8\xff", "Not a JPEG"
            break
        except (HTTPError, OSError) as exc:
            if retry==7: raise
            time.sleep(5)
token = os.environ["ADMIN_TOKEN"]
assert token, "Missing existing publisher authorization"
payload=json.dumps({"campId":row["campId"],"imageUrls":urls,"caption":row["caption"]}, ensure_ascii=False).encode()
request=urllib.request.Request("https://campeach-instagram.nomanychat.workers.dev/instagram/admin/publish-carousel", data=payload, headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}, method="POST")
# One call only. If transport/response fails, reconcile before any future retry.
response = requests.post(request.full_url, headers={"Authorization":"Bearer "+token}, json={"campId":row["campId"],"imageUrls":urls,"caption":row["caption"]}, timeout=360)
if not response.ok:
    # No automatic retry; retain only compact server response for diagnosis.
    print("PUBLISH_HTTP_STATUS="+str(response.status_code),flush=True)
    print("PUBLISH_ERROR="+response.text[:400],flush=True)
    response.raise_for_status()
published=response.json()
assert published.get("skipped") is False and published.get("campId")=="santiago" and str(published.get("mediaId","")).isdigit(), "No new confirmed carousel; do not repeat"
row["instagramMediaId"]=str(published["mediaId"])
row["publicImageUrls"]=urls
print("CONFIRMED_SANTIAGO_CAROUSEL="+row["instagramMediaId"],flush=True)
# Receipt changes the current history only after confirmed platform media ID.
git("fetch", "origin", "main")
git("switch", "--detach", "origin/main")
p=Path(history_path)
history=json.loads(p.read_text())
assert not any(h.get("date")==row["date"] and h.get("instagramMediaId") for h in history), "Concurrent receipt; reconcile manually"
history.append(row)
p.write_text(json.dumps(history,ensure_ascii=False,indent=2)+"\n")
git("config","user.name","Campeach Automation")
git("config","user.email","campingsrd@gmail.com")
git("add",history_path)
git("commit","-m","Registra prueba carrusel cinematográfico confirmado (2026-12-24)")
git("pull","--rebase","origin","main")
git("push","origin","HEAD:main")
print("RECEIPT_REGISTERED="+row["instagramMediaId"])
