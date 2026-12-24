"""App Store Connect API 키를 xcodebuild 가 읽는 PEM 파일로 저장. 키 내용은 출력하지 않음."""
import os, re, subprocess, sys

out = sys.argv[1]
raw = os.environ.get("APP_STORE_CONNECT_PRIVATE_KEY", "")
form = "value"
v = raw.strip().strip("\"'")
if v.startswith("@env:"):
    form, v = "@env", os.environ.get(v[5:], "").strip()
if v.startswith("@file:"):
    form, v = "@file", v[6:]
    v = open(os.path.expanduser(v)).read()
elif v and len(v) < 1024 and os.path.isfile(os.path.expanduser(v)):
    form, v = "path", open(os.path.expanduser(v)).read()
v = v.replace("\\r", "").replace("\\n", "\n")
body = re.sub(r"-----(BEGIN|END)[A-Z ]*-----", "", v)
body = re.sub(r"\s+", "", body)
pem = "-----BEGIN PRIVATE KEY-----\n" + "\n".join(body[i:i+64] for i in range(0, len(body), 64)) + "\n-----END PRIVATE KEY-----\n"
with os.fdopen(os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
    f.write(pem)
ok = subprocess.run(["openssl", "pkey", "-in", out, "-noout"], capture_output=True).returncode == 0
print(f"API key: source={form}, input_chars={len(raw)}, has_header={'BEGIN' in v}, body_chars={len(body)}, valid={ok}")
sys.exit(0 if ok else 1)
