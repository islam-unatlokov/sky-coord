import json
import ssl
import urllib.request
import re
from datetime import datetime, timezone

# IERS Bulletin A endpoints containing (MJD, xp, yp, dUT1)
IERS_URLS = [
    # Primary: IERS Data Center finals2000A.all
    "https://datacenter.iers.org/data/9/finals2000A.all",
    
    # Backup: Paris Observatory official Bulletin A text feed
    "https://hpiers.obspm.fr/eoppc/bul/bulletina/ibull-a.txt"
]

JSON_OUTPUT_FILE = "iers.json"
JS_OUTPUT_FILE = "iers.js"
DAT_OUTPUT_FILE = "iers.dat"

def fetch_iers_data():
    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Ubuntu; Linux x86_64) Astrophysics-Data-Processor'
    }
    
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE

    raw_data = None
    successful_url = None

    for url in IERS_URLS:
        try:
            print(f"Fetching IERS data from {url}...")
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, context=ssl_context, timeout=15) as response:
                if response.status == 200:
                    raw_data = response.read().decode('utf-8', errors='ignore')
                    successful_url = url
                    print(f"  --> Success! Downloaded {len(raw_data)} bytes.")
                    break
        except Exception as e:
            print(f"  --> Failed: {e}")

    if not raw_data:
        raise RuntimeError("All IERS endpoints failed. Check network or firewall settings.")

    iers_dict = {}

    # 1. Parse standard finals2000A.all fixed-width format
    if "finals2000A" in successful_url:
        for line in raw_data.splitlines():
            if len(line) >= 68:
                try:
                    mjd = int(line[7:12].strip())
                    xp_str = line[18:27].strip()
                    yp_str = line[37:46].strip()
                    dut1_str = line[58:68].strip()
                    
                    if xp_str and yp_str and dut1_str:
                        iers_dict[mjd] = {
                            "dut1": float(dut1_str),
                            "xp": float(xp_str),
                            "yp": float(yp_str)
                        }
                except ValueError:
                    continue

    # 2. Parse Paris Observatory Bulletin A text format (ibull-a.txt)
    else:
        for line in raw_data.splitlines():
            # Matches: MJD  xp  yp  dUT1
            match = re.search(r'^\s*(\d{5})\s+([-+]?\d+\.\d+)\s+([-+]?\d+\.\d+)\s+([-+]?\d+\.\d+)', line)
            if match:
                mjd = int(match.group(1))
                iers_dict[mjd] = {
                    "xp": float(match.group(2)),
                    "yp": float(match.group(3)),
                    "dut1": float(match.group(4))
                }

    # Save JSON for Web App / JavaScript
    output_payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "data": iers_dict
    }

    with open(JSON_OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(output_payload, f, indent=2)

    # Save JS wrapper for cross-origin <script> tag loading
    with open(JS_OUTPUT_FILE, 'w', encoding='utf-8') as f:
        f.write("export const IERS_DATA = ")
        json.dump(output_payload, f, indent=2)
        f.write(";\n")

    # Save Plain-Text Table for Fortran (MJD  dUT1  xp  yp)
    sorted_mjds = sorted(iers_dict.keys())
    with open(DAT_OUTPUT_FILE, 'w', encoding='utf-8') as f:
        for mjd in sorted_mjds:
            record = iers_dict[mjd]
            f.write(f"{mjd:5d}  {record['dut1']:10.7f}  {record['xp']:10.6f}  {record['yp']:10.6f}\n")

    print(f"Successfully updated '{JSON_OUTPUT_FILE}' and '{DAT_OUTPUT_FILE}' ({len(iers_dict)} records).")

if __name__ == "__main__":
    fetch_iers_data()