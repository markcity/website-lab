"""Build only the reviewed staging entry points and runtime files."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "var/packages"
PRIVATE = {
    "staging.json": "deployment/staging.vps.json",
    "src/Database.php": "src/Database.php",
    "src/ScoringEngine.php": "src/ScoringEngine.php",
    "src/Campaign.php": "src/Campaign.php",
    "app/assessment.php": "public/assessment.php",
    "app/campaign.php": "public/campaign.php",
    "app/assessment.js": "public/assessment.js",
    "app/assessment.css": "public/assessment.css",
    "app/compatibility.php": "deployment/compatibility.php",
}


def build(out=OUT):
    out.mkdir(exist_ok=True, parents=True)
    with ZipFile(out / "assessment-private.zip", "w", ZIP_DEFLATED) as archive:
        for target, source in PRIVATE.items():
            archive.write(ROOT / source, target)
    with ZipFile(out / "assessment-public.zip", "w", ZIP_DEFLATED) as archive:
        archive.write(ROOT / "deployment/apache.htaccess", ".htaccess")
        archive.write(ROOT / "deployment/index.php", "index.php")
        for entry in ("assessment.php", "campaign.php", "compatibility.php"):
            archive.writestr(entry, f"<?php\nconst STAGING_ENTRY = '{entry}';\nrequire __DIR__ . '/index.php';\n")


if __name__ == "__main__":
    build()
    print("Built public and private archives in var/packages. Database and credentials excluded.")
