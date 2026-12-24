"""store/<언어>/*.jpg 를 App Store Connect 1.0 버전의 6.9" 아이폰 스크린샷 칸에 올림.
이미 같은 이름의 사진이 올라가 있으면 건너뜀. 심사 제출은 하지 않음."""
import glob, hashlib, os, sys, time
import jwt, requests

APP_ID = "6851533466"
API = "https://api.appstoreconnect.apple.com/v1"
DISPLAY = "APP_IPHONE_67"  # 1320x2868
FOLDERS = {"ko": "ko", "en-US": "en", "ja": "ja"}

key = open(sys.argv[1]).read()


def call(method, url, **kw):
    now = int(time.time())
    token = jwt.encode(
        {"iss": os.environ["APP_STORE_CONNECT_ISSUER_ID"], "iat": now, "exp": now + 600, "aud": "appstoreconnect-v1"},
        key, algorithm="ES256", headers={"kid": os.environ["APP_STORE_CONNECT_KEY_IDENTIFIER"]})
    r = requests.request(method, url if url.startswith("http") else API + url,
                         headers={"Authorization": "Bearer " + token}, timeout=60, **kw)
    if r.status_code >= 300:
        sys.exit(f"{method} {url} -> {r.status_code} {r.text[:600]}")
    return r.json() if r.content else {}


versions = call("GET", f"/apps/{APP_ID}/appStoreVersions", params={"filter[platform]": "IOS"})["data"]
version = next(v for v in versions if v["attributes"]["versionString"] == "1.0")
locs = call("GET", f"/appStoreVersions/{version['id']}/appStoreVersionLocalizations")["data"]
locs = {l["attributes"]["locale"]: l["id"] for l in locs}
missing = [l for l in FOLDERS if l not in locs]
if missing:
    sys.exit(f"store page language not found: {missing}, have {list(locs)}")

for locale, folder in FOLDERS.items():
    sets = call("GET", f"/appStoreVersionLocalizations/{locs[locale]}/appScreenshotSets")["data"]
    found = [s for s in sets if s["attributes"]["screenshotDisplayType"] == DISPLAY]
    set_id = found[0]["id"] if found else call("POST", "/appScreenshotSets", json={"data": {
        "type": "appScreenshotSets", "attributes": {"screenshotDisplayType": DISPLAY},
        "relationships": {"appStoreVersionLocalization": {"data": {
            "type": "appStoreVersionLocalizations", "id": locs[locale]}}}}})["data"]["id"]
    have = {s["attributes"]["fileName"] for s in call("GET", f"/appScreenshotSets/{set_id}/appScreenshots")["data"]}
    for path in sorted(glob.glob(f"store/{folder}/*.jpg")):
        name = os.path.basename(path)
        if name in have:
            print(locale, name, "already there")
            continue
        blob = open(path, "rb").read()
        shot = call("POST", "/appScreenshots", json={"data": {
            "type": "appScreenshots", "attributes": {"fileName": name, "fileSize": len(blob)},
            "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": set_id}}}}})["data"]
        for op in shot["attributes"]["uploadOperations"]:
            part = blob[op["offset"]:op["offset"] + op["length"]]
            r = requests.request(op["method"], op["url"], data=part, timeout=120,
                                 headers={h["name"]: h["value"] for h in op["requestHeaders"]})
            r.raise_for_status()
        call("PATCH", f"/appScreenshots/{shot['id']}", json={"data": {
            "type": "appScreenshots", "id": shot["id"],
            "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(blob).hexdigest()}}})
        for _ in range(60):
            state = call("GET", f"/appScreenshots/{shot['id']}")["data"]["attributes"]["assetDeliveryState"]
            if state["state"] in ("COMPLETE", "FAILED"):
                break
            time.sleep(3)
        print(locale, name, state["state"])
        if state["state"] == "FAILED":
            sys.exit(str(state))
print("done")
