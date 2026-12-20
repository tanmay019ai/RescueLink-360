"""Publish only the static export with API rewrites to a fresh, isolated tunnel."""

from pathlib import Path
import sys, re, json, shutil

root = Path("private")
url = re.search(
    r"https://[a-z0-9-]+\.trycloudflare\.com", (root / "phone.log").read_text()
).group()
if len(sys.argv) > 1:
    site = sys.argv[1].rstrip("/")
    if not re.fullmatch(r"https://[a-z0-9-]+\.vercel\.app", site):
        raise ValueError("Use only the dedicated Vercel production URL")
    (root / "phone" / "site.txt").write_text(site)
    import qrcode

    qrcode.make(site + "/").save("RescueLink-phone.png")
else:
    dest = Path("../work/rescuelink-360-demo")
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copytree("out", dest / "public", dirs_exist_ok=True)
    (dest / "vercel.json").write_text(
        json.dumps(
            {
                "framework": None,
                "outputDirectory": "public",
                "rewrites": [
                    {"source": "/api/:path*", "destination": url + "/api/:path*"}
                ],
                "headers": [
                    {
                        "source": "/(.*)",
                        "headers": [
                            {
                                "key": "Referrer-Policy",
                                "value": "strict-origin-when-cross-origin",
                            },
                            {"key": "X-Frame-Options", "value": "DENY"},
                            {"key": "Cache-Control", "value": "private, no-store"},
                        ],
                    }
                ],
            }
        )
    )
    print("Ready for Vercel CLI in", dest)
